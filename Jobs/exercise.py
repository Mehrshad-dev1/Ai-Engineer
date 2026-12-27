import json
from openai import OpenAI

client = OpenAI()
MODEL = "gpt-6"          
MAX_STEPS = 6
SYSTEM = "تو یک عامل پشتیبانی فروشگاهی. اول سفارش را بخوان، سپس تصمیم بگیر."

#inngest_client = inngest.Inngest(app_id="support-agent")

TOOLS = [
    {"type": "function", "function": {
        "name": "lookup_order", "description": "اطلاعات سفارش را برمی‌گرداند",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}},
                       "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "refund", "description": "مبلغ را به مشتری بازمی‌گرداند",
        "parameters": {"type": "object", "properties": {
            "order_id": {"type": "string"}, "amount": {"type": "number"}},
            "required": ["order_id", "amount"]}}},
    {"type": "function", "function": {
        "name": "send_reply", "description": "پیام را برای مشتری ارسال می‌کند",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}},
                       "required": ["text"]}}},
]

ORDERS = {"A102": {"total": 500, "charged_twice": 500}}   # داده‌ی فیک

def run_tool(name, args):
    if name == "lookup_order":
        return json.dumps(ORDERS.get(args["order_id"], {"error": "not found"}))
    if name == "refund":
        return json.dumps({"ok": True, "refunded": args["amount"]})
    if name == "send_reply":
        return json.dumps({"sent": True})
    raise ValueError(f"unknown tool {name}")

def emit(event_type, **detail):          # رویدادها به‌جای print آزاد
    print(f"[{event_type}]", json.dumps(detail, ensure_ascii=False)[:120])

"""
@inngest_client.create_function(
    fn_id="support-agent-loop",
    trigger=inngest.TriggerEvent(event="support/task.requested"),
    retries=3,
)
"""
def run_agent(task):
    emit("workflow.started", input=task)
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": task}]

    for _ in range(MAX_STEPS):
        r = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS)
        msg = r.choices[0].message
        messages.append(msg)

        if not msg.tool_calls:                       # مدل دیگر ابزار نمی‌خواهد
            emit("workflow.completed", output=msg.content)
            return msg.content

        for call in msg.tool_calls:
            args = json.loads(call.function.arguments)
            emit("tool.requested", name=call.function.name, args=args)
            result = run_tool(call.function.name, args)   # بدون هیچ کنترلی
            emit("tool.completed", call=call.id)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    emit("workflow.failed", error="step limit")

if __name__ == "__main__":
    run_agent("مشتری سفارش A102 را می‌خواهد. سفارش دوبار کارت‌کشی شده. کمک کن.")
    
    
    
def agent_loop(ctx: inngest.Context) -> dict:
    task = ctx.event.data["task"]
    run_id = ctx.run_id   # ثابت است حتی وقتی step دوباره اجرا می‌شود

    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": task}]

    for turn in range(MAX_STEPS):
        # step ۱: فراخوانی مدل (خروجی ذخیره می‌شود)
        msg = await ctx.step.run(f"llm_turn_{turn}", llm_turn, messages)
        messages.append(msg)

        if not msg.get("tool_calls"):          # مدل دیگر ابزار نمی‌خواهد
            return {"status": "completed", "output": msg.get("content")}

        for call in msg["tool_calls"]:
            name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"])
            # step ۲: هر ابزار جدا، با id یکتای tool call
            result = await ctx.step.run(
                f"tool_{call['id']}",
                run_tool, name, args, f"{run_id}:{call['id']}",
            )
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})

    return {"status": "failed", "error": "step limit"}
--------------------------------------
import inngest
from datetime import timedelta

MAX_CYCLES = 3
inngest_client = inngest.Inngest(app_id="support-agent")

@inngest_client.create_function(
    fn_id="refund-agent",
    trigger=inngest.TriggerEvent(event="support/ticket.created"),
)
async def refund_agent(ctx: inngest.Context):
    order_id = ctx.event.data["order_id"]

    for cycle in range(1, MAX_CYCLES + 1):
        # 1) مشاهده‌ی تازه (هر چرخه، نه کش‌شده از قبل)
        order = await ctx.step.run(f"observe_{cycle}", lookup_order, order_id)

        # 2) مدل فقط یک عمل پیشنهاد می‌دهد
        decision = await ctx.step.run(f"decide_{cycle}", model_decide, order)
        if decision["action"] == "done":
            return "done"

        if decision["action"] == "refund":
            # 3) action_id از خود عمل ساخته می‌شود، نه uuid تصادفی
            action_id = f"{ctx.run_id}:refund:{order_id}:{cycle}"

            # 4) تأیید انسانی: پیام یک step، سپس انتظار برای پاسخ همین درخواست
            await ctx.step.run(f"ask_{cycle}", inbox_ask, action_id, decision)
            answer = await ctx.step.wait_for_event(
                f"answer_{cycle}",
                event="inbox/answered",
                timeout=timedelta(minutes=10),
                if_exp=f"async.data.action_id == '{action_id}'",
            )
            if answer is None or not answer.data["approved"]:
                return "stopped: no approval"

            # 5) اجرای بازپرداخت با همان action_id (retry امن)
            await ctx.step.run(f"refund_{cycle}", refund_api,
                               order_id, decision["amount"], action_id)

        # 6) فرصت برای اینکه سیستم به‌روز شود، با تایمر Inngest (نه sleep در پروسه)
        await ctx.step.sleep(f"settle_{cycle}", timedelta(seconds=10))

    return "stopped: max cycles reached"
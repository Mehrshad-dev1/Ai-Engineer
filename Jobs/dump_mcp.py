import asyncio, json
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

OUT = Path("tests/fixtures"); OUT.mkdir(parents=True, exist_ok=True)

def save(name, result):
    payload = {
        "is_error": result.isError,
        "structured": getattr(result, "structuredContent", None),
        "text": [c.text for c in result.content if hasattr(c, "text")],
    }
    (OUT / f"{name}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

async def main():
    params = StdioServerParameters(command="uvx", args=["jobvision-mcp"])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()

            tools = await s.list_tools()
            (OUT / "tools_schema.json").write_text(
                json.dumps([t.model_dump() for t in tools.tools],
                           ensure_ascii=False, indent=2), encoding="utf-8")

            # ۱) جست‌وجو بدون فیلتر حقوق
            res = await s.call_tool("jv_search", {"keyword": "python", "sort": "newest"})
            save("search_no_salary_filter", res)

            # ۲) همان جست‌وجو با فیلتر حقوق، برای مقایسه
            res2 = await s.call_tool("jv_search",
                {"keyword": "python", "salary_min": 40, "sort": "newest"})
            save("search_salary40", res2)

if __name__ == "__main__":
    asyncio.run(main())
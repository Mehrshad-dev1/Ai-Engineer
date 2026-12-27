from fastapi import FastAPI
import inngest
import inngest.fast_api 


client = inngest.Inngest(app_id="inventory_agent" , is_production=False)



def read_stock(product_id: str) -> int:
    return 3

def write_alert(product_id:str, stock:int) -> str:
    return f"Alert -- Product {product_id} stock is low: {stock}"
    

@client.create_function(
    fn_id="inventory-low-stock-check",
    trigger=inngest.TriggerEvent(event="inventory/updated"),
)

async def low_stock_check(ctx: inngest.Context) -> dict:
    product_id = ctx.event.data["product_id"]

    stock = await ctx.step.run("read-stock", read_stock, product_id)
    if stock >= 5:
        return {"status": "ok", "stock": stock}

    await ctx.step.sleep("wait-one-hour", datetime.timedelta(seconds=3600))

    stock = await ctx.step.run("recheck-stock", read_stock, product_id)
    if stock >= 5:
        return {"status": "recovered", "stock": stock}

    path = await ctx.step.run("write-alert", write_alert, product_id, stock)

    await ctx.step.send_event(
        "emit-alert-event",
        inngest.Event(
            name="inventory/alert.created",
            data={"product_id": product_id, "stock": stock},
        ),
    )

    return {"status": "alert", "stock": stock}


app = FastAPI()
inngest.fast_api.serve(app, client, [low_stock_check])
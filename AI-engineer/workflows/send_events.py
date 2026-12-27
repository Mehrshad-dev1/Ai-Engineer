import asyncio, inngest
from workflows.routing import inngest_client
from workflows.common import get_item

async def main():
    for item_id in ("A2-02", "A2-07"):
        item = get_item(item_id)
        ids = await inngest_client.send(
            inngest.Event(name="text/submitted", data={"text": item["text"]})
        )
        print(item_id, ids)

asyncio.run(main())


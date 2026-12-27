"""
Step 1: call jv_search once through the MCP server and save the raw response
as a fixture. Used to design the data contract and later as test input.
"""
import asyncio
import json
import os
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


FIXTURES = Path("fixtures")
FIXTURES.mkdir(exist_ok=True)


# Arguments for jv_search. Check the inputSchema printed below and adjust.
SEARCH_ARGS = {
    "query": "برنامه نویس پایتون با حقوق بالای 40 میلیون تومان",
}

URL = "https://mcp.mcpfarsi.ir/mcp"
KEY = os.environ["MCPFARSI_API_KEY"]

async def main() -> None:
    headers = {"Authorization": f"Bearer {KEY}"}

    async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
        async with streamable_http_client(URL, http_client=http_client) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()

                # 1) List tools and print the jv_search schema
                tools = await s.list_tools()
                names = [t.name for t in tools.tools]
                #print("Tools:", names)

                search_tool = next((t for t in tools.tools ), None)
                if search_tool is None:
                    print("jv_search not found. Check the tool names above.")
                    return
                print("jv_search inputSchema:")
                print(json.dumps(search_tool.input_schema, ensure_ascii=False, indent=2))

                # 2) Call jv_search directly
                res = await s.call_tool("call_tool", {
                    "server": "jobvision",
                    "tool": "jv_search",
                    "arguments": SEARCH_ARGS
                })
                raw_text = res.content[0].text
        
    raw_path = FIXTURES / "search_raw.txt"
    raw_path.write_text(raw_text, encoding="utf-8")

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        print(f"Response is not JSON. Raw text saved to {raw_path}")
        return

    out_path = FIXTURES / "search_sample.json"
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saved to {out_path}")
    print("Top-level type:", type(data).__name__)
    if isinstance(data, dict):
        print("Top-level keys:", list(data.keys()))


if __name__ == "__main__":
    asyncio.run(main())
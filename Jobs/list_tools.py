# Jobs/list_tools.py
import asyncio, json, os
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

URL = "https://mcp.mcpfarsi.ir/mcp"
KEY = os.environ["MCPFARSI_API_KEY"]


"""
async def main():
    headers = {"Authorization": f"Bearer {KEY}"}

    async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
        async with streamable_http_client(URL, http_client=http_client) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                #seach_tools , call_tools
                '''
                result = await s.call_tool("search_tools", {"query": "job", "limit": 10} )
                print(result)
                
                result = await s.call_tool("call_tool",
                {"server": "jobvision",
                "tool": "jv_search",
                "arguments": {"keyword": "python", "limit": 5}} )
                print(result.content[0].text)
                '''
                tools = await s.list_tools()
                out = Path("tests/fixtures")
                out.mkdir(parents=True, exist_ok=True)
                (out / "tools_schema.json").write_text(
                    json.dumps([t.model_dump() for t in tools.tools],
                               ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )

                for t in tools.tools:
                    
                    schema = t.input_schema or {}
                    req = set(schema.get("required", []))
                    print(f"\n{t.name}: {(t.description or '')[:80]}")
                    for name, spec in schema.get("properties", {}).items():
                        star = "*" if name in req else ""
                        print(f"  - {name}{star}: {spec.get('type')} {spec.get('enum', '')}")

"""

async def main():
    headers = {"Authorization": f"Bearer {KEY}"}

    async with httpx.AsyncClient(headers=headers, timeout=30.0) as http_client:
        async with streamable_http_client(URL, http_client=http_client) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                
                tools = await s.list_tools()
                for t in tools.tools:
                    print(t.name, "-", t.description)
                    print(t.input_schema)
                    print()
                
                # مرحله ۱: پیدا کردن ابزار جست‌وجوی آگهی
                found = await s.call_tool("search_tools", {
                    "query": "search job ads jobvision آگهی شغلی"
                })
                print(found.content[0].text)
asyncio.run(main())
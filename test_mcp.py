import asyncio,sys,json
from pathlib import Path
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root=Path(__file__).parent.resolve()
    async with stdio_client(StdioServerParameters(command=sys.executable,args=[str(root/'mcp_server.py')])) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            listing=await session.list_tools()
            assert len(listing.tools)==4
            payload=json.loads((root/'examples/procurement.json').read_text())
            result=await session.call_tool('investigate_procurement',{'dataset':payload})
            assert not result.isError
            structured=result.structuredContent
            assert structured and len(structured['cases'])==6
            q=json.loads((root/'examples/bid-leveling.json').read_text())
            result=await session.call_tool('bid_leveling',{'request':q})
            assert not result.isError and result.structuredContent['lowest_comparable_quote']=='Q-2'
            bad=await session.call_tool('investigate_procurement',{'dataset':{'vendors':[]}})
            assert bad.isError
            print('PASS: MCP initialize, four tool schemas, structured investigation, bid leveling, invalid-input rejection')
asyncio.run(main())

"""Bounded MCP stdio client; works from HTTP threads and Colab's event loop."""
import asyncio
import json
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

class KitchenMCPClient:
    def __init__(self,database):
        self.database=Path(database).resolve()
        self.last_call=None

    async def _read(self):
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        # The records server does not receive model/database service secrets.
        env={k:v for k,v in os.environ.items() if k.upper() in
             ('PATH','SYSTEMROOT','WINDIR','TEMP','TMP','HOME','USERPROFILE','PYTHONPATH')}
        env['CHEF_DB']=str(self.database)
        params=StdioServerParameters(command=sys.executable,
            args=[str(Path(__file__).with_name('kitchen_mcp_server.py'))],env=env)
        # Jupyter's stderr is not an OS file (fileno raises UnsupportedOperation).
        # Give the child a real private temporary stderr handle on both platforms.
        with tempfile.TemporaryFile(mode='w+',encoding='utf-8') as errlog:
          async with asyncio.timeout(25):
            async with stdio_client(params,errlog=errlog) as (read,write):
                async with ClientSession(read,write) as session:
                    initialized=await session.initialize()
                    tools=await session.list_tools()
                    if 'read_kitchen_workspace' not in {t.name for t in tools.tools}:
                        raise ValueError('Required kitchen MCP tool is unavailable')
                    result=await session.call_tool('read_kitchen_workspace',arguments={})
                    if result.isError:
                        raise ValueError('Kitchen MCP read failed')
                    structured=getattr(result,'structuredContent',None)
                    if structured is None:
                        structured=json.loads(next(x.text for x in result.content if x.type=='text'))
                    self.last_call={'server':initialized.serverInfo.name,'tool':'read_kitchen_workspace',
                                    'transport':'stdio','read_only':True,'success':True}
                    return structured

    def read_workspace(self):
        try:
            # A separate loop avoids nesting asyncio.run inside Colab's loop.
            with ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(lambda:asyncio.run(self._read())).result(timeout=30)
        except Exception:
            self.last_call={'tool':'read_kitchen_workspace','transport':'stdio','success':False}
            raise ValueError('לא ניתן לקרוא את נתוני המטבח דרך MCP; לא בוצע שיבוץ') from None

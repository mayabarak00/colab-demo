"""Exercise real MCP initialize/list/call over stdio, not a mocked transport."""
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
from kitchen_mcp_client import KitchenMCPClient
from course_agent import Session,build_agent,ask
from langchain_core.messages import AIMessage
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.memory import InMemorySaver

def test_real_mcp_read_used_by_agent(tmp_path,monkeypatch):
    monkeypatch.setattr(app,'DB',tmp_path/'kitchen.sqlite3');app.init()
    e=app.operation('employee',dict(name='MCP synthetic cook',department='hot',experience='demo'))
    client=KitchenMCPClient(app.DB)
    class Model:
        def bind_tools(self,tools): return self
        def invoke(self,messages):
            if messages[-1].type=='human':
                return AIMessage(content='',tool_calls=[dict(name='read_workspace',args={},id='mcp-read')])
            result=json.loads(messages[-1].content)
            assert result['employee'][0]['id']==e['id'] and result['transport']=='MCP stdio'
            return AIMessage(content='MCP records received')
    graph=build_agent(Model(),InMemoryStore(),InMemorySaver(),Session(),lambda q:[],client.read_workspace)
    result=ask(graph,Session(),'mcp','Read operational records')
    assert result['messages'][-1].content=='MCP records received'
    assert client.last_call['success'] and client.last_call['read_only']
    assert not app.records('shift')

def test_mcp_missing_database_does_not_create_file(tmp_path):
    missing=tmp_path/'missing.sqlite3';client=KitchenMCPClient(missing)
    with pytest.raises(ValueError,match='MCP'): client.read_workspace()
    assert not missing.exists()

def test_mcp_can_be_called_inside_running_event_loop(tmp_path,monkeypatch):
    import asyncio
    monkeypatch.setattr(app,'DB',tmp_path/'loop.sqlite3');app.init()
    client=KitchenMCPClient(app.DB)
    async def colab_callback(): return client.read_workspace()
    assert asyncio.run(colab_callback())['read_only'] is True

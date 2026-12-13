import asyncio
from datetime import date
from types import SimpleNamespace
import json
from pathlib import Path
import nbformat
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import StructuredTool
import scout

def test_calendar_cutoff_and_today():
    assert scout.one_year_before(date(2024,2,29))==date(2023,2,28)
    text=scout.system_policy(date(2026,12,12))
    assert '2026-12-12' in text and '2025-12-12' in text

def test_secret_and_url_redaction(monkeypatch):
    monkeypatch.setenv('TAVILY_API_KEY','dummy-private-value')
    assert 'dummy-private-value' not in scout.redact('dummy-private-value https://mcp.tavily.com/mcp/?tavilyApiKey=dummy-private-value')
    assert 'mcp.tavily.com' not in scout.redact('https://mcp.tavily.com/mcp/?tavilyApiKey=unknown-secret')

def test_only_discovered_tool_identity_and_missing_fail_closed():
    catalog={s:[SimpleNamespace(name=n,description='remote') for n in names] for s,names in scout.KEEP.items()}
    extra=SimpleNamespace(name='read_wiki_contents',description='whole wiki')
    catalog['DeepWiki'].append(extra)
    tools,origins=scout.select_tools(catalog)
    assert len(tools)==4 and extra not in tools
    assert all(any(t is remote for remote in catalog[origins[t.name]]) for t in tools)
    catalog['Tavily']=[]
    try:scout.select_tools(catalog)
    except ValueError:pass
    else:raise AssertionError('missing tools must fail closed')

def test_reasoning_not_printed():
    msg=AIMessage(content=[{'type':'text','text':'Avoid — BSD licence.'},{'type':'reasoning','encrypted_content':'not-for-printing'}])
    assert scout.message_text(msg)=='Avoid — BSD licence.'

def test_format_and_limit():
    assert scout.inspect_answer('Try first — pre-1.0.')['format_passed']
    assert not scout.inspect_answer('Adopt '+'word '*200)['format_passed']
    assert not scout.inspect_answer('Probably great')['format_passed']

def test_async_tool_loop_and_followup_history(monkeypatch):
    # Test-only fake tool. Production never exposes this or any locally defined tool.
    monkeypatch.setenv('LANGSMITH_TRACING','false')
    async def remote_lookup(repo:str):return 'MIT; latest release 1.2.3; architecture core, checkpoint'
    tool=StructuredTool.from_function(coroutine=remote_lookup,name='ask_question',description='Test double for MCP')
    class Model:
        def __init__(self):self.inputs=[]
        def bind_tools(self,tools,**kwargs):return self
        async def ainvoke(self,messages):
            self.inputs.append(messages)
            if len(self.inputs)==1:return AIMessage(content='',tool_calls=[{'id':'call-1','name':'ask_question','args':{'repo':'example/library'}}])
            return AIMessage(content='Adopt — example/library. MIT. Verified test fixture.')
    model=Model();graph=scout.build_graph([tool],model=model)
    async def run():
        config={'configurable':{'thread_id':'one'}}
        first=await graph.ainvoke({'messages':[HumanMessage(content='Review example/library')]},config)
        assert any(m.type=='tool' for m in first['messages'])
        await graph.ainvoke({'messages':[HumanMessage(content='Explain its modules')]},config)
        assert any(getattr(m,'content','')=='Review example/library' for m in model.inputs[-1])
        assert not graph.get_state({'configurable':{'thread_id':'other'}}).values
    asyncio.run(run())

def test_notebook_inline_and_required_sections():
    nb=nbformat.read(Path(__file__).with_name('library_scout.ipynb'),as_version=4);nbformat.validate(nb)
    text='\n'.join(c.source for c in nb.cells)
    for required in ['from langchain.mcp import MCPAdapter','ToolNode','tools_condition','InMemorySaver','draw_mermaid_png','await run_conversations','openai:gpt-6-luna']:
        assert required in text
    assert 'from scout import' not in text
    assert len(scout.TEST_CASES)==5
    assert {case for case,_,_ in scout.TEST_CASES}=={'full_review','name_only','disallowed_license','missing_repo','off_topic'}

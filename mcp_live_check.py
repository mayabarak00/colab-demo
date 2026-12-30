"""Opt-in real-model proof that LangGraph actually uses the MCP records server."""
import json
import uuid
from pathlib import Path
from course_agent import Session,build_agent,ask
from kitchen_mcp_client import KitchenMCPClient
from scheduling import ScheduleBridge
from live_checks import MeteredModel

def run_mcp_check(model,store,saver,retrieve,database,output='evidence/mcp-live-results.json'):
    client=KitchenMCPClient(database)
    session=Session(user='mcp-'+uuid.uuid4().hex[:12])
    metered=MeteredModel(model)
    graph=build_agent(metered,store,saver,session,retrieve,client.read_workspace,ScheduleBridge(session))
    result=ask(graph,session,'mcp-proof',
        'קרא עכשיו את רשומות המטבח באמצעות read_workspace. מי העובדים במחלקת מטבח חם? '
        'ציין את שמותיהם ואת מצב ההדרכה שלהם לפי הנתונים. זו בקשת קריאה בלבד, אל תציע או תשמור שינוי.')
    assert client.last_call and client.last_call['success'],'Agent did not successfully use MCP'
    messages=[m.content for m in result['messages'] if m.type=='tool']
    assert any('MCP stdio' in text for text in messages)
    assert not result.get('__interrupt__')
    report={'passed':True,'provider':'real','mcp':client.last_call,
            'answer':result['messages'][-1].content,'read_only':True,
            'model_calls':metered.measurements,
            'total_tokens':sum(c['usage'].get('total_tokens',0) for c in metered.measurements)}
    Path(output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report

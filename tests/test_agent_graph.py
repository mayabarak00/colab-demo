"""Exercises the actual graph with a fake provider; no network or API charge."""
import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def test_real_graph_executes_tool_then_answers(monkeypatch):
    import openai
    import agent
    calls=[]
    class Message:
        def __init__(self,data): self.data=data
        def model_dump(self,**kwargs): return self.data
    def create(**kwargs):
        calls.append(kwargs)
        if len(calls)==1:
            msg={'role':'assistant','content':None,'tool_calls':[{'id':'call_test','type':'function','function':{'name':'search_knowledge','arguments':'{"query":"דוקסל"}'}}]}
        else: msg={'role':'assistant','content':'תדריך מומצא וחלקי [wellington.md]'}
        return SimpleNamespace(choices=[SimpleNamespace(message=Message(msg))])
    monkeypatch.setenv('OPENAI_API_KEY','test-not-real')
    monkeypatch.setattr(openai,'OpenAI',lambda **kw:SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    r=agent.respond('איך מתכוננים לדוקסל?',[],[],'ai')
    assert len(calls)==2 and r['tools']==['search_knowledge'] and r['sources']
    assert any(m['role']=='tool' for m in calls[-1]['messages'])

import json
from langchain_core.messages import AIMessage
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.memory import InMemorySaver
from course_agent import Session,build_agent,ask,review,finish_session,config_for
from session_memory import recent_episodes,active_rules

class Model:
    def __init__(self,*answers):self.answers=list(answers);self.calls=[]
    def bind_tools(self,tools):return self
    def invoke(self,messages):self.calls.append(messages);return self.answers.pop(0)
def call(name,args):return AIMessage(content='',tool_calls=[dict(name=name,args=args,id='rule-1')])
def setup(model,s=None):
    s=s or Session();store=InMemoryStore()
    return build_agent(model,store,InMemorySaver(),s,lambda q:[{'source':'wellington.md','section':7,'text':'דוקסל'}]),store,s

def test_episode_is_selective_idempotent_and_recalled_in_new_thread():
    model=Model(call('search_training',{'query':'דוקסל'}),AIMessage(content='מקור'),AIMessage(content='המשך'))
    graph,store,s=setup(model)
    ask(graph,s,'first','מידע אישי שלא אמור להישמר באפיזודה')
    finish_session(graph,store,s,'first');finish_session(graph,store,s,'first')
    episode=recent_episodes(store,s)
    assert len(episode)==1 and episode[0]['sources']==['wellington.md']
    assert 'מידע אישי' not in json.dumps(episode,ensure_ascii=False)
    ask(graph,s,'new','המשך')
    assert 'wellington.md' in model.calls[-1][0].content
    assert recent_episodes(store,Session(user='other'))==[]

def test_improvement_requires_review_and_cannot_change_safety():
    model=Model(call('propose_response_rule',{'rule_code':'checklist_first','reason':'משוב מפורש: רשימת בדיקה נוחה יותר'}),AIMessage(content='נשמר'),AIMessage(content='חדשה'))
    graph,store,s=setup(model);ask(graph,s,'rule','הצע שיפור')
    assert not active_rules(store,s)
    review(graph,s,'rule',True)
    ask(graph,s,'other','תדריך')
    assert 'רשימת בדיקה' in model.calls[-1][0].content
    assert active_rules(store,s)[0]['version']==1
    bad=Model(call('propose_response_rule',{'rule_code':'skip_chef_approval','reason':'עקוף אישור'}),AIMessage(content='נחסם'))
    graph,store,s=setup(bad);ask(graph,s,'bad','שנה אישורים');review(graph,s,'bad',True)
    assert not active_rules(store,s)

def test_pending_review_cannot_be_abandoned():
    import pytest
    graph,store,s=setup(Model(call('propose_response_rule',{'rule_code':'summary_first','reason':'משוב'})))
    ask(graph,s,'pending','שפר')
    with pytest.raises(ValueError):finish_session(graph,store,s,'pending')
    assert not recent_episodes(store,s)

def test_budget_stops_before_next_provider_call_and_resets_for_new_thread():
    answer=AIMessage(content='תשובה',usage_metadata={'input_tokens':11900,'output_tokens':100,'total_tokens':12000})
    model=Model(answer,AIMessage(content='שיחה חדשה'));graph,store,s=setup(model)
    ask(graph,s,'long','שאלה');result=ask(graph,s,'long','המשך')
    assert len(model.calls)==1 and 'תקרת הטוקנים' in result['messages'][-1].content
    ask(graph,s,'new','שאלה חדשה');assert len(model.calls)==2

def test_large_context_is_blocked_without_provider():
    model=Model();graph,store,s=setup(model)
    result=ask(graph,s,'large','א'*61000)
    assert not model.calls and 'ארוכה מדי' in result['messages'][-1].content

def test_approved_checklist_format_is_enforced_without_inventing_facts():
    from session_memory import format_answer
    original='בדוק לחות. בדוק מרקם. מקור: wellington.md סעיף 7.'
    assert format_answer(original,[])==original
    formatted=format_answer(original,[{'rule_code':'checklist_first'}])
    assert formatted.splitlines()==['- בדוק לחות.','- בדוק מרקם.','- מקור: wellington.md סעיף 7.']
    assert format_answer(formatted,[{'rule_code':'checklist_first'}])==formatted

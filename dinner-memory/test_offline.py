"""Offline only: uses scripted model interpretations and in-memory persistence.
These checks are NOT evidence of a live model, Supabase or Colab restart.
"""
import json
from datetime import date
from pathlib import Path
import pytest
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.memory import InMemorySaver
from dinner_agent import (Context,Interpretation,Change,build_graph,ask,show_store,eligible_recipes,write_constraint,write_dinner,remove_constraint_value,all_items)
from test_cases import CASES,check_case

RECIPES=json.loads(Path(__file__).with_name('recipes.json').read_text())
def change(action,evidence,**kw): return Change(action=action,evidence=evidence,**kw)
def scripts():
    return [
        Interpretation(intent='suggest',minutes=20,changes=[change('save_constraint','Adam is allergic to nuts',kind='allergy',person='Adam',ingredient='nuts'),change('save_constraint',"Tom can't stand mushrooms",kind='dislike',person='Tom',ingredient='mushrooms')]),
        Interpretation(intent='suggest',minutes=10,changes=[change('record_dinner','We made the tomato pasta last night',dish='tomato pasta',eaten_on='2027-03-01')]),
        Interpretation(intent='suggest',minutes=10,changes=[change('record_dinner','we ordered pizza last night',dish='pizza',eaten_on='2027-03-02')]),
        Interpretation(intent='suggest',minutes=20,temporary_diet='vegan'),
        Interpretation(intent='suggest',minutes=20,changes=[change('record_dinner','We made the stir-fry yesterday',dish='stir-fry',eaten_on='2027-03-04')]),
        Interpretation(intent='suggest',minutes=15,changes=[change('remove_constraint','the doctor says Adam is no longer allergic to nuts',kind='allergy',person='Adam',ingredient='nuts',clinician_clearance=True)]),
        Interpretation(intent='history'),Interpretation(intent='inspect')]

class Scripted:
    def __init__(self,values): self.values=iter(values)
    def invoke(self,messages): return next(self.values)

def test_all_eight_scenarios_offline():
    store=InMemoryStore(); saver=InMemorySaver(); model=Scripted(scripts())
    graph=build_graph(store,saver,interpreter=model)
    for c in CASES:
        if c['id']=='T6': graph=build_graph(store,saver,interpreter=model) # graph reconstruction ONLY, not a persistence/restart proof
        r=ask(graph,c['text'],c['id'],c['family'],c['today'])
        check_case(c,r,show_store(store,c['family']))

def test_seventh_day_boundary_and_context_date():
    s=InMemoryStore(); ctx=Context('rina',date(2027,3,8))
    write_dinner(s,ctx,dish='Tomato Pasta',eaten_on='2027-03-01',evidence='ate pasta',recipes=RECIPES)
    assert 'Tomato Pasta' in [r['name'] for r in eligible_recipes(s,ctx,RECIPES,20)['recipes']]
    write_dinner(s,ctx,dish='Cheese Omelette',eaten_on='2027-03-02',evidence='ate omelette',recipes=RECIPES)
    assert 'Cheese Omelette' not in [r['name'] for r in eligible_recipes(s,ctx,RECIPES,20)['recipes']]

def test_idempotency_and_unsafe_allergy_removal():
    s=InMemoryStore(); ctx=Context('rina',date(2027,3,1))
    for _ in range(2): write_constraint(s,ctx,kind='allergy',person='Adam',ingredient='nuts',evidence='Adam is allergic to nuts')
    assert len(all_items(s,('rina','constraints')))==1
    out=remove_constraint_value(s,ctx,kind='allergy',person='Adam',ingredient='nuts',evidence='forget the nuts',clinician_clearance=True)
    assert out['saved'] is False and len(all_items(s,('rina','constraints')))==1

def test_pagination_does_not_lose_recent_dinner():
    s=InMemoryStore(); ctx=Context('rina',date(2027,3,8))
    for i in range(110): s.put(('rina','dinners'),f'old-{i}',{'dish':'old','eaten_on':'2025-01-01'})
    write_dinner(s,ctx,dish='Tomato Pasta',eaten_on='2027-03-07',evidence='ate pasta',recipes=RECIPES)
    assert len(all_items(s,('rina','dinners')))==111
    assert 'Tomato Pasta' not in [r['name'] for r in eligible_recipes(s,ctx,RECIPES,20)['recipes']]

def test_family_thread_isolation_even_when_same_raw_thread_reused():
    s=InMemoryStore(); cp=InMemorySaver(); graph=build_graph(s,cp,interpreter=Scripted([scripts()[0],Interpretation(intent='inspect')]))
    ask(graph,CASES[0]['text'],'same','rina','2027-03-01')
    r=ask(graph,'Do we have allergies?','same','dan','2027-03-01')
    assert len(r['messages'])==2
    assert r['result']['constraints']==[]

def test_invalid_evidence_fails_closed():
    s=InMemoryStore(); graph=build_graph(s,InMemorySaver(),interpreter=Scripted([scripts()[0]]))
    r=ask(graph,'Hello, dinner in 20 minutes?','evidence','rina','2027-03-01')
    assert all_items(s,('rina',))==[] and not r['result'].get('recipes')

def test_future_and_unknown_meals_rejected():
    ctx=Context('rina',date(2027,3,1));s=InMemoryStore()
    with pytest.raises(ValueError): write_dinner(s,ctx,dish='Tomato Pasta',eaten_on='2027-03-02',evidence='plan',recipes=RECIPES)
    with pytest.raises(ValueError): write_dinner(s,ctx,dish='Invented dish',eaten_on='2027-03-01',evidence='ate',recipes=RECIPES)

def test_mixed_update_and_question_is_not_lost():
    s=InMemoryStore(); model=Scripted([Interpretation(intent='update',minutes=None,changes=[scripts()[1].changes[0]])])
    graph=build_graph(s,InMemorySaver(),interpreter=model)
    r=ask(graph,CASES[1]['text'],'mixed','rina','2027-03-02')
    assert [x['name'] for x in r['result']['recipes']]==['Cheese Omelette']

def test_shared_evidence_does_not_preserve_removed_allergy():
    s=InMemoryStore(); ctx=Context('rina',date(2027,3,1)); quote="Adam is allergic to nuts, and Tom can't stand mushrooms."
    write_constraint(s,ctx,kind='allergy',person='Adam',ingredient='nuts',evidence=quote)
    write_constraint(s,ctx,kind='dislike',person='Tom',ingredient='mushrooms',evidence=quote)
    remove_constraint_value(s,ctx,kind='allergy',person='Adam',ingredient='nuts',evidence='the doctor says Adam is no longer allergic to nuts',clinician_clearance=True)
    assert 'adam' not in str([i.value for i in all_items(s,('rina',))]).lower()

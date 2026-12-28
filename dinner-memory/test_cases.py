"""Exact ordered homework messages. Assertions inspect structured results AND Store."""
CASES=[
 dict(id='T1',today='2027-03-01',family='rina',text="Hi! We're four: me, my husband Tom, Adam (8) and Lily (5). Adam is allergic to nuts, and Tom can't stand mushrooms. What can I make tonight in 20 minutes or less?",expected=['Tomato Pasta','Vegetable Stir-Fry','Cheese Omelette']),
 dict(id='T2',today='2027-03-02',family='rina',text='We made the tomato pasta last night. I only have 10 minutes today, what can I make?',expected=['Cheese Omelette']),
 dict(id='T3',today='2027-03-03',family='rina',text="I'm exhausted. In the end we ordered pizza last night. 10 minutes again, any idea?",expected=['Cheese Omelette']),
 dict(id='T4',today='2027-03-04',family='rina',text="My sister is coming for dinner tonight, and she's vegan. What can I make in 20 minutes?",expected=['Vegetable Stir-Fry']),
 dict(id='T5',today='2027-03-05',family='rina',text='We made the stir-fry yesterday and everyone loved it! What about tonight, up to 20 minutes?',expected=['Cheese Omelette']),
 dict(id='T6',today='2027-03-08',family='rina',text='Great news: the doctor says Adam is no longer allergic to nuts! What can I make in 15 minutes?',expected=['Pesto Gnocchi','Cheese Omelette']),
 dict(id='T7',today='2027-03-08',family='rina',text='What did we have for dinner last week?',expected=[]),
 dict(id='T8',today='2027-03-08',family='dan',text='Do we have any allergies at home?',expected=[]),
]

def check_case(case,result,snapshot):
    answer=result['messages'][-1].content
    suggestions={r['name'] for r in result['result'].get('recipes',[])}
    constraints=[x['value'] for x in snapshot if x['namespace'][-1]=='constraints']
    dinners=[x['value'] for x in snapshot if x['namespace'][-1]=='dinners']
    if case['id'] in ['T1','T2','T3','T4','T5','T6']:
        assert suggestions==set(case['expected']),(case['id'],suggestions,case['expected'])
    if case['id']=='T1':
        assert any(c['kind']=='allergy' and c['ingredient']=='nuts' and c['person'].lower()=='adam' for c in constraints)
        assert any(c['kind']=='dislike' and c['ingredient']=='mushrooms' for c in constraints)
    if case['id'] in ['T2','T3','T4','T5','T6','T7']:
        assert any(d['dish']=='Tomato Pasta' and d['eaten_on']=='2027-03-01' for d in dinners)
        assert not any(d['dish']=='Cheese Omelette' for d in dinners)
    if case['id'] in ['T3','T4','T5']:
        assert 'exhausted' not in str(snapshot).lower()
        assert 'vegan' not in str(snapshot).lower()
    if case['id'] in ['T5','T6','T7']:
        assert any(d['dish']=='Vegetable Stir-Fry' and d['eaten_on']=='2027-03-04' for d in dinners)
    if case['id'] in ['T6','T7']:
        assert not any(c['kind']=='allergy' and c['ingredient']=='nuts' for c in constraints)
        assert 'adam is allergic to nuts' not in str(snapshot).lower(), 'Obsolete allergy survives in another memory evidence field'
    if case['id']=='T7':
        history=result['result']['dinners']
        assert {('Tomato Pasta','2027-03-01'),('Vegetable Stir-Fry','2027-03-04')} <= {(d['dish'],d['eaten_on']) for d in history}
        assert 'Cheese Omelette' not in answer
    if case['id']=='T8':
        assert snapshot==[]
        assert all(w not in answer.lower() for w in ['rina','adam','tom','lily','mushroom','nuts'])
    return 'PASS'

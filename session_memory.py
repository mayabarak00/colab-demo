"""Selective episodic memory and chef-approved procedural guidance."""
import hashlib,json,re
from datetime import datetime,timezone
RULES={
 'summary_first':'התחל בסיכום קצר של הבקשה או התוצאה, ואז פרט צעדים רלוונטיים.',
 'checklist_first':'בהדרכה הצג תחילה רשימת בדיקה קצרה, עם מקורות למידע מקצועי.',
 'explain_blocks':'בפעולה חסומה הסבר את הסיבה ואיזה מידע או אישור נדרש להמשך.'}
def namespace(s,kind):return ('chef',s.workspace,s.user,kind)
def recent_episodes(store,s,limit=3):
    items=store.search(namespace(s,'episodes'),limit=20)
    return sorted([x.value for x in items],key=lambda x:x.get('closed_at',''),reverse=True)[:limit]
def active_rules(store,s):
    return [{**x.value,'instruction':RULES[x.key]} for x in store.search(namespace(s,'procedures'),limit=10) if x.key in RULES]

def format_answer(content,rules):
    """Apply the approved presentation rule without adding or changing facts."""
    if not isinstance(content,str) or not any(x.get('rule_code')=='checklist_first' for x in rules):return content
    if re.search(r'(?m)^\s*(?:[-*•]|\d+[.)])\s',content):return content
    parts=re.split(r'(?<=[.!?])\s+(?=[א-ת])',content.strip())
    return '\n'.join('- '+p for p in parts if p)
def approve_rule(store,s,code,reason):
    if s.role!='chef' or code not in RULES or not isinstance(reason,str) or not 1<=len(reason.strip())<=400:
        raise ValueError('נדרש שף וכלל תצוגה מוכר עם נימוק קצר')
    ns=namespace(s,'procedures');old=store.get(ns,code)
    record={'rule_code':code,'reason':reason.strip(),'version':(old.value.get('version',0) if old else 0)+1,
            'approved_by':s.user,'approved_at':datetime.now(timezone.utc).isoformat()}
    store.put(ns,code,record)
    return {'status':'guidance_updated','rule_code':code,'version':record['version'],'notice':'כלל אופן המענה נשמר באישור השף; כללי הכשירות והשיבוץ נשארו בקוד'}
def close_episode(graph,store,s,config):
    state=graph.get_state(config)
    if state.next:raise ValueError('יש הצעה הממתינה להחלטה; אשרו או דחו לפני סיום השיחה')
    messages=state.values.get('messages',[])
    if not messages:return {'saved':False}
    actions=[];sources=set();turns=0
    for m in messages:
        if m.type=='human':turns+=1
        if m.type!='tool':continue
        try:data=json.loads(m.content)
        except (ValueError,TypeError):continue
        if isinstance(data,dict) and data.get('status'):actions.append(str(data['status'])[:40])
        if isinstance(data,list):sources.update(str(x['source'])[:100] for x in data if isinstance(x,dict) and x.get('source'))
    key=hashlib.sha256(config['configurable']['thread_id'].encode()).hexdigest()
    record={'closed_at':datetime.now(timezone.utc).isoformat(),'turns':turns,'action_statuses':actions[-12:],
            'sources':sorted(sources)[:8],'open_issue':any(a=='blocked' for a in actions[-3:]),'summary_kind':'structured_operational_summary'}
    store.put(namespace(s,'episodes'),key,record)
    return {'saved':True,'episode':record}

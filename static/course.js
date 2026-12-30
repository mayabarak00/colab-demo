let thread=crypto.randomUUID(), pending=false, busy=false, reviewToken=null, savedPlan=null;
const el=id=>document.getElementById(id);
const labels={employee_id:'עובד',department:'מחלקה',date:'תאריך',start:'התחלה',end:'סיום',goal:'מטרת ההדרכה',source:'מקור',key:'העדפה',value:'ערך'};
const names={draft_training:'טיוטת הדרכה',draft_shift:'הצעת משמרת',save_preference:'שמירת העדפה',forget_preference:'מחיקת העדפה'};
const values={answer_style:'סגנון תשובה',language:'שפה',short:'קצר',detailed:'מפורט',he:'עברית',en:'אנגלית'};
function describe(name,args){return (names[name]||name)+'\n'+Object.entries(args||{}).map(([k,v])=>(labels[k]||k)+': '+(values[v]||v)).join('\n');}
function state(){el('thread').textContent=' · '+thread.slice(0,8);el('send').disabled=busy||pending;el('new').disabled=busy||pending;el('approve').disabled=busy;el('reject').disabled=busy;document.querySelectorAll('[data-review-draft]').forEach(b=>b.disabled=busy||pending);}
function line(who,text){const p=document.createElement('p');p.textContent=who+': '+text;el('conversation').append(p);}
function table(headers,rows){const t=document.createElement('table'),head=document.createElement('tr');headers.forEach(h=>{const th=document.createElement('th');th.textContent=h;head.append(th)});t.append(head);rows.forEach(row=>{const tr=document.createElement('tr');row.forEach(v=>{const td=document.createElement('td');td.textContent=String(v??'');tr.append(td)});t.append(tr)});return t;}
function workspace(d){
  if(d.shifts){el('schedule').replaceChildren();if(d.shifts.length)el('schedule').append(table(['עובד','מחלקה','תאריך','שעות','מצב','אישור'],d.shifts.map(s=>[s.employee_name,s.department,s.date,s.start+'–'+s.end,s.status,s.approved_by||'טרם אושרה'])));else el('schedule').textContent='עדיין אין משמרות בסידור העבודה.';}
  if(d.drafts){el('drafts').replaceChildren();if(!d.drafts.length)el('drafts').textContent='עדיין אין הצעות שמורות.';d.drafts.forEach(draft=>{const card=document.createElement('article');card.className='card';const info=document.createElement('p');info.style.whiteSpace='pre-wrap';info.textContent=describe(draft.kind,draft.payload);card.append(info);const status=document.createElement('p');status.textContent=draft.status==='scheduled'?'נוצרה משמרת בסידור העבודה':draft.status==='requires_reapproval'?'נדרש אישור מחדש בעקבות שינוי': 'טיוטה שמורה';card.append(status);if(draft.kind==='draft_shift'&&draft.status==='reviewed_draft'){const b=document.createElement('button');b.textContent='בדיקה ואישור לשיבוץ';b.dataset.reviewDraft=draft.id;b.onclick=()=>request('/api/course/schedule/preview',{id:draft.id});card.append(b);}el('drafts').append(card);});}
  el('draft-error').textContent=d.draft_error||'';
}
function proposal(d){
  if(d.preview){savedPlan={id:d.preview.request_key,review_token:d.preview.fingerprint};reviewToken=null;pending=true;el('proposal').textContent=d.preview.employee_name+'\n'+describe('draft_shift',d.preview.payload);el('review-notice').textContent='אישור השף ייצור משמרת מאושרת בסידור העבודה לאחר בדיקה חוזרת.';el('approve').textContent='אישור השף ושיבוץ';}
  else if('pending' in d){savedPlan=null;pending=!!d.pending.length;reviewToken=d.pending[0]?.review_token||null;el('proposal').textContent=d.pending.flatMap(p=>p.proposals.map(c=>(c.scheduling?.employee_name?c.scheduling.employee_name+'\n':'')+describe(c.name,c.args))).join('\n\n');el('review-notice').textContent=d.pending[0]?.notice||'בדקי את הפרטים לפני אישור.';el('approve').textContent=reviewToken?'אישור השף ושיבוץ':'אישור ושמירה';}
  el('review').hidden=!pending;
}
async function refreshWorkspace(){try{const r=await fetch('/api/course/state');const d=await r.json();if(!r.ok)throw Error(d.error);workspace(d);state();}catch(e){el('draft-error').textContent=e.message;}}
async function request(path,data){busy=true;state();try{const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({thread,...data})});const d=await r.json();if(!r.ok)throw Error(d.error||'הבקשה נכשלה');if(d.backend)el('backend').textContent=d.backend;workspace(d);proposal(d);if(d.text)line('SousChef',d.text);for(const a of d.actions||[]){if(a.status==='blocked')line('בדיקת המערכת','השיבוץ לא בוצע: '+a.error);else if(a.status==='scheduled')line('בדיקת המערכת','המשמרת נוצרה בסידור העבודה.');}}catch(e){line('הודעת מערכת',e.message);}finally{busy=false;state();await refreshWorkspace();}}
el('form').addEventListener('submit',e=>{e.preventDefault();const message=el('message').value.trim();if(!message||busy||pending)return;line('את',message);el('message').value='';request('/api/course/chat',{message});});
function decide(approved){if(savedPlan)return request('/api/course/schedule/confirm',{...savedPlan,approved});return request('/api/course/review',{approved,review_token:reviewToken});}
el('approve').onclick=()=>decide(true);
el('reject').onclick=()=>decide(false);
el('new').onclick=()=>{if(pending||busy)return;thread=crypto.randomUUID();el('conversation').replaceChildren();state();};
el('refresh-schedule').onclick=refreshWorkspace;
state();refreshWorkspace();setInterval(()=>{if(!document.hidden&&!busy)refreshWorkspace();},7000);

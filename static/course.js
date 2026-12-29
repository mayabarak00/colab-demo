let thread=crypto.randomUUID(), pending=false, busy=false;
const el=id=>document.getElementById(id);
function state(){el('thread').textContent=' · '+thread.slice(0,8);el('send').disabled=busy||pending;el('new').disabled=busy||pending;el('approve').disabled=busy;el('reject').disabled=busy;}
const labels={employee_id:'עובד',department:'מחלקה',date:'תאריך',start:'התחלה',end:'סיום',goal:'מטרת ההדרכה',source:'מקור',key:'העדפה',value:'ערך'};
const names={draft_training:'טיוטת הדרכה',draft_shift:'טיוטת משמרת',save_preference:'שמירת העדפה',forget_preference:'מחיקת העדפה'};
const values={answer_style:'סגנון תשובה',language:'שפה',short:'קצר',detailed:'מפורט',he:'עברית',en:'אנגלית'};
function describe(name,args){return (names[name]||name)+'\n'+Object.entries(args||{}).map(([k,v])=>(labels[k]||k)+': '+(values[v]||v)).join('\n');}
function line(who,text){const p=document.createElement('p');p.textContent=who+': '+text;el('conversation').append(p);}
async function request(path,data){busy=true;state();try{const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({thread,...data})});const d=await r.json();if(!r.ok)throw Error(d.error||'הבקשה נכשלה');el('backend').textContent=d.backend;pending=!!d.pending.length;el('review').hidden=!pending;el('proposal').textContent=d.pending.flatMap(p=>p.proposals.map(c=>describe(c.name,c.args))).join('\n\n');if(d.text)line('SousChef',d.text);el('drafts').textContent=d.drafts.length?d.drafts.map(d=>describe(d.kind,d.payload)+'\nטיוטה שנבדקה; אין שיבוץ בפועל').join('\n\n'):'עדיין אין טיוטות.';}catch(e){line('הודעת מערכת',e.message);}finally{busy=false;state();}}
el('form').addEventListener('submit',e=>{e.preventDefault();const message=el('message').value.trim();if(!message||busy||pending)return;line('את',message);el('message').value='';request('/api/course/chat',{message});});
el('approve').onclick=()=>request('/api/course/review',{approved:true});
el('reject').onclick=()=>request('/api/course/review',{approved:false});
el('new').onclick=()=>{if(pending||busy)return;thread=crypto.randomUUID();el('conversation').replaceChildren();state();};state();

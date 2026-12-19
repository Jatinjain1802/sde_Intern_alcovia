const $=s=>document.querySelector(s)
const icons={
calendar:'M4 5h16v16H4z M8 3v4m8-4v4M4 10h16M8 14h2m4 0h2m-8 3h2',
reset:'M3 11a9 9 0 1 1 2 7M3 4v7h7',
clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
people:'M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0M16 4a3.5 3.5 0 0 1 0 7m1 4q5 0 5 6',
road:'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15',
chart:'M4 4v16h17M8 15l4-5 4 2 5-7',
faq:'M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1zM12 6v14',
coach:'M3 15v-4a9 9 0 0 1 18 0v5q0 5-7 5h-2M3 11h4v6H3zM17 11h4v6h-4z',
feedback:'M3 4h18v14H9l-6 4zM7 9h10m-10 4h6',
down:'M6 9l6 6 6-6',right:'M9 6l6 6-6 6',menu:'M3 6h18M3 12h18M3 18h18',close:'M6 6l12 12M18 6 6 18',
code:'M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3q-1 .4-1 2m0 3h.01',
move:'M4 5h16v6M4 5v15h8M8 3v4m8-4v4M4 10h16m-7 11 1-4 6-6 3 3-6 6z',
star:'M12 3q1 8 9 9-8 1-9 9-1-8-9-9 8-1 9-9z'
}
const icon=k=>`<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[k]}"/></svg>`
document.querySelectorAll('[data-icon]').forEach(n=>n.innerHTML=icon(n.dataset.icon))
const pages={
 list_students:['Students','people','Search the students linked to your profile.'],
 get_roadmap:['Roadmap','road','Explore goals and milestones.'],
 list_sessions:['Sessions','calendar','View upcoming and past mentor sessions.'],
 get_progress:['Progress','chart','Review progress entries by date.'],
 search_faqs:['Program FAQs','faq','Find answers in the current program policies.'],
 reschedule_session:['Reschedule','move','Choose a booking and a new start time.'],
 escalate_to_coach:['Ask a coach','coach','Create a follow-up task for the assigned coach.'],
 log_feedback:['Feedback','feedback','Record a comment about the program.']
}
const buttons=Object.entries(pages).map(([key,[title,img]])=>`<button data-page="${key}">${icon(img)}${title}</button>`)
$('#nav').innerHTML='<div class="tiny">Explore</div>'+buttons.slice(0,5).join('')+'<div class="tiny">Actions</div>'+buttons.slice(5).join('')
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const initials=name=>name.trim().split(/ +/).map(w=>w[0]).join('').slice(0,2).toUpperCase()
const tag=t=>`<span class="tag ${esc(t)}">${esc(t[0].toUpperCase()+t.slice(1).replaceAll('_',' '))}</span>`
const format=(value,options)=>new Date(value).toLocaleString('en-US',{timeZone:'Asia/Kolkata',...options})
const day=v=>format(v,{day:'numeric',month:'short',year:'numeric'})
const hour=v=>format(v,{hour:'numeric',minute:'2-digit'})
const actor=$('#as'), main=$('#main'), dlg=$('#dialog')
const worker=new Worker('worker.js'), queue=new Map()
let seq=0, people=[], specs=[], user, students=[], sid, page='list_sessions', status='upcoming', last, rows=[], generation=0, timer
const rpc=(name,args={})=>new Promise((resolve,reject)=>{
 const id=++seq,body={caller_id:user.id,role:user.role,args}
 queue.set(id,{resolve:result=>resolve({name,body,result}),reject})
 worker.postMessage({id,name,body})
})
function failure(){
 main.innerHTML='<div class="panel empty">Could not load the demo. Check your connection and reload.</div>'
 for(const waiter of queue.values())waiter.reject(Error('Runtime unavailable'))
 queue.clear()
}
worker.onerror=failure
worker.onmessage=({data:d})=>{
 if(d.people){
  people=d.people;specs=d.specs
  actor.innerHTML=['parent','teen','coach'].map(role=>`<optgroup label="${role.toUpperCase()}">${people.filter(x=>x.role===role).map(x=>`<option value="${x.id}">${esc(x.name)} · ${x.id}</option>`).join('')}</optgroup>`).join('')
  actor.disabled=false
  actor.onchange=choose
  choose()
 }else if(d.error)failure()
 else{queue.get(d.id)?.resolve(d.result);queue.delete(d.id)}
}
async function choose(){
 const rev=++generation
 user=people.find(x=>x.id===actor.value)
 $('#who').textContent=user.name;$('#initial').textContent=initials(user.name)
 $('#role').textContent=user.role[0].toUpperCase()+user.role.slice(1)+' · '+user.id
 const res=await rpc('list_students')
 if(rev!==generation)return
 students=res.result.data.students
 sid=students[0]?.student_id
 go(page)
}
function go(to,booking){
 page=to;status='upcoming';document.body.classList.remove('open')
 document.querySelectorAll('[data-page]').forEach(b=>{b.classList.toggle('active',b.dataset.page===page);if(b.dataset.page===page)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')})
 render(booking)
 window.scrollTo(0,0)
}
function panel(html){return '<div class="panel">'+html+'</div>'}
const empty=msg=>`<div class="empty">${esc(msg)}</div>`
function errorBox(e){return `<div class="panel warning"><div class="item"><b>${esc(e.code.replaceAll('_',' '))}</b><p>${esc(e.message)}</p></div></div>`}
const btn=(action,title,img='')=>`<button data-do="${action}">${img?icon(img):''}${title}</button>`
function heading(){
 const select=['list_students','search_faqs'].includes(page)?'':`<select aria-label="Student" id="student">${students.map(s=>`<option value="${s.student_id}" ${s.student_id===sid?'selected':''}>${esc(s.name)}</option>`).join('')}</select>`
 return `<div class="heading"><div><h1>${pages[page][0]}</h1><p>${pages[page][2]}</p></div><div class="group">${select}${btn('api','View API','code')}</div></div>`
}
function notify(msg){clearTimeout(timer);$('#toast').textContent=msg;timer=setTimeout(()=>$('#toast').textContent='',3200)}
function modal(title,html){
 $('#modal').innerHTML=`<div class="top"><h2>${esc(title)}</h2><button aria-label="Close" data-do="close">${icon('close')}</button></div>${html}`
 if(!dlg.open)dlg.showModal()
 dlg.scrollTop=0
}
function sessions(r){
 const items=r.data?.sessions||[]
 rows=items
 const upcoming=status==='upcoming'&&items[0]
 const hero=upcoming?`<section class="hero"><div class="label">${icon('star')}Next session</div><h2>1:1 with ${esc(upcoming.mentor_name)}</h2>
 <div class="hero-meta"><span>${icon('calendar')}${day(upcoming.start)}</span><span>${icon('clock')}${hour(upcoming.start)} IST · ${upcoming.duration_min} min</span></div>
 ${btn('next','Reschedule','move')}</section>`:''
 const tabs=['upcoming','past','all'].map(key=>`<button data-status="${key}" class="${status===key?'on':''}" aria-pressed="${key===status}">${key[0].toUpperCase()+key.slice(1)}</button>`).join('')
 const list=items.map((s,i)=>`<button class="session" data-row="${i}">
 <div class="time"><span class="avatar v${i%4}">${initials(s.mentor_name)}</span><div><b>${esc(s.mentor_name)}</b><small>Mentor 1:1</small></div></div>
 <div><b>${day(s.start)}</b><small>${hour(s.start)} IST · ${s.duration_min} min</small></div>
 ${tag(s.status)}${icon('right')}</button>`).join('')
 return hero+panel(`<div class="card-head"><h2>Session list</h2><div class="tabs">${tabs}</div></div>`+(r.ok?list||empty('No matching sessions.'):empty(r.error.message+' Choose All to inspect the source booking.')))
}
function showStudent(s){
 return `<div class="item top"><div class="time"><span class="avatar">${initials(s.name)}</span><div><b>${esc(s.name)}</b><small>Grade ${s.grade} · ${s.student_id} · Coach ${s.coach_id}</small></div></div><div class="group">${tag(s.status)}<button data-open="${s.student_id}">View roadmap</button></div></div>`
}
function form(html,action){return panel(`<form class="form" id="run">${html}<button class="primary">${action}</button></form>`)}
function reply(r){
 if(!r.ok)return errorBox(r.error)
 const d=r.data
 if(d.students)return panel(d.students.map(showStudent).join('')||empty('No student matched your search.'))
 if(d.results)return panel(d.results.map(f=>`<div class="item"><h3>${esc(f.question)}</h3><p>${esc(f.answer)}</p><small>Updated ${day(f.updated_at)} · ${f.faq_id}</small></div>`).join('')||empty('No matching policy. Try a more specific question or ask a coach.'))
 if(d.entries)return panel(d.entries.map(e=>`<div class="item"><b>${day(e.date)}</b><p>${esc(e.text)}</p></div>`).join('')||empty('No entries in this period.'))
 if(d.goals)return d.goals.map(g=>panel(`<div class="card-head"><h2>${esc(g.title)}</h2><small>Updated ${day(d.updated_at)}</small></div>`+g.milestones.map(m=>`<div class="item top"><div><b>${esc(m.title)}</b><small>Due ${day(m.due_date)}</small></div>${tag(m.status)}</div>`).join(''))).join('')
 return ''
}
async function render(booking){
 const rev=++generation
 last=null
 const id={student_id:sid}, help='<small>Sample data only. Keep personal details out of this demo.</small>'
 let content='',lookup,args={}
 switch(page){
 case 'list_sessions':{
  const result=await rpc(page,{...id,...(status==='all'?{}:{status})})
  if(rev!==generation)return
  last=result;content=sessions(last.result);break
 }
 case 'list_students':
  content=form('<label>Student name<input name="name" placeholder="Search by name or leave blank to see all"></label>','Find students');lookup=true;break
 case 'get_progress':
  content=form('<div class="row"><label>From<input type="date" name="from"></label><label>To<input type="date" name="to"></label></div>','Filter progress');args=id;lookup=true;break
 case 'get_roadmap':lookup=true;args=id;break
 case 'search_faqs':
  args={query:'How do I reschedule a session?'}
  content=form(`<label>Question<input name="query" value="${args.query}" required></label><div class="row">${['Refund policy','Winter break','Mentor change','Session duration'].map(q=>`<button type="button" class="quiet" data-query="${q}">${q}</button>`).join('')}</div>`,'Search policies')
  lookup=true;break
 case 'reschedule_session':{
  const source=await rpc('list_sessions',id)
  if(rev!==generation)return
  const choices=source.result.data?.sessions.filter(s=>s.status==='scheduled'&&Date.parse(s.start)>Date.parse('2026-12-21T10:00:00+05:30'))||[]
  if(!choices.length){content=panel(empty(source.result.error?.message||'No upcoming bookings for this student.'));break}
  content=form(`<label>Session<select name="session_id">${choices.map(s=>`<option value="${s.session_id}" ${booking===s.session_id?'selected':''}>${esc(s.mentor_name)} · ${day(s.start)} · ${hour(s.start)} IST · ${s.session_id}</option>`).join('')}</select></label>
  <div class="row"><label>New date<input type="date" name="date" value="2026-12-28" required></label><label>Start time (IST)<input type="time" name="time" value="17:30" required></label></div>
  <small>Both start times need 12 hours’ notice. Three moves per student per month. Winter break runs from Dec 30 to Jan 3.</small>`,'Confirm new time')
  break
 }
 case 'escalate_to_coach':
  content=form('<label>Reason<select name="reason"><option value="mentor_change">Mentor change</option><option value="scheduling">Scheduling</option><option value="progress">Progress</option><option value="support">Other support</option></select></label><label>Summary<textarea required placeholder="What help does the student need?" name="summary"></textarea></label>'+help,'Create demo task');break
 case 'log_feedback':
  content=form('<label>Feedback<textarea name="text" required placeholder="How did the last workshop go?"></textarea></label>'+help,'Save demo feedback');break
 }
 if(lookup){
  const result=await rpc(page,args)
  if(rev!==generation)return
  last=result
 }
 main.innerHTML=heading()+content+'<div aria-live="polite" id="answer">'+(lookup?reply(last.result):'')+'</div>'
 if($('#student'))$('#student').onchange=e=>{sid=e.target.value;go(page)}
 if($('#run'))$('#run').onsubmit=submit
}
function argumentsFor(form){
 const args=Object.fromEntries([...new FormData(form)].filter(([,v])=>v!==''))
 if(page==='reschedule_session')return {session_id:args.session_id,new_datetime:args.date+'T'+args.time+':00+05:30'}
 if(!['list_students','search_faqs'].includes(page))args.student_id=sid
 return args
}
async function submit(e){
 e.preventDefault()
 const form=e.target, rev=++generation
 const submitter=form.querySelector('.primary')
 submitter.disabled=true
 const result=await rpc(page,argumentsFor(form))
 submitter.disabled=false
 if(rev!==generation)return
 last=result
 let html=reply(last.result)
 if(last.result.ok&&last.result.data.task)html=panel(empty('Task '+last.result.data.task.task_id+' recorded for coach '+last.result.data.task.coach_id+'. No message was sent.'))
 if(last.result.ok&&last.result.data.feedback)html=panel(empty('Feedback saved · '+last.result.data.feedback.feedback_id))
 if(last.result.ok&&last.result.data.session){
  const s=last.result.data.session
  html=panel(`<div class="item"><h3>Session moved</h3><p>${esc(s.mentor_name)} · ${day(s.start)} · ${hour(s.start)} IST</p>${btn('sessions','View sessions')}</div>`)
 }
 if(last.result.ok&&['reschedule_session','escalate_to_coach','log_feedback'].includes(page)){
  form.closest('.panel').remove()
  html+='<div class="row">'+btn('again','Start another request')+'</div>'
 }
 $('#answer').innerHTML=html
}
function api(){
 const spec=specs.find(t=>t.name===page)
 const formatted=o=>'<pre>'+esc(JSON.stringify(o,null,2))+'</pre>'
 const request=last?.body||{caller_id:user.id,role:user.role,args:$('#run')?argumentsFor($('#run')):{}}
 modal('Tool inspector',`<p>${esc(spec.description)}</p><h3>POST /tools/${page}</h3><p>${last?'Last request':'Example input'}</p>${formatted(request)}${last?'<h3>Response</h3>'+formatted(last.result):''}<details><summary>Argument schema</summary>${formatted(spec.parameters)}</details><small>Executed in this tab with the Python tool functions.</small>`)
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button')
 if(!b)return
 if(b.id==='menu'){document.body.classList.add('open');$('#closeNav').focus();return}
 if(b.id==='closeNav'){document.body.classList.remove('open');$('#menu').focus();return}
 if(b.dataset.do==='close'){dlg.close();return}
 if(b.dataset.do==='help'){
  modal('How it works','<p>This playground uses fictional records and a fixed clock of 21 Dec 2026 at 10 AM IST.</p><p>Choose a parent, teen or coach under Viewing as. Try Manish Sethi to switch between two children. Open View API to see what the assistant sends and receives.</p><p>The original Python tools run in this tab. Changes last until you reset or reload. No messages are sent. The role picker simulates a login and is for demonstration only.</p>');return
 }
 if(!user)return
 const d=b.dataset
 if(d.page){go(d.page);return}
 if(d.status){status=d.status;render();return}
 if(d.open){sid=d.open;go('get_roadmap');return}
 if(d.query){$('#run input').value=d.query;$('#run').requestSubmit();return}
 if(d.row!==undefined){
  const s=rows[+d.row]
  modal(s.mentor_name,`<p>Mentor 1:1 · ${s.session_id} · ${esc(s.status)}</p><p>${day(s.start)} · ${hour(s.start)} IST · ${s.duration_min} min</p><h3>Family summary</h3><p>${esc(s.summary||'No summary available.')}</p>${s.status==='scheduled'&&Date.parse(s.start)>Date.parse('2026-12-21T10:00:00+05:30')?`<button class="primary" data-book="${s.session_id}">Reschedule</button>`:''}`);return
 }
 if(d.book){dlg.close();go('reschedule_session',d.book);return}
 switch(d.do){
 case 'api':api();break
 case 'sessions':go('list_sessions');break
 case 'again':go(page);break
 case 'next':go('reschedule_session',rows[0].session_id);break
 case 'reset':modal('Reset this demo?', '<p>This clears all changes in this tab, including bookings, coach tasks and feedback.</p><div class="row"><button class="primary" data-do="confirm">Reset demo</button><button data-do="close">Cancel</button></div>');break
 case 'confirm':await rpc('reset');dlg.close();actor.value='P001';page='list_sessions';await choose();notify('Sample data restored');break
 }
})
$('#shade').onclick=()=>document.body.classList.remove('open')
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!dlg.open)document.body.classList.remove('open')})

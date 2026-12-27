const $=s=>document.querySelector(s), main=$('main'), dialog=$('dialog')
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const btn=(a,t,c='')=>'<button type="button" data-act="'+a+'" class="'+c+'">'+t+'</button>'
const categories=['Bags','Bottles','Electronics','Books','Accessories','Keys','Other']
const options=list=>list.map(x=>'<option>'+x+'</option>').join('')
let state, user, page='home',timer
function notify(msg){
 let el=$('#toast'); el.textContent=msg;el.hidden=false;clearTimeout(timer);timer=setTimeout(()=>el.hidden=true,3800)
}
function welcome(signup=false){
 const title=signup?'Join the board':'Welcome back'
 main.innerHTML='<section class="welcome"><div class="intro"><div class="eyebrow">FINDIT · MEMBERS ONLY</div><h1>Lost it? Let’s find it.</h1><p>Compare photos, report lost belongings and arrange a handover with people on your board.</p><img src="/static/hero.png" alt=""></div><form class="access" id="auth" data-mode="'+(signup?'register':'login')+'"><h2>'+title+'</h2><p>'+(signup?'Your host has the signup code. You’ll only need it once.':'Sign in to see your group’s lost and found reports.')+'</p>'+(signup?'<label>Display name<input name="name" required maxlength="50" autocomplete="nickname"></label>':'')+'<label>Email<input name="email" type="email" required maxlength="180" autocomplete="email"></label><label>Password<input name="password" type="password" required minlength="8" maxlength="128" placeholder="At least 8 characters" autocomplete="'+(signup?'new-password':'current-password')+'"></label>'+(signup?'<label>Signup code<input name="code" required maxlength="32" autocomplete="off" spellcheck="false" placeholder="Code from your host"></label><small>Only the other party in an approved claim sees your email. Use a unique test password.</small>':'')+'<div role="alert" id="authError"></div><button class="primary">'+(signup?'Create account':'Sign in')+'</button>'+btn(signup?'login':'register',signup?'Already a member? Sign in':'New here? Create account','secondary')+'</form></section>'
}
async function api(path,data){
 const res=await fetch('/api/'+path,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-FindIt':'1'},body:JSON.stringify(data)})
 if(!res.ok){
 if(res.status===401&&path!=='account/login'){dialog.close();user=null;state=null;$('#account').innerHTML='';welcome()}
 throw Error((await res.json()).detail||'Please try again')
 }
 return res.json()
}
function modal(title,content){
 dialog.innerHTML='<div class="row between"><h2>'+esc(title)+'</h2>'+btn('cancel','×','close')+'</div>'+content+'<div id="error" role="alert"></div>'
 if(!dialog.open) dialog.showModal()
 dialog.scrollTop=0
}
function report(kind){
 const today=new Date()
 modal('Report a '+kind.toLowerCase()+' item','<form id="report"><input type="hidden" name="kind" value="'+kind+'"><label>Item name<input name="title" placeholder="e.g. Steel bottle" required maxlength="80"></label><div class="row"><label>Category<select name="category">'+options(categories)+'</select></label><label>Color<input name="color" maxlength="35" placeholder="Optional"></label></div><label>Where was it '+kind.toLowerCase()+'?<input name="place" maxlength="80" required placeholder="e.g. Library"></label><label>Date<input type="date" name="day" required max="'+new Date(today-today.getTimezoneOffset()*60000).toISOString().slice(0,10)+'"></label><label>Description for members · optional<textarea name="description" maxlength="600" placeholder="Keep identifying marks and contact details private."></textarea></label><label>Photos · up to 3 angles (optional)<input multiple type="file" accept="image/jpeg,image/png,image/webp" id="upload"></label><small>Select front, side or back views of the same object. Avoid faces, ID cards and personal details.</small><button class="primary">Publish & find matches</button></form>')
}
const visual=r=>'<div class="visual">'+(r.image?'<img loading="lazy" src="/api/photo/'+r.id+'" alt="'+esc(r.title)+'">':'<strong class="muted">'+esc(r.category)+'</strong>')+'<span class="tag '+r.kind+'">'+r.kind+'</span></div>'
const item=id=>state.items.find(r=>r.id==id)
function card(r,m){
 return '<button class="card" data-act="detail:'+r.id+'">'+visual(r)+'<div class="info">'+(m?'<span class="score">'+m.score+'% similarity</span>':'')+'<h3>'+esc(r.title)+'</h3><div class="row between"><small>'+esc(r.place)+'</small><small>'+new Date(r.day+'T12:00').toLocaleDateString('en-GB',{day:'numeric',month:'short'})+'</small></div>'+(m?'<small>'+Object.entries(m.parts).map(([k,v])=>k+' '+v+'%').join(' · ')+'</small>':'')+'</div></button>'
}
function browse(){
 const rows=state.items.filter(r=>r.status==='Open'&&(!$('#kind').selectedIndex||r.kind===$('#kind').value)&&(!$('#cat').selectedIndex||r.category===$('#cat').value)&&[r.title,r.description,r.color,r.place,r.category].join(' ').toLowerCase().includes($('#search').value.toLowerCase().trim()))
 $('#count').textContent=rows.length+' open report'+(rows.length===1?'':'s')
 $('.grid').innerHTML=rows.map(r=>card(r)).join('')||'<div class="empty"><h3>No reports here yet</h3><p>Try another search or post a report to start matching.</p>'+btn('report:Lost','Report an item','secondary')+'</div>'
}
function home(){
 main.innerHTML='<section class="hero"><img src="/static/hero.png" alt=""><div class="eyebrow">CAMPUS LOST & FOUND</div><h1>Lost it? Let’s find it.</h1><p>Post a report to compare photos and descriptions with items from other members. Your reports stay saved when you sign out.</p><div class="row">'+btn('report:Lost','I lost something','primary')+btn('report:Found','I found something','secondary')+'</div></section><div class="row between"><h2>Campus board</h2><span class="muted" id="count"></span></div><div class="tools"><input aria-label="Search reports" id="search" type="search" placeholder="Search items, colors or locations…"><select aria-label="Report type" id="kind">'+options(['All reports','Lost','Found'])+'</select><select aria-label="Category" id="cat">'+options(['All categories',...categories])+'</select></div><div class="grid"></div>'
 $('.tools').oninput=browse;browse()
}
function detail(r){
 const mine=r.owner===user?.id, claim=state.claims.find(c=>c.item===r.id)
 modal(r.title,visual(r)+Array.from({length:r.extras},(_,i)=>'<img width="110" alt="Additional view" src="/api/photo/'+r.id+'?slot='+(i+1)+'">').join('')+'<p>'+esc(r.category)+' · '+esc(r.color||'Color unspecified')+'<br>'+esc(r.place)+' · '+r.day+'</p><p>'+esc(r.description)+'</p>'+(mine?btn((r.image&&!r.description.trim()?'images:':'rank:')+r.id,'View matches','primary'):r.kind==='Found'?(claim?btn('desk','View claim · '+claim.status,'primary'):btn('claim:'+r.id,'Claim this item','primary')):btn('report:Found','Report a found item','primary')))
}
function desk(){
 let mine=state.items.filter(r=>r.owner===user.id)
 main.innerHTML='<div class="row between section"><h2>My activity</h2>'+btn('desk','Refresh','secondary')+'</div><div class="stats">'+mine.length+' reports · '+state.claims.filter(r=>r.status==='Pending').length+' pending claims · '+state.recovered+' reports closed across campus</div><h2>Claims</h2>'+ (state.claims.map(c=>{
 const own=c.owner===user.id
 return '<div class="panel"><div class="row between"><h3>'+esc(c.title)+'</h3><span class="tag">'+c.status+'</span></div><small>'+(own?'Claim by ':'Reported by ')+esc(c.name)+'</small><p>'+esc(c.proof)+'</p>'+(own&&c.status==='Pending'?'<small>Check the evidence carefully. Approval shares both email addresses and declines other claims.</small><div class="row">'+btn('Approved:'+c.id,'Approve','primary')+btn('Rejected:'+c.id,'Reject','secondary')+'</div>':'')+(c.contact?'Contact '+esc(c.contact)+' to arrange a handover.':'')+'</div>'
 }).join('')||'<p>No claims yet.</p>')+'<h2>My reports</h2>'+(mine.map(r=>'<div class="panel row between"><h3>'+esc(r.title)+' · '+r.kind+'</h3><div class="row"><span class="tag">'+r.status+'</span>'+(r.status!=='Recovered'?btn((r.image&&!r.description.trim()?'images:':'rank:')+r.id,'View matches','primary'):'')+(r.status!=='Recovered'?btn('close:'+r.id,'Mark recovered','secondary'):'')+'</div></div>').join('')||'<p>Publish your first report on the campus board.</p>')
}
async function refresh(target){
 state=await api('state');user=state.user
 page=target
 $('#home').hidden=$('#desk').hidden=!user
 $('#account').innerHTML=user?'<span>'+esc(user.name.slice(0,20))+'</span>'+btn('logout','Sign out','secondary'):'<small>Private board</small>'
 if(!user){
   welcome()
   if(state.classroom){
     const form=$('#auth')
     form.innerHTML='<h2>Class demonstration</h2><p>This temporary board uses fictional accounts. Choose Ravi to find his bottle or Asha to review a claim.</p>'+btn('class:ravi','View Ravi’s matches','primary')+btn('class:asha','Review as Asha','secondary')+'<small>Sign out to switch roles. Restart to reset the examples.</small>'
   }
   return
 }

 for(const id of ['home','desk']) $('#'+id).classList.toggle('active',page===id)
 if(page==='home')home()
 else if(page==='desk'&&user)desk()
 else if(user){
 const id=page.split(':')[1], images=page.startsWith('images:'), current=item(id)
 const results=await api('rank/'+id+(images?'?images=true':''))
 const previews=Array.from({length:current.extras+1},(_,i)=>'<img class="angle" alt="Your view '+(i+1)+'" src="/api/photo/'+id+'?slot='+i+'">').join('')
 const controls=current.image?'<section class="row section">'+previews+btn('preview:'+id,'Preview cutouts','secondary')+'</section><div class="row">'+btn('images:'+id,'Photos only',images?'primary':'secondary')+btn('rank:'+id,'Photos + details',images?'secondary':'primary')+(current.status==='Open'&&current.extras<2?btn('extra:'+id,'Add another angle','secondary'):'')+'</div>':''
 const hint=images?'Only photos are compared. Each match uses the closest pair of views.':'Photos and report details are combined.'
 main.innerHTML='<h2>Matches for '+esc(item(id).title)+'</h2>'+controls+'<p>'+hint+' Similarity alone cannot prove ownership.</p><div class="grid">'+(results.map(m=>item(m.id)?card(item(m.id),m):'').join('')||'<div class="empty">'+(images?'No matching reports with photos yet.':'No opposite reports yet. Check My activity later.')+'</div>')+'</div>'+btn('desk','Back to my activity','secondary')
 }else home()
 window.scrollTo(0,0)
}
async function run(action){
 const [a,id]=action.split(':')
 if(a==='cancel')return dialog.close()
 if(!user&&state.classroom&&a==='class'){
   const result=await api('class/'+id,{})
   return refresh(result.query?'images:'+result.query:'desk')
 }
 if(!user)return welcome(a==='register')
 if(a==='logout'){await api('account/logout',{});dialog.close();return refresh('home')}

 if(a==='detail')return detail(item(id))

 if(a==='report')return report(id)
 if(a==='preview'){
   modal('Matching preview','<p>Preparing your photos…</p><div id="cuts"></div>')
   const area=$('#cuts')
   for(let i=0;i<=item(id).extras;i++){
     const view=await api('preview/'+id+'?slot='+i)
     if(!area.isConnected || !dialog.open)return
     area.previousElementSibling.textContent='These are the images used for matching. Your original photos stay on the board.'
     area.insertAdjacentHTML('beforeend','<strong>View '+(i+1)+' · '+(view.isolated?'Background removed':'Original used · no clear object')+'</strong><div class="visual"><img alt="Matching preview" src="'+view.src+'"></div>')
   }
   return
 }
 if(a==='extra')return modal('Add another angle','<p>Choose a different view of the same item. Other members can see added photos.</p><form id="extra" data-id="'+id+'"><label>Additional photo<input type="file" id="upload" accept="image/jpeg,image/png,image/webp" required></label><button class="primary">Save & compare photos</button></form>')
 if(a==='claim')return modal('Prove ownership','<p>Describe a hidden mark or detail. Only the finder can review this claim. Approval shares your email with the finder.</p><form id="proof" data-id="'+id+'"><label>Private evidence<textarea name="proof" required minlength="10" maxlength="500"></textarea></label><button class="primary">Submit claim</button></form>')
 dialog.close()
 if(['Approved','Rejected'].includes(a)){await api('review/'+id+'/'+a,{});return refresh('desk')}
 if(a==='close'){
 if(!confirm('Has the item been returned? This closes the report and declines pending claims.'))return
 await api('close/'+id,{});return refresh('desk')
 }
 await refresh(action)
}
function error(e){if(dialog.open)$('#error').textContent=e.message;else notify(e.message)}
document.onclick=e=>{const b=e.target.closest('[data-act]');if(b)run(b.dataset.act).catch(error)}
document.onsubmit=async e=>{
 e.preventDefault()
 const form=e.target, data=Object.fromEntries(new FormData(form)), b=form.querySelector('.primary')
 b.disabled=true
 try{
if(form.id==='auth'){
 $('#authError').textContent=''
 await api('account/'+form.dataset.mode,data)
 form.reset()
 await refresh('home')
 }else if(form.id==='report'||form.id==='extra'){
 const files=Array.from($('#upload').files)
 if(files.length>3)throw Error('Choose at most three photos.')
 data.photos=[]
 for(const file of files){
 const url=URL.createObjectURL(file)
 try{
 const img=new Image()
 img.src=url
 await img.decode()
 const scale=Math.min(1,1000/Math.max(img.naturalWidth,img.naturalHeight))
 const canvas=document.createElement('canvas')
 canvas.width=Math.max(1,Math.round(img.naturalWidth*scale))
 canvas.height=Math.max(1,Math.round(img.naturalHeight*scale))
 canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height)
 const photo=canvas.toDataURL('image/jpeg',.9).split(',')[1]
 if(!photo)throw Error()
 data.photos.push(photo)
 }catch{throw Error('Cannot read this photo. Try a JPEG or a smaller image.')}
 finally{URL.revokeObjectURL(url)}
 }
 const extra=form.id==='extra'
 b.textContent='Comparing items…'
 const result=await api(extra?'views/'+form.dataset.id:'items',data)
 dialog.close()
 await refresh((extra||(files.length&&!data.description.trim())?'images:':'rank:')+result.id)
 notify(extra?'Photo added':'Report published')
 }else{
 await api('claim/'+form.dataset.id,data);dialog.close();await refresh('desk');notify('Claim sent')
 }
 }catch(e){if(form.id==='auth'&&$('#authError'))$('#authError').textContent=e.message;else error(e)}finally{b.disabled=false;if(b.textContent==='Comparing items…')b.textContent='Try again'}
}
window.addEventListener('pageshow',e=>{if(e.persisted)refresh('home').catch(error)})
refresh('home').catch(error)


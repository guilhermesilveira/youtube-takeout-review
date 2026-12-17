const $=id=>document.getElementById(id), key='yt-escolhas-'+ref, namesKey='yt-albuns-'+ref;
const bridge=window.webkit?.messageHandlers?.review, localFile=location.protocol==='file:';
const fold=v=>v.normalize('NFC').trim().toLocaleLowerCase('pt-BR');
const norm=v=>fold(v).normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const clean=v=>typeof v==='string'?v.trim():'';
const pad=v=>String(v).padStart(2,'0');
const size=b=>(b>=1e9?b/1e9:b/1e6).toLocaleString('pt-BR',{maximumFractionDigits:2})+(b>=1e9?' GB':' MB');
const duration=s=>(s>=3600?Math.floor(s/3600)+':':'')+pad(Math.floor(s/60)%60)+':'+pad(s%60);
const pretty=s=>s.split('-').reverse().join('/');
function validDate(value){
 if(typeof value!=='string'||!/^[1-9]\d{3}-\d\d-\d\d$/.test(value))return false;
 const date=new Date(value+'T00:00:00Z');
 return Number.isFinite(date.getTime())&&date.toISOString().slice(0,10)===value;
}
function parseDate(value){
 const v=value.trim();
 if(validDate(v))return v;
 const match=v.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/)||v.match(/^(\d{2})(\d{2})(\d{4})$/);
 if(!match)return '';
 const iso=match[3]+'-'+pad(match[2])+'-'+pad(match[1]);
 return validDate(iso)?iso:'';
}
const day=r=>r.customDate||r.meta.date||'';
const dateSource=r=>r.customDate?'Editada':r.meta.source||'';
const datesForSearch=r=>[day(r),r.meta.date,r.meta.fileDate,r.meta.photoDate,r.meta.titleDate].filter(Boolean).flatMap(s=>[s,pretty(s)]);
const placeName=r=>r.meta.location?.nome||r.meta.location?.proximidade||'';
const names=new Map();
let persistent=true, cache={}, playing=null, queue=[], visible=[], onlyPlayers=false, scroll=0;
function remember(v){v=clean(v);if(v&&!names.has(fold(v)))names.set(fold(v),v)}
try {
 cache=JSON.parse(localStorage.getItem(key)||'{}')||{};
 const prev=JSON.parse(localStorage.getItem(namesKey)||'[]');
 if(Array.isArray(prev))prev.forEach(remember);
 localStorage.setItem('yt-test-'+ref,'1');localStorage.removeItem('yt-test-'+ref);
}catch{persistent=false}
const rows=raw.map(([n,original,id,sent,bytes,seconds,status,photos,filename,prior,meta={},unmatched=false])=>{
 let [action,album,title,comment,customDate]=Array.isArray(cache[n])?cache[n]:[];
 if(!validDate(customDate))customDate='';
 if(!['guardar','pular'].includes(action))action='';
 album=clean(album);title=clean(title)||original;comment=clean(comment);
 if(action==='guardar')remember(album);
 return {n,original,id,sent,bytes,seconds,status,photos,filename,prior,action,album,title,comment,meta,customDate,canPlay:!unmatched&&['Público','Não listado'].includes(status),watch:unmatched?'':'https://youtube.com/watch?v='+id};
});
const locations=rows.filter(r=>r.meta.location).length;
$('gps').textContent=locations?(locations===1?'1 vídeo com local gravado.':locations+' vídeos com local gravado.'):'Nenhum dos '+rows.length+' arquivos tem localização identificada.';
for(const [value,label] of [['gps','Com local · '+locations],['manual','Datas editadas'],['nodate','Sem data definida'],['checkdate','Datas a conferir']]){
 const option=new Option(label,value);option.disabled=value==='gps'&&!locations;
 $('show').add(option,$('show').querySelector('option[value="Privado"]'));
}
const chosen=r=>r.action==='guardar'&&!!clean(r.album);
const done=r=>chosen(r)||r.action==='pular';
const changed=r=>r.title!==r.original;
const description=r=>[changed(r)?r.title:'',r.comment.trim()].filter(Boolean).join('\n');
function note(v){$('msg').textContent=v}
function keep(r){
 cache[r.n]=[r.action,r.album,r.title===r.original?'':r.title,r.comment,r.customDate];
 if(persistent)try{
  const next=JSON.parse(localStorage.getItem(key)||'{}')||{};
  next[r.n]=cache[r.n];localStorage.setItem(key,JSON.stringify(next));
  localStorage.setItem(namesKey,JSON.stringify([...names.values()]));
 }catch{persistent=false}
 note('');counts();
}
function counts(){
 const total=rows.filter(done).length, withAlbum=rows.filter(chosen);
 const waiting=rows.filter(r=>r.action==='guardar'&&!chosen(r)).length;
 const pending=rows.filter(r=>(changed(r)||r.customDate)&&!r.action);
 $('missing').hidden=!pending.length;
 $('missing').textContent=pending.length?'As edições dos vídeos '+pending.map(r=>pad(r.n)).join(', ')+' ficam no rascunho até você escolher Guardar.':'';
 $('stats').textContent=total+' de '+rows.length+' revisados · '+withAlbum.length+' a guardar'+(withAlbum.length?' · '+size(withAlbum.reduce((s,r)=>s+r.bytes,0)):'')+(waiting?' · '+waiting+' sem álbum':'');
 $('copy').disabled=$('save').disabled=!total||!!waiting;
 $('store').textContent=waiting?'Falta escolher o álbum.':persistent?'Rascunho salvo nesta tela.':'Copie as escolhas antes de sair.';
}
function filtered(){
 const term=norm($('q').value).split(/\s+/), filter=$('show').value;
 const result=rows.filter(r=>(!onlyPlayers||r.canPlay)&&(!filter||
  (filter==='pendente'&&!done(r))||(filter==='prev'&&r.photos)||(filter==='rest'&&!r.photos)||
  (filter==='gps'&&r.meta.location)||(filter==='manual'&&r.customDate)||(filter==='nodate'&&!day(r))||
  (filter==='checkdate'&&!r.customDate&&(r.meta.clockHint||r.meta.differentYear||r.meta.source==='Estimativa no Fotos'||(r.meta.photoDate&&day(r)&&r.meta.photoDate!==day(r))))||
  (filter==='rename'&&changed(r))||r.status===filter||r.action===filter)&&term.every(t=>/^#?\d+$/.test(t)?r.n===Number(t.replace('#','')):norm([r.n,pad(r.n),r.original,r.title,r.id,r.sent,pretty(r.sent),r.filename,r.status,r.album,...datesForSearch(r),placeName(r)].join(' ')).includes(t)));
 if($('sort').value==='taken')result.sort((a,b)=>(day(a)||'9999-12-31').localeCompare(day(b)||'9999-12-31'));
 if($('sort').value==='name')result.sort((a,b)=>a.title.localeCompare(b.title,'pt-BR',{numeric:true}));
 if($('sort').value==='date')result.sort((a,b)=>a.sent.localeCompare(b.sent));
 if($('sort').value==='size')result.sort((a,b)=>b.bytes-a.bytes);
 return result;
}
function draw(reset=false){
 if(playing)return;
 visible=filtered();
 const y=reset?0:$('list').scrollTop;
 $('list').replaceChildren(...visible.map(r=>card(r,false)));
 $('list').scrollTop=y;
 $('empty').hidden=!!visible.length;
 $('players').setAttribute('aria-pressed',String(onlyPlayers));
 $('players').textContent=(onlyPlayers?'✓ ':'▶ ')+'Com player · '+rows.filter(x=>x.canPlay).length;
 counts();
}
async function copyValue(value,ok){
 $('manual').hidden=true;
 try{
  if(bridge)bridge.postMessage({op:'copy',text:value});
  else await navigator.clipboard.writeText(value);
  note(ok);return true;
 }catch{
  const area=$('manual').querySelector('textarea');
  area.value=value;$('manual').hidden=false;area.focus();area.select();
  note('Texto selecionado. Use ⌘C para copiar.');return false;
 }
}
$('manual').querySelector('button').onclick=()=>{$('manual').hidden=true;note('')};
function link(url,label){
 const a=document.createElement('a');
 a.textContent=label;a.target='_blank';a.rel='noopener';a.href=url;
 if(bridge)a.onclick=e=>{e.preventDefault();bridge.postMessage({op:'open',text:url})};
 return a;
}
const calendar='<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4m8-4v4M3 10h18M8 15h3"/></svg>';
function addDates(box,r){
 const m=r.meta;
 box.innerHTML='<div class="spot" hidden><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1116 0Z"/><circle cx="12" cy="10" r="2.5"/></svg><span></span><span class="small"></span></div>'+
 '<div class="stamp"><button class="text when">'+calendar+'<span></span></button><span class="small source"></span><button class="text restoreDate" hidden>Restaurar data</button></div>'+
 '<div class="whenedit" hidden><input class="dateText" placeholder="dd/mm/aaaa" inputmode="numeric" maxlength="10" autocomplete="off">'+
 '<label class="picker" title="Escolher no calendário">'+calendar+'<input type="date" lang="pt-BR" class="calendar" aria-label="Escolher data no calendário"></label>'+
 '<button class="dateOK">OK</button><button class="dateCancel">Cancelar</button><div class="dateerror" role="alert" hidden>Digite uma data válida em dia/mês/ano.</div><div class="dateoptions"></div></div>'+
 '<div class="dateinfo small" hidden></div><div class="datewarn small" hidden></div>';
 const find=s=>box.querySelector(s);
 if(m.location){
  const place=m.location;
  find('.spot').hidden=false;
  find('.spot span').textContent=place.nome||(place.proximidade?'Perto de '+place.proximidade:'Localização GPS');
  find('.spot .small').textContent=place.gps?'GPS · '+place.gps.join(', '):'Local registrado no arquivo';
 }
 const edit=find('.whenedit'),stamp=find('.stamp'),text=find('.dateText'),picker=find('.calendar'),error=find('.dateerror');
 const when=find('.when'),undo=find('.restoreDate'),info=find('.dateinfo'),warn=find('.datewarn');
 text.setAttribute('aria-label','Data para o Google Fotos do vídeo '+r.n+' em dia, mês e ano');
 function refresh(){
  const current=day(r);
  find('.when span').textContent=current?pretty(current):'Definir data';
  when.title='Editar data para o Google Fotos';
  when.setAttribute('aria-label','Editar data do vídeo '+r.n+(current?', '+pretty(current):''));
  find('.source').textContent=[dateSource(r),m.time].filter(Boolean).join(' · ');
  undo.hidden=!r.customDate;
  const hints=[];
  if(r.customDate&&m.date&&m.date!==current)hints.push(m.source+' '+pretty(m.date));
  if(m.titleDate)hints.push('Título '+pretty(m.titleDate));
  if(m.titleYear&&!m.date)hints.push('Ano no título '+m.titleYear);
  if(m.fileDate&&m.fileDate!==current)hints.push('Criação do arquivo '+pretty(m.fileDate));
  if(m.photoDate&&m.photoDate!==current&&(m.photoDate!==r.sent||current))hints.push('No Fotos '+pretty(m.photoDate));
  info.textContent=hints.join(' · ');info.hidden=!hints.length;
  warn.textContent=m.clockHint?'Confira a data do relógio da câmera.':m.differentYear?'O ano no título e o do arquivo são diferentes.':'';
  warn.hidden=!!r.customDate||!warn.textContent;
 }
 function close(){edit.hidden=true;stamp.hidden=false;error.hidden=true;refresh()}
 function apply(value){
  r.customDate=value;
  keep(r);close();
  if(r.action==='pular')note('O vídeo está marcado para pular. A data fica só no rascunho.');
 }
 function confirm(){
  if(edit.hidden)return;
  const iso=parseDate(text.value);
  if(!iso){error.hidden=false;text.setAttribute('aria-invalid','true');text.focus();return}
  apply(iso);
 }
 when.onclick=()=>{
  text.value=day(r)?pretty(day(r)):'';
  text.removeAttribute('aria-invalid');
  picker.value=day(r)||m.fileDate||r.sent;
  stamp.hidden=true;edit.hidden=false;
  text.focus();text.select();
 };
 text.oninput=()=>{error.hidden=true;text.removeAttribute('aria-invalid');const v=parseDate(text.value);if(v)picker.value=v};
 edit.onkeydown=e=>{
  if(e.key==='Enter'&&e.target===text){e.preventDefault();confirm()}
  if(e.key==='Escape'){e.preventDefault();close();when.focus()}
 };
 picker.onchange=()=>{if(validDate(picker.value))apply(picker.value)};
 picker.onclick=()=>{try{picker.showPicker?.()}catch{}};
 find('.dateOK').onclick=confirm;
 find('.dateCancel').onclick=close;
 box.flushDate=()=>{
  if(!edit.hidden){
   const v=text.value.trim();
   if(!v||parseDate(v)===day(r))close();
   else confirm();
  }
  return edit.hidden;
 };
 undo.onclick=()=>apply('');
 const options=find('.dateoptions');
 const values=new Set();
 for(const [label,v] of [[m.source,m.date],['Título',m.titleDate],['Criação',m.fileDate],['Fotos',m.photoDate],['Envio',r.sent]]){
  if(!v||values.has(v))continue;
  values.add(v);
  const b=document.createElement('button');b.className='text dateOption';
  b.textContent=label+' · '+pretty(v);
  b.onclick=()=>apply(v);
  options.append(b);
 }
 edit.onfocusout=e=>{
  if(edit.hidden||edit.contains(e.relatedTarget)||!e.relatedTarget)return;
  const v=parseDate(text.value);
  if(v&&v!==day(r))apply(v);
  else if(!text.value||v)close();
  else error.hidden=false;
 };
 for(const btn of edit.querySelectorAll('button'))btn.onmousedown=e=>e.preventDefault();
 refresh();
}
function finishDates(){
 for(const edit of document.querySelectorAll('.whenedit:not([hidden])')){
  const box=edit.closest('.dates');
  if(!box.flushDate()){note('Confira a data antes de salvar.');return false}
 }
 return true;
}

function card(r,active){
 const el=document.createElement('article');el.dataset.n=r.n;
 el.innerHTML='<span class="index"></span><div class="info">'+
 '<button class="title" title="Renomear vídeo"><span></span><svg class="pen" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 5l5 5M4 15L16 3a2.8 2.8 0 014 4L8 19l-5 1z"/></svg></button>'+
 '<div class="edit" hidden><input class="rename" maxlength="180" aria-label="Novo título"><button class="confirm">OK</button><button class="cancel">Cancelar</button></div>'+
 '<div class="origin" hidden><span></span> · <button class="text undo">Restaurar</button></div>'+
 '<div class="meta"></div><div class="dates"></div><div class="watch"></div>'+
 '<details class="details"><summary>Nome no ZIP</summary><code></code></details></div>'+
 '<div class="choose"><select class="choice"><option value="">Pendente</option><option value="guardar">Guardar</option><option value="pular">Pular</option></select>'+
 '<div class="album" hidden><label>Álbum do Google Fotos</label><select class="pick" aria-label="Escolher álbum digitado"></select><input class="dest" placeholder="Nome do álbum" maxlength="300" aria-label="Novo nome de álbum" autocomplete="off"><div class="albumMsg"></div></div>'+
 '<div class="extra" hidden><details class="memo"><summary>Adicionar comentário</summary><textarea rows="2" class="comment" maxlength="700" aria-label="Comentário adicional" placeholder="Comentário opcional"></textarea></details>'+
 '<div class="preview" hidden><div class="small">Descrição no Google Fotos</div><div class="description"></div></div></div></div>';
 const find=s=>el.querySelector(s);
 find('.index').textContent=pad(r.n);
 find('code').textContent=r.filename;
 find('.meta').textContent=[r.status,r.sent?'Envio em '+pretty(r.sent):'',r.seconds?duration(r.seconds):'',r.bytes?size(r.bytes):''].filter(Boolean).join(' · ');
 addDates(find('.dates'),r);
 const watch=find('.watch');
 if(r.canPlay&&!active&&!localFile){
  const play=document.createElement('button');play.className='play';play.textContent='▶ Assistir';
  play.onclick=()=>{scroll=$('list').scrollTop;queue=visible.filter(v=>v.canPlay);showVideo(r)};
  watch.append(play);
 }
 if(r.watch){
 watch.append(link(r.watch,'YouTube ↗'));
 const copy=document.createElement('button');copy.className='text copylink';copy.textContent='Copiar link';
 copy.onclick=async()=>{if(!await copyValue(r.watch,'Link do vídeo '+pad(r.n)+' copiado.'))return;copy.textContent='Copiado';setTimeout(()=>copy.textContent='Copiar link',1800)};
 watch.append(copy);
 }
 if(r.photos)watch.append(link(r.photos,'Já no Fotos ↗'+(r.prior?' · '+size(r.prior):'')));
 const edit=find('.edit'),title=find('.title'),input=find('.rename'),memo=find('.comment');
 const choice=find('.choice'),pick=find('.pick'),dest=find('.dest'),hint=find('.albumMsg');
 choice.setAttribute('aria-label','Decisão para o vídeo '+r.n);
 choice.value=r.action;dest.value=r.album;memo.value=r.comment;
 function details(){
  el.dataset.choice=r.action;
  find('.title span').textContent=r.title;
  title.setAttribute('aria-label','Renomear '+r.title);
  find('.origin').hidden=!changed(r);
  find('.origin span').textContent='Original · '+r.original;
  find('.preview').hidden=!description(r);
  find('.description').textContent=description(r);
  find('.memo summary').textContent=r.comment.trim()?'Editar comentário':'Adicionar comentário';
  find('.album').hidden=find('.extra').hidden=r.action!=='guardar';
 }
 function finish(ok){
  if(edit.hidden)return;
  const v=input.value.trim();
  edit.hidden=true;title.hidden=false;
  if(ok&&v&&v!==r.title){
   r.title=v;details();keep(r);
   if(r.action==='pular')note('O vídeo está marcado para pular. Para usar o novo nome, escolha Guardar.');
  }
 }
 title.onclick=()=>{input.value=r.title;title.hidden=true;edit.hidden=false;input.focus();input.select()};
 input.onkeydown=e=>{if(!e.isComposing&&['Enter','Escape'].includes(e.key)){e.preventDefault();finish(e.key==='Enter');title.focus()}};
 edit.onfocusout=e=>{if(!edit.contains(e.relatedTarget))finish(true)};
 for(const b of edit.querySelectorAll('button'))b.onmousedown=e=>e.preventDefault();
 find('.confirm').onclick=()=>finish(true);find('.cancel').onclick=()=>finish(false);
 find('.undo').onclick=()=>{r.title=r.original;details();keep(r)};
 memo.oninput=()=>{r.comment=memo.value;details();keep(r)};
 function updateOptions(){
  const persist=(!dest.hidden&&clean(dest.value))||r.album;
  const existing=names.get(fold(persist));
  pick.replaceChildren(new Option('＋ Novo nome…',''),...[...names.values()].sort((a,b)=>a.localeCompare(b,'pt-BR')).map(v=>new Option(v,v)));
  pick.value=existing||'';pick.hidden=!names.size;
  dest.hidden=!!existing;
  if(existing)dest.value=existing;
  message();
 }
 function message(){
  const text=clean(dest.value),match=names.get(fold(text));
  hint.textContent=match?'Nome já digitado':text?'Novo na lista':'Digite um novo nome';
  hint.classList.toggle('fresh',!match);
 }
 function commit(){
  if(dest.hidden||r.action!=='guardar')return;
  const v=clean(dest.value), match=names.get(fold(v));
  r.album=match||v;dest.value=r.album;
  remember(r.album);keep(r);
  updateOptions();
  if(v&&!match){hint.textContent='Novo na lista';hint.classList.add('fresh')}
  for(const other of document.querySelectorAll('article'))if(other!==el&&other.refreshNames)other.refreshNames();
 }
 el.refreshNames=()=>{if(r.action==='guardar'&&document.activeElement!==dest)updateOptions()};
 dest.oninput=()=>{r.album=dest.value;message();keep(r)};
 dest.onblur=commit;
 dest.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();dest.blur()}};
 pick.onchange=()=>{
  r.album=pick.value;dest.value=r.album;dest.hidden=!!r.album;message();keep(r);if(!r.album)dest.focus();
 };
 choice.onchange=()=>{
  r.action=choice.value;details();keep(r);
  if(r.action==='guardar'){
   updateOptions();
   if(!dest.hidden)dest.focus();else pick.focus();
  }else if(!playing&&['pendente','guardar','pular'].includes($('show').value))draw();
 };
 if(r.action==='guardar')updateOptions();
 details();
 return el;
}
function showVideo(r){
 playing=r;
 $('browse').hidden=true;$('screen').hidden=false;
 const k=queue.indexOf(r);
 $('prev').disabled=k<1;$('next').disabled=k>=queue.length-1;
 $('position').textContent=(k+1)+' de '+queue.length;
 const f=document.createElement('iframe');f.title=r.original;
 f.referrerPolicy='strict-origin-when-cross-origin';f.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';
 f.src='https://www.youtube-nocookie.com/embed/'+r.id+'?autoplay=1&playsinline=1&rel=0';
 $('stage').replaceChildren(f);$('current').replaceChildren(card(r,true));note('');
}
function closeVideo(){
 if(!playing)return;
 const last=playing.n;
 $('stage').replaceChildren();$('current').replaceChildren();$('screen').hidden=true;
 playing=null;$('browse').hidden=false;draw();
 $('list').scrollTop=scroll;
 const item=$('list').querySelector('[data-n="'+last+'"]');
 if(item){
  const box=item.getBoundingClientRect(),list=$('list').getBoundingClientRect();
  if(box.top<list.top||box.bottom>list.bottom)$('list').scrollTop+=box.top-list.top;
 }
}
$('prev').onclick=()=>showVideo(queue[queue.indexOf(playing)-1]);
$('next').onclick=()=>showVideo(queue[queue.indexOf(playing)+1]);
$('back').onclick=closeVideo;
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!e.defaultPrevented&&!e.target.matches('textarea,input,select'))closeVideo()});
$('players').onclick=()=>{onlyPlayers=!onlyPlayers;if(onlyPlayers&&$('show').value==='Privado')$('show').value='';draw(true)};
$('clear').onclick=()=>{onlyPlayers=false;$('q').value=$('show').value='';draw(true)};
$('show').onchange=()=>{if($('show').value==='Privado')onlyPlayers=false;draw(true)};
$('q').oninput=$('sort').onchange=()=>draw(true);
function decisions(){
 return rows.filter(done).map(r=>{
  const d={numero:r.n,id:r.id,titulo:r.original,decisao:r.action,destino:chosen(r)?r.album.trim():''};
  if(chosen(r)){
   d.album=d.destino;d.renomear=changed(r);
   if(day(r)){
    d.dataGoogleFotos=day(r);d.dataEditada=!!r.customDate;
    d.origemData=dateSource(r);
    if(r.meta.time)d.horaOriginal=r.meta.time;
    if(!r.customDate&&r.meta.source==='Estimativa no Fotos')d.dataAproximada=true;
    if(!r.customDate&&(r.meta.clockHint||r.meta.differentYear))d.conferirData=true;
   }
   if(d.renomear){
    d.novoTitulo=r.title;
    const ext=r.filename.match(/\.[a-z0-9]{1,10}$/i)?.[0]||'';
    let base=r.title.replace(/[\x00-\x1F/\\:*?"<>|]/g,'_').replace(/[. ]+$/,'');
    if(ext&&base.toLowerCase().endsWith(ext.toLowerCase()))base=base.slice(0,-ext.length);
    while(new TextEncoder().encode(base+ext).length>245)base=Array.from(base).slice(0,-1).join('');
    d.novoArquivo=(base||'video-'+r.n)+ext;
   }
   if(r.comment.trim())d.comentario=r.comment.trim();
   if(description(r))d.descricaoGoogleFotos=description(r);
  }
  return d;
 });
}
$('copy').onclick=()=>{
 if(!finishDates())return;
 const text='YouTube · Parte '+part+'\n'+decisions().map(d=>d.numero+' · '+(d.decisao==='pular'?'Pular':'Guardar no álbum '+JSON.stringify(d.album)+(d.dataGoogleFotos?' · Data no Fotos '+pretty(d.dataGoogleFotos)+' ('+d.origemData+(d.conferirData?', conferir':'')+')':'')+(d.renomear?' · Renomear para '+JSON.stringify(d.novoTitulo):'')+(d.descricaoGoogleFotos?' · Descrição no Google Fotos '+JSON.stringify(d.descricaoGoogleFotos):''))).join('\n');
 copyValue(text,'Escolhas copiadas.');
};
$('save').onclick=()=>{
 if(!finishDates())return;
 const text=JSON.stringify({parte:part,referencia:ref,decisoes:decisions()},null,2);
 if(bridge){bridge.postMessage({op:'save',text});return}
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'application/json'}));a.download='decisoes-youtube-'+pad(part)+'.json';document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(a.href),60000);note('Se o arquivo não aparecer em Downloads, use Copiar escolhas.');
};
$('fileTip').hidden=!localFile;
if(localFile)$('players').hidden=true;
draw();

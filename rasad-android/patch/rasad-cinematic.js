
(function(){
 'use strict';
 if(window.__rasadCinematicInstalled) return;
 window.__rasadCinematicInstalled=true;
 const $=id=>document.getElementById(id);
 const make=(tag,cls,txt)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=txt;return n;};
 const reduced=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
 const palette=['#34ded1','#438dff','#9b83ff','#ffad62','#55c7e9','#d18bff','#7bd6a7'];
 let heroItems=[],heroIndex=0,heroTimer=null,heroBusy=false,heroNode=null;
 let shelfDrag=null,suppressShelfClick=false;
 let storyModal=null;
 
 function initLayout(){
  const shell=document.querySelector('.shell');
  const top=document.querySelector('.top');
  if(!shell||!top)return;
  const hero=make('section','',);
  hero.id='rasadHero';
  hero.setAttribute('aria-label','آخرین تحولات رسانه‌ای');
  const ring=make('div','rasad-rail-ring');ring.setAttribute('aria-hidden','true');
  const rail=make('nav','rasad-rail');rail.setAttribute('aria-label','خبرهای شاخص');
  const cloud=make('div','rasad-hero-cloud');cloud.setAttribute('aria-hidden','true');
  const mist=make('div','rasad-mist');mist.setAttribute('aria-hidden','true');
  const count=make('div','rasad-hero-count');count.innerHTML='<strong>01</strong> / 03';count.setAttribute('aria-hidden','true');
  hero.append(ring,rail,cloud,mist,count);
  top.insertAdjacentElement('afterend',hero);
  const layout=document.querySelector('.layout');
  const side=document.querySelector('.side');
  const status=document.querySelector('.statusbar');
  if(layout&&side&&status){side.classList.add('category-shelf-panel');shell.insertBefore(side,status);}
  if(side){
   const heading=side.querySelector('.paneltitle');
   if(heading&&!$('allMediaFilter'))heading.appendChild(make('div','',)).id='allMediaFilter';
  }
  const cursor=make('div','rasad-cursor');cursor.setAttribute('aria-hidden','true');document.body.appendChild(cursor);
  createStoryModal();
  window.addEventListener('scroll',()=>{
   top.classList.toggle('is-scrolled',window.scrollY>window.innerHeight*.28);
   requestParallax();
  },{passive:true});
  window.addEventListener('resize',()=>{updateShelfOpen();});
  initShelfGestures();
  initCursor(cursor);
 }
 
 function initCursor(cursor){
  let x=-100,y=-100,down=false,raf=0;
  document.addEventListener('pointermove',e=>{
   x=e.clientX;y=e.clientY;
   if(!raf)raf=requestAnimationFrame(()=>{
    cursor.style.transform='translate3d('+x+'px,'+y+'px,0)';
    raf=0;
   });
   const hot=e.target.closest('button,a,.article,.rasad-rail-btn,.cat.vhs-cat');
   cursor.classList.toggle('is-hover',!!hot);
  },{passive:true});
  document.addEventListener('pointerdown',()=>{down=true;cursor.classList.add('is-down');});
  document.addEventListener('pointerup',()=>{down=false;cursor.classList.remove('is-down');});
  document.addEventListener('pointerleave',()=>{cursor.style.transform='translate3d(-100px,-100px,0)';});
 }
 
 function initShelfGestures(){
  const shelf=$('categories');if(!shelf)return;
  shelf.addEventListener('pointerdown',e=>{
   if(e.pointerType==='touch'||e.button===0){
    shelfDrag={x:e.clientX,left:shelf.scrollLeft,moved:false,pointer:e.pointerId};
   }
  });
  shelf.addEventListener('pointermove',e=>{
   if(!shelfDrag||shelfDrag.pointer!==e.pointerId)return;
   const dx=e.clientX-shelfDrag.x;
   if(Math.abs(dx)>5)shelfDrag.moved=true;
   if(shelfDrag.moved){shelf.scrollLeft=shelfDrag.left-dx;suppressShelfClick=true;}
  });
  const end=()=>{
   if(shelfDrag&&shelfDrag.moved){setTimeout(()=>{suppressShelfClick=false;},240);}
   shelfDrag=null;
  };
  shelf.addEventListener('pointerup',end);shelf.addEventListener('pointercancel',end);
  shelf.addEventListener('click',e=>{if(suppressShelfClick){e.preventDefault();e.stopPropagation();suppressShelfClick=false;}},true);
  shelf.addEventListener('wheel',e=>{
   if(Math.abs(e.deltaY)>Math.abs(e.deltaX)){shelf.scrollLeft+=e.deltaY;e.preventDefault();}
  },{passive:false});
 }
 
 function decorateShelf(){
  const shelf=$('categories');if(!shelf)return;
  const all=shelf.querySelector('[data-cat=""]');
  const allHolder=$('allMediaFilter');
  if(all&&allHolder){all.classList.remove('vhs-cat','is-open');allHolder.appendChild(all);}
  const buttons=Array.from(shelf.querySelectorAll('[data-cat]'));
  buttons.forEach((b,i)=>{
   const title=(b.querySelector('.cname')?.textContent||b.textContent||'گروه رسانه‌ای').trim();
   const count=(b.querySelector('.count')?.textContent||'۰').trim();
   b.classList.add('vhs-cat');
   b.style.setProperty('--tone',palette[i%palette.length]);
   b.setAttribute('aria-label',title+'؛ '+count+' خبر');
   if(!b.dataset.vhsReady){
    const box=make('span','media-box');
    const spine=make('span','media-spine-face');
    spine.append(make('span','spine-symbol',['◈','◉','◎','◌','⌁','✦','◍'][i%7]));
    spine.append(make('span','spine-title',title));
    spine.append(make('span','spine-no','RASAD / '+String(i+1).padStart(2,'0')));
    const cover=make('span','media-cover-face');
    cover.append(make('span','cover-orbit'));
    cover.append(make('span','cover-kicker','RASAD MEDIA INTELLIGENCE'));
    cover.append(make('strong','cover-title',title));
    const bottom=make('span','cover-bottom');
    bottom.append(make('span','', 'MEDIA DIVISION'));
    bottom.append(make('span','', count+' خبر'));
    cover.append(bottom);
    box.append(spine,cover);
    b.replaceChildren(box);
    b.dataset.vhsReady='1';
   }else{
    const c=b.querySelector('.cover-bottom span:last-child');if(c)c.textContent=count+' خبر';
   }
  });
  const chosen=buttons.find(b=>b.dataset.cat===String((typeof state!=='undefined'&&state.category)||''))||buttons[0];
  buttons.forEach(b=>b.classList.toggle('is-open',b===chosen));
  if(all)all.classList.toggle('active',!state.category);
  if(allHolder)allHolder.classList.toggle('is-all-active',!state.category);
 }
 
 function wrapRenderers(){
  if(typeof renderCats==='function'&&!renderCats.__rasadWrapped){
   const base=renderCats;
   const wrapped=function(){base.apply(this,arguments);requestAnimationFrame(decorateShelf);};
   wrapped.__rasadWrapped=true;renderCats=wrapped;
  }
  if(typeof renderArticles==='function'&&!renderArticles.__rasadWrapped){
   const base=renderArticles;
   const wrapped=function(){base.apply(this,arguments);updateHeroFromArticles();decorateBookmarks();};
   wrapped.__rasadWrapped=true;renderArticles=wrapped;
  }
 }
 
 const fallback=[
  {title:'هفت گروه رسانه‌ای، یک مرکز رصد',summary:'تصویر یکپارچه‌ای از روایت‌های رسانه‌ای ایران و جهان؛ از خبرهای فوری تا روندهای اثرگذار.',source_names:'سامانه رصد رسانه‌ها',region:'global',published_at:'',image_url:'',link:''},
  {title:'تحولات منطقه‌ای زیر ذره‌بین',summary:'پایش رسانه‌های فارسی، عربی، عبری و بین‌المللی برای شناسایی روایت‌ها و تغییر دستورکار خبری.',source_names:'رصد تحولات منطقه',region:'arab',published_at:'',image_url:'',link:''},
  {title:'از خبر تا رصدنامه',summary:'خبرهای مهم را پیدا کنید، ترجمه فارسی بگیرید و خروجی تحلیلی و قابل انتشار تهیه کنید.',source_names:'اتاق رصد و تبیین',region:'iran',published_at:'',image_url:'',link:''}
 ];
 function makeHeroItem(a,i){
  return {a:a,index:i,title:a.title||'خبر منتخب',summary:a.summary||'برای مشاهده جزئیات این خبر، وارد صفحه خبر شوید.',image:a.image_url||'',source:a.source_names||'',date:a.published_at||a.first_seen||'',region:a.region||'global',link:a.link||''};
 }
 function updateHeroFromArticles(){
  if(!$('rasadHero'))return;
  const list=(typeof articles!=='undefined'&&Array.isArray(articles))?articles:[];
  let picks=list.slice(0,3).map((a,i)=>makeHeroItem(a,i));
  if(!picks.length)picks=fallback.map((a,i)=>makeHeroItem(a,i));
  while(picks.length<3)picks.push(makeHeroItem(fallback[picks.length],picks.length));
  const signature=picks.map(x=>(x.link||x.title)+'|'+x.image).join('~');
  if(heroNode&&heroNode.dataset.signature===signature){return;}
  heroItems=picks;heroIndex=Math.min(heroIndex,heroItems.length-1);
  renderHero(true);
 }
 function createHeroSlide(item,index){
  const slide=make('div','rasad-slide');
  if(!item.image)slide.classList.add('no-photo');
  if(item.image){
   const img=make('img');img.src=item.image;img.alt=item.title;img.loading='eager';img.referrerPolicy='no-referrer';slide.appendChild(img);
  }
  const inner=make('div','rasad-hero-inner');
  const kicker=make('div','rasad-hero-kicker','MEDIA MONITORING / '+(index+1).toString().padStart(2,'0'));
  const title=make('h2','rasad-hero-title',item.title);
  const summary=make('p','rasad-hero-summary',item.summary);
  const meta=make('div','rasad-hero-meta');
  const source=make('b','',item.source||'RASAD MEDIA');
  const date=make('span','',item.date?new Date(item.date).toLocaleString('fa-IR',{dateStyle:'short',timeStyle:'short'}):'پایش رسانه‌ای ایران و جهان');
  const dot=make('span','','•');
  meta.append(source,dot,date);
  inner.append(kicker,title,summary,meta);
  const cta=make('button','rasad-hero-cta','مشاهده جزئیات خبر');
  cta.type='button';
  cta.addEventListener('click',()=>{if(item.a&&item.link)openStoryDetail(item.a,item.index,null);else document.querySelector('.layout')?.scrollIntoView({behavior:reduced?'auto':'smooth'});});
  inner.appendChild(cta);
  slide.appendChild(inner);
  return slide;
 }
 function renderHero(first){
  const hero=$('rasadHero');if(!hero)return;
  const rail=hero.querySelector('.rasad-rail');
  if(!rail)return;
  if(heroTimer){clearInterval(heroTimer);heroTimer=null;}
  const old=hero.querySelector('.rasad-slide');
  const next=createHeroSlide(heroItems[heroIndex]||makeHeroItem(fallback[0],0),heroIndex);
  next.style.zIndex='1';
  if(old){
   old.style.zIndex='0';
   hero.insertBefore(next,hero.querySelector('.rasad-hero-cloud'));
   if(!reduced){
    next.style.clipPath='inset(0 0 0 100%)';
    const anim=next.animate([{clipPath:'inset(0 0 0 100%)'},{clipPath:'inset(0 0 0 0)'}],{duration:1080,easing:'cubic-bezier(.65,0,.35,1)',fill:'forwards'});
    const mist=hero.querySelector('.rasad-mist');
    if(mist){mist.animate([{left:'100%',opacity:0},{left:'38%',opacity:.92,offset:.48},{left:'-34%',opacity:0}],{duration:1080,easing:'ease-in-out'});}
    old.animate([{transform:'scale(1)'},{transform:'scale(1.055)'}],{duration:1080,easing:'ease-in-out'}).onfinish=()=>old.remove();
    anim.onfinish=()=>{next.style.clipPath='inset(0)';};
   }else old.remove();
  }else hero.insertBefore(next,hero.querySelector('.rasad-hero-cloud'));
  heroNode=next;next.dataset.signature=heroItems.map(x=>(x.link||x.title)+'|'+x.image).join('~');
  rail.replaceChildren();
  heroItems.forEach((item,i)=>{
   const b=make('button','rasad-rail-btn'+(i===heroIndex?' is-active':''));b.type='button';b.setAttribute('aria-label','نمایش خبر '+(i+1));
   const img=make('img');img.alt='';img.loading='lazy';img.referrerPolicy='no-referrer';
   if(item.image)img.src=item.image;else {img.style.background='linear-gradient(135deg,'+palette[i]+',#102b4b)';}
   b.appendChild(img);b.addEventListener('click',()=>switchHero(i));rail.appendChild(b);
  });
  const count=hero.querySelector('.rasad-hero-count');
  if(count)count.innerHTML='<strong>'+String(heroIndex+1).padStart(2,'0')+'</strong> / '+String(heroItems.length).padStart(2,'0');
  if(!reduced&&heroItems.length>1)heroTimer=setInterval(()=>switchHero((heroIndex+1)%heroItems.length),6800);
 }
 function switchHero(index){
  if(heroBusy||index===heroIndex||!heroItems.length)return;
  heroBusy=true;heroIndex=(index+heroItems.length)%heroItems.length;
  renderHero(false);
  setTimeout(()=>{heroBusy=false;},1120);
 }
 
 let parallaxFrame=0;
 function requestParallax(){
  if(parallaxFrame)return;
  parallaxFrame=requestAnimationFrame(()=>{
   const y=window.scrollY||0;
   const hero=$('rasadHero');
   if(hero){
    const cloud=hero.querySelector('.rasad-hero-cloud');
    if(cloud)cloud.style.transform='translate3d(0,'+(-y*.17)+'px,0) scale('+(1+Math.min(.24,y/Math.max(1,window.innerHeight)*.22))+')';
    const rail=hero.querySelector('.rasad-rail');
    if(rail){rail.style.transform='translate3d(0,'+(y*.12)+'px,0)';rail.style.opacity=String(Math.max(.12,1-y/(window.innerHeight*1.25)));}
   }
   parallaxFrame=0;
  });
 }
 
 function updateShelfOpen(){
  const shelf=$('categories');if(!shelf)return;
  const active=shelf.querySelector('.vhs-cat.is-open');
  if(active&&window.innerWidth<720){const left=active.offsetLeft-(shelf.clientWidth-active.offsetWidth)/2;shelf.scrollTo({left:Math.max(0,left),behavior:reduced?'auto':'smooth'});}
 }
 
 function createStoryModal(){
  if(storyModal)return;
  storyModal=make('div','rasad-story-modal');storyModal.id='rasadStoryModal';storyModal.setAttribute('aria-hidden','true');
  const panel=make('section','rasad-story-panel');panel.setAttribute('role','dialog');panel.setAttribute('aria-modal','true');panel.setAttribute('aria-labelledby','rasadStoryTitle');
  const close=make('button','rasad-story-close','×');close.type='button';close.setAttribute('aria-label','بستن');close.addEventListener('click',closeStoryDetail);
  const image=make('img','rasad-story-image');image.alt='تصویر خبر';
  const title=make('h2','rasad-story-title');title.id='rasadStoryTitle';
  const meta=make('div','rasad-story-meta');
  const summary=make('p','rasad-story-summary');
  const actions=make('div','rasad-story-actions');
  const original=make('a','primary','مشاهده خبر اصلی');original.target='_blank';original.rel='noopener noreferrer';
  const digest=make('button','','کپی متن کوتاه خبر');digest.type='button';
  digest.addEventListener('click',async()=>{const text=title.textContent+'\n\n'+summary.textContent+'\n\n#اتاق_رصد_تبیین';try{await navigator.clipboard.writeText(text);}catch(e){const t=document.createElement('textarea');t.value=text;document.body.appendChild(t);t.select();document.execCommand('copy');t.remove();}});
  actions.append(original,digest);
  panel.append(close,image,title,meta,summary,actions);storyModal.appendChild(panel);document.body.appendChild(storyModal);
  storyModal.addEventListener('click',e=>{if(e.target===storyModal)closeStoryDetail();});
  document.addEventListener('keydown',e=>{if(e.key==='Escape')closeStoryDetail();});
 }
 function openStoryDetail(a,index,sourceImg){
  if(!storyModal)createStoryModal();
  const panel=storyModal.querySelector('.rasad-story-panel');
  const image=storyModal.querySelector('.rasad-story-image');
  const title=storyModal.querySelector('.rasad-story-title');
  const meta=storyModal.querySelector('.rasad-story-meta');
  const summary=storyModal.querySelector('.rasad-story-summary');
  const original=storyModal.querySelector('.rasad-story-actions a');
  title.textContent=a.title||'خبر رسانه‌ای';
  summary.textContent=a.summary||'خلاصه‌ای برای این خبر در منبع ثبت نشده است.';
  meta.textContent=(a.source_names||'')+' · '+((a.published_at||a.first_seen)?new Date(a.published_at||a.first_seen).toLocaleString('fa-IR',{dateStyle:'full',timeStyle:'short'}):'زمان انتشار نامشخص')+' · اهمیت تخمینی '+(a.importance??'—')+'/۱۰';
  original.href=a.link||'#';
  if(a.image_url){image.src=a.image_url;image.style.display='block';}else{image.removeAttribute('src');image.style.display='none';}
  storyModal.classList.add('is-visible');storyModal.setAttribute('aria-hidden','false');document.body.classList.add('modal-open');
  const target=image.getBoundingClientRect();
  if(sourceImg&&a.image_url){
   const start=sourceImg.getBoundingClientRect();
   const ghost=make('img','rasad-flight');ghost.src=a.image_url;ghost.style.top=start.top+'px';ghost.style.left=start.left+'px';ghost.style.width=start.width+'px';ghost.style.height=start.height+'px';ghost.style.borderRadius='14px';document.body.appendChild(ghost);
   image.style.visibility='hidden';
   const flight=ghost.animate([{top:start.top+'px',left:start.left+'px',width:start.width+'px',height:start.height+'px',borderRadius:'14px'},{top:target.top+'px',left:target.left+'px',width:target.width+'px',height:target.height+'px',borderRadius:'17px'}],{duration:900,easing:'cubic-bezier(.65,0,.35,1)',fill:'forwards'});
   flight.onfinish=()=>{ghost.remove();image.style.visibility='visible';};
  }else image.style.visibility='visible';
  [image,title,meta,summary,storyModal.querySelector('.rasad-story-actions')].forEach((el,i)=>{
   if(!el)return;
   if(reduced){el.style.transform='none';return;}
   el.animate([{transform:'translateY(25px)',opacity:0},{transform:'translateY(0)',opacity:1}],{duration:560,delay:220+i*70,easing:'cubic-bezier(.16,1,.3,1)',fill:'both'});
  });
  setTimeout(()=>storyModal.querySelector('.rasad-story-close')?.focus(),50);
 }
 function closeStoryDetail(){
  if(!storyModal||!storyModal.classList.contains('is-visible'))return;
  storyModal.classList.remove('is-visible');storyModal.setAttribute('aria-hidden','true');document.body.classList.remove('modal-open');
  const img=storyModal.querySelector('.rasad-story-image');if(img)img.style.visibility='visible';
 }
 
 function decorateBookmarks(){
  const host=$('articles');if(!host)return;
  const saved=(()=>{try{return new Set(JSON.parse(localStorage.getItem('rasadBookmarks')||'[]'));}catch(e){return new Set();}})();
  host.querySelectorAll('.article').forEach(card=>{
   if(card.querySelector('.rasad-bookmark'))return;
   const idx=Number(card.dataset.articleIndex);const a=(typeof articles!=='undefined'&&Array.isArray(articles))?articles[idx]:null;
   const anchor=card.querySelector('.thumb')||card.querySelector('.articlebody');if(!anchor)return;
   const b=make('button','rasad-bookmark',saved.has(a?.link)?'♥':'♡');b.type='button';b.setAttribute('aria-label','ذخیره خبر');b.classList.toggle('is-saved',saved.has(a?.link));
   b.addEventListener('click',e=>{
    e.preventDefault();e.stopPropagation();const key=a?.link||a?.title;if(!key)return;
    const set=(()=>{try{return new Set(JSON.parse(localStorage.getItem('rasadBookmarks')||'[]'));}catch(err){return new Set();}})();
    if(set.has(key)){set.delete(key);b.textContent='♡';b.classList.remove('is-saved');}else{set.add(key);b.textContent='♥';b.classList.add('is-saved');}
    localStorage.setItem('rasadBookmarks',JSON.stringify([...set]));
   });
   anchor.appendChild(b);
  });
 }
 
 function bindArticleDetails(){
  const host=$('articles');if(!host||host.dataset.rasadDetailBound)return;host.dataset.rasadDetailBound='1';
  host.addEventListener('click',e=>{
   const card=e.target.closest('.article');if(!card||e.target.closest('a,button,input,select,textarea'))return;
   const index=Number(card.dataset.articleIndex);const a=(typeof articles!=='undefined'&&Array.isArray(articles))?articles[index]:null;if(!a)return;
   openStoryDetail(a,index,card.querySelector('.thumb img'));
  });
 }
 
 function bindShelfKeyboard(){
  document.addEventListener('keydown',e=>{
   if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
   if(e.target.closest('input,textarea,select,button,a,[contenteditable="true"]'))return;
   const buttons=Array.from(document.querySelectorAll('#categories .vhs-cat'));if(!buttons.length)return;
   e.preventDefault();let i=buttons.findIndex(b=>b.classList.contains('is-open'));
   if(i<0)i=0;i=(i+(e.key==='ArrowRight'?1:-1)+buttons.length)%buttons.length;buttons[i].click();
  });
 }
 
 initLayout();
 wrapRenderers();
 bindArticleDetails();
 bindShelfKeyboard();
 if(typeof state!=='undefined'&&state.categories&&state.categories.length)decorateShelf();
 if(typeof articles!=='undefined'&&articles.length){updateHeroFromArticles();decorateBookmarks();}
})();

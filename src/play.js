// Plays a game on the site: the eye opens as far as the game has loaded, then the game fills the screen.
{
const $=(s,r=document)=>r.querySelector(s), stage=$('#stage'), games=JSON.parse($('#data').textContent), up=document.body.dataset.up;
const calm=matchMedia('(prefers-reduced-motion: reduce)').matches;
let frame,timer,back,wait,now;
const STUCK=30000, SLOW_START=120000; // ms without progress before we say so: while downloading, and while the game unpacks itself
const buttons=on=>{$('[data-exit]').hidden=on;for(const s of['.bar p','[data-stay]','[data-leave]'])$(s,stage).hidden=!on};
function open(id,from,again){
  if(frame)return;const g=games[id];back=from;
  $('.load h2').textContent=g.name;$('.pc').textContent='Loading';$('.turn').hidden=!g.side;
  $('.load .seen').setAttribute('href',`${up}img/${id}_eye.webp`);$('.load .ring').setAttribute('r',0);$('.load').hidden=false;buttons(false);
  stage.hidden=false;stage.className='';document.documentElement.classList.add('lock');$('[data-exit]').focus();
  if(!again)history.pushState({play:id},'');
  const fs=stage.requestFullscreen||stage.webkitRequestFullscreen;
  try{const p=fs&&fs.call(stage,{navigationUI:'hide'});p&&p.then(()=>screen.orientation&&screen.orientation.lock&&screen.orientation.lock(g.side?'landscape':'portrait')).catch(()=>{})}catch{}
  load(id);
}
function load(id){
  now=id;clearInterval(timer);clearTimeout(wait);frame&&frame.remove();trouble(false);
  $('.pc').textContent='Loading';$('.load .ring').setAttribute('r',0);
  frame=document.createElement('iframe');frame.title=games[id].name;frame.allow='autoplay; fullscreen; gamepad';frame.src=`${up}play/${id}/index.html`;
  stage.prepend(frame);
  let seen=0,moved=Date.now();
  timer=setInterval(()=>{ // same site, so the game's own progress bar can be read
    let d;try{d=frame.contentDocument}catch{return ready()}
    const bar=d&&d.getElementById('status-progress'),notice=d&&d.getElementById('status-notice');
    if(notice&&notice.style.display==='block'){clearInterval(timer);return trouble(true)}
    if(d&&d.readyState==='complete'&&d.getElementById('canvas')&&!d.getElementById('status'))return ready();
    const p=bar&&bar.max>1?bar.value/bar.max:0;
    if(p>seen){seen=p;moved=Date.now();trouble(false);$('.load .ring').setAttribute('r',64*seen);$('.pc').textContent=seen<1?`${Math.floor(seen*100)}% loaded`:'Starting'}
    else if(Date.now()-moved>(seen<1?STUCK:SLOW_START))trouble(true); // keeps watching, so a slow line can still recover
  },calm?300:100);
}
function ready(){clearInterval(timer);trouble(false);$('.load .ring').setAttribute('r',64);wait=setTimeout(()=>{$('.load').hidden=true;stage.className='on';frame&&frame.focus()},calm?0:250)}
function trouble(on){const t=$('.help',stage);if(t.hidden!==on)return;t.hidden=!on;if(on){$('.pc').textContent='The game hasn’t loaded.';$('.help a').href=games[now].itch}}
// Exit takes two taps, so a stray thumb can't end a run. Games save at their own checkpoints.
function ask(){if(stage.className!=='on')return leave();buttons(true);$('[data-stay]').focus()}
function stay(){buttons(false);frame&&frame.focus()}
function leave(){if(history.state&&history.state.play)history.back();else close()}
function close(){
  clearInterval(timer);clearTimeout(wait);if(!frame)return;
  frame.remove();frame=null;stage.hidden=true;document.documentElement.classList.remove('lock');
  try{screen.orientation&&screen.orientation.unlock&&screen.orientation.unlock()}catch{}
  try{const out=document.fullscreenElement?document.exitFullscreen():document.webkitFullscreenElement?document.webkitExitFullscreen():0;out&&out.catch&&out.catch(()=>{})}catch{}
  back&&back.focus();
}
document.addEventListener('click',e=>{
  const p=e.target.closest('[data-play]');
  if(p){if(e.metaKey||e.ctrlKey||e.shiftKey)return;e.preventDefault();open(p.dataset.play,p)}
  if(e.target.closest('[data-exit]'))ask();if(e.target.closest('[data-stay]'))stay();if(e.target.closest('[data-leave]'))leave();if(e.target.closest('[data-retry]'))load(now);
  const k=e.target.closest('[data-peek]');
  if(k){const on=k.getAttribute('aria-pressed')!=='true',l=k.previousElementSibling;k.setAttribute('aria-pressed',on);$('.t',l).hidden=!on;$('.n',l).hidden=on;k.textContent=on?`Back to ${k.dataset.now}`:`See it on ${k.dataset.then}`}
});
// Back closes the game. Forward opens it again, instead of landing on an empty page.
addEventListener('popstate',e=>{const id=e.state&&e.state.play;if(id&&games[id])open(id,back,true);else close()});
if(history.state&&history.state.play)history.replaceState(null,'');
}

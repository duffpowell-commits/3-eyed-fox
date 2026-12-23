// The third eye: opens on the first game, then on whichever game you tap.
{
const $=(s,r=document)=>r.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const calm=matchMedia('(prefers-reduced-motion: reduce)').matches, hero=$('.hero'), ring=$('.ring',hero), seen=$('.seen',hero), R=64;
let raf,busy;
const r=v=>ring.setAttribute('r',v);
const run=(ms,step,done)=>{cancelAnimationFrame(raf);if(calm){step(1);done&&done();return}const t0=performance.now();const f=t=>{const p=Math.max(0,Math.min(1,(t-t0)/ms));step(p);if(p<1)raf=requestAnimationFrame(f);else done&&done()};raf=requestAnimationFrame(f)};
const open=(ms,done)=>run(ms,p=>r(R*(1-(1-p)**3)),done);
let first=true;try{first=!sessionStorage.eye;sessionStorage.eye=1}catch{}
if(!calm&&first){r(0);hero.classList.add('shut');requestAnimationFrame(()=>setTimeout(()=>{hero.classList.add('go-open');hero.classList.remove('shut');setTimeout(()=>open(700),650)},700))}
$('.worlds').addEventListener('click',e=>{
  const b=e.target.closest('[data-eye]');if(!b||b.getAttribute('aria-pressed')==='true')return;
  const id=b.dataset.eye,next=new Image;next.src=`img/${id}_eye.webp`;
  $$('[data-eye]').forEach(x=>x.setAttribute('aria-pressed',x===b));
  run(200,p=>r(R*(1-p)),()=>{seen.setAttribute('href',next.src);$$('.now').forEach(n=>n.hidden=n.dataset.game!==id);open(480)});
});
}

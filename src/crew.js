{
const files=[...document.querySelectorAll('.file')], box=document.querySelector('.pick');
box.classList.add('live');
const show=(id,hit)=>{files.forEach(f=>{f.toggleAttribute('data-on',f.id===id);f.classList.toggle('hit',hit&&f.id===id)});box.querySelectorAll('[data-crew]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.crew===id))};
box.addEventListener('click',e=>{const b=e.target.closest('[data-crew]');if(b)show(b.dataset.crew,true)});
if(files.some(f=>'#'+f.id===location.hash))show(location.hash.slice(1));
}

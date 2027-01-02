// Offline checks. No network, cookies or actual visitor IDs.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const site = __dirname + "/../site/";
const origin = "https://3idfoxstudios.com";
const endpoint = "https://3idfoxstudios.goatcounter.com/count";
const home = fs.readFileSync(site + "index.html", "utf8");
const code = fs.readFileSync(site + "site.js", "utf8");
const routes = {
  "wash-rinse-regret":"duff-quest", "the-devil-you-owe":"the-devil-you-owe",
  "lethemoor":"lethemoor", "no-one-owns-tomorrow":"no-one-owns-tomorrow",
  "salt-and-articles":"pirate-rpg", "the-winter-we-keep":"grandmas-house-rules",
  "total-foxup":"total-foxup", "rush":"rush"
};
function visit(path, {nav={}, url=origin, enabled=true, frame=false}={}) {
  const calls = [], buttons = [{value:"first"}, {value:"again"}];
  const poll = {hidden:true, querySelectorAll:()=>buttons, querySelector:()=>({}),
    addEventListener:(_,cb)=>poll.vote=cb};
  const document = {querySelectorAll:()=>[], getElementById:()=>null,
    querySelector:()=>poll, addEventListener:(_,cb)=>document.click=cb};
  const window = {STUDIO:{analyticsSite:enabled ? endpoint : ""}, fetch:(target, opts)=>{
    calls.push([target,opts]); return Promise.resolve();
  }};
  if (!frame) window.top = window;
  vm.runInNewContext(code, {document,window,location:new URL(path,url),navigator:nav});
  function verify(expected) {
    assert.deepEqual(calls.map(([target,opt])=>{
      assert.equal(opt.credentials,"omit");
      assert.equal(opt.referrerPolicy,"no-referrer");
      assert.equal(opt.cache,"no-store");
      return target;
    }),expected.map(name=>endpoint+"?p="+encodeURIComponent(name)+(name.startsWith("/")?"":"&e=1")));
  }
  function click(href) {
    const a=Object.assign(new URL(href,origin+path),{closest:()=>null,hasAttribute:()=>false});
    document.click({isTrusted:true,target:{closest:()=>a}});
  }
  function vote(i) {poll.vote({isTrusted:true,target:{closest:()=>buttons[i]}});}
  return {poll,verify,click,vote};
}
for (const [name, slug] of Object.entries(routes)) {
  const path="/games/"+name+"/";
  const html=fs.readFileSync(site+path+"index.html","utf8");
  assert(home.includes('href="'+path.slice(1)+'"'));
  const href=html.match(/class="btn" href="([^"]+)"/)[1];
  const local=slug==="the-devil-you-owe";
  assert.equal(href,local?"../../play/":"https://3-eyedfox.itch.io/"+slug);
  for (const [i,suffix] of ["","index.html"].entries()) {
    const t=visit(path+suffix);
    assert.equal(t.poll.hidden,false);
    t.click(href);
    t.vote(i); t.vote(1-i);
    t.verify([path,local?"play-the-devil-you-owe":"play-itch-"+slug,"reported-"+(i?"again-":"first-")+slug]);
  }
  for (const options of [{nav:{doNotTrack:"1"}},{nav:{globalPrivacyControl:true}},{nav:{webdriver:true}},
    {frame:true},{enabled:false},{url:"https://preview.invalid"}]) {
    const t=visit(path,options);
    t.verify([]); assert(t.poll.hidden);
  }
  for (const extra of ["?giscus=sample","?","?utm_source=test","#unlisted"]) visit(path+extra).verify([]);
}
const wrr="/games/wash-rinse-regret/";
const t=visit(wrr);
t.click("https://3-eyedfox.itch.io/duff-quest/purchase");
t.click("https://3-eyedfox.itch.io/duff-quest/purchase?skip");
t.verify([wrr,"download-options-duff-quest"]);
visit("/games/unknown/").verify([]);
console.log("GUIDE TESTS PASS");

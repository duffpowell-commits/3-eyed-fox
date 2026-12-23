// Builds the site into dist/. No packages needed: `node build.mjs`.
// `node build.mjs --preview` writes links that work without a web server that knows about folders.
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib';
const S = JSON.parse(fs.readFileSync('site.json', 'utf8')), LOGO = JSON.parse(fs.readFileSync('src/logo.json', 'utf8'));
const PREVIEW = process.argv.includes('--preview'), D = 'dist';
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const games = S.games.map(g => ({ slug: g.id === 'devil' ? 'the-devil-you-owe' : g.id, ...g }));
const byId = id => games.find(g => g.id === id) || fail(`site.json: no game called "${id}"`);
function fail(m) { console.error(m); process.exit(1) }
const here = new Set([...S.playHere, S.first]);           // the game that opens first is always playable on the site
const order = [byId(S.first), ...games.filter(g => g.id !== S.first)];
for (const id of here) if (!byId(id).build) fail(`${id} has no public web build to put on the site`);

const size = id => { // what a phone downloads the first time, in MB
  const d = `${D}/play/${id}`; if (!fs.existsSync(d)) return 0;
  return Math.round(fs.readdirSync(d).filter(f => /\.(wasm|pck|js)$/.test(f)).reduce((n, f) => n + zlib.gzipSync(fs.readFileSync(`${d}/${f}`), { level: 6 }).length, 0) / 1e6);
};
const mb = Object.fromEntries([...here].map(id => [id, size(id)]));
const link = (up, p) => up + p + (PREVIEW ? 'index.html' : '') || './';
const hold = g => g.hold === 'sideways' ? 'Hold your phone sideways.' : g.hold === 'upright' ? 'Hold your phone upright.' : '';
const state = g => `Free, and still in development. ${hold(g)}${here.has(g.id) ? (mb[g.id] ? ` About ${mb[g.id]} MB the first time.` : '') : ' Opens in a new tab.'}`;
const play = (g, up, t = 'Play it now') => here.has(g.id)
  ? `<a class="gold-b" href="${up}play/${g.id}/index.html" data-play="${g.id}">${t}</a>`
  : `<a class="gold-b" href="${g.play}" target="_blank" rel="noopener">${t}</a>`;
const list = a => `<ul>${a.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
const pic = (up, n, w, h, extra = '') => `<img src="${up}img/${n}.webp" width="${w}" height="${h}" alt="" ${extra}>`;
const LAZY = 'loading="lazy" decoding="async"';
const fox = (id, face) => `<svg class="fox" viewBox="${face ? '0 0 512 512' : '182 166 148 146'}" aria-hidden="true"><defs><clipPath id="lid${id}"><path d="${LOGO.rim}" transform="translate(255.9 250.6) scale(.925 .875) translate(-255.9 -250.6)"/></clipPath><clipPath id="iris${id}"><circle class="ring" cx="255.9" cy="251" r="${face ? 64 : 0}"/></clipPath></defs>${face ? `<path class="gold" fill-rule="evenodd" d="${LOGO.gold}"/>` : ''}<path class="blue" d="${LOGO.rays}"/><path class="blue" fill-rule="evenodd" d="${LOGO.eye}"/><g clip-path="url(#iris${id})"><path class="blue" d="${LOGO.rim}"/><g clip-path="url(#lid${id})"><image class="seen" x="195" y="215" width="122" height="71" preserveAspectRatio="xMidYMid slice"${face ? ` href="img/${order[0].id}_eye.webp"` : ''}/></g></g></svg>`;

function page({ out, title, desc, body, tab, img = 'og.jpg', scripts = [] }) {
  const up = '../'.repeat(out.split('/').length - 1), url = S.url + out.replace(/index\.html$/, '');
  const html = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>${esc(title)}</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="${esc(desc)}">
<meta name="theme-color" content="#000000">
<link rel="canonical" href="${url}">${PREVIEW ? '\n<meta name="robots" content="noindex">' : ''}
<meta property="og:type" content="website"><meta property="og:site_name" content="3i’d Fox Studios"><meta property="og:url" content="${url}">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:image" content="${S.url}img/${img}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="${up}img/icon.png"><link rel="apple-touch-icon" href="${up}img/icon.png">
<link rel="preload" href="${up}fonts/protest.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="${up}site.css">
</head><body data-up="${up}">
<a class="skip" href="#main">Skip to the page</a>
<nav id="nav" aria-label="Site"><a href="${link(up, '')}"${tab === 'games' ? ' aria-current="page"' : ''}>Games</a><a href="${link(up, 'crew/')}"${tab === 'crew' ? ' aria-current="page"' : ''}>Crew</a></nav>
<main id="main">${body(up)}</main>
<footer><img src="${up}img/logo.svg" width="60" height="62" alt=""><div><p>3i’d Fox Studios, Omaha</p><p class="small"><a href="${S.itch}">All our games on itch.io</a></p><p class="small">No cookies and no trackers. Your saves stay in your browser.</p></div></footer>
<div id="stage" hidden role="dialog" aria-label="Game"><div class="load">${fox('p', 0)}<h2></h2><p class="pc" role="status"></p><p class="help" hidden><button type="button" class="gold-b" data-retry>Try again</button><a target="_blank" rel="noopener">Play it on itch.io</a></p><p class="turn" hidden><i></i>Turn your phone sideways for this one.</p></div><div class="bar"><button type="button" data-exit>Exit</button><p hidden>Leave? You keep your last checkpoint.</p><button type="button" data-stay hidden>Stay</button><button type="button" data-leave hidden>Leave</button></div></div>
<script type="application/json" id="data">${JSON.stringify(Object.fromEntries(games.map(g => [g.id, { name: g.name, side: g.hold === 'sideways', itch: g.itch }]))).replace(/</g, '\\u003c')}</script>
${['play.js', ...scripts].map(s => `<script src="${up}${s}" defer></script>`).join('')}
</body></html>
`;
  fs.mkdirSync(path.dirname(`${D}/${out}`), { recursive: true }); fs.writeFileSync(`${D}/${out}`, html);
}

for (const f of fs.existsSync(D) ? fs.readdirSync(D) : []) if (f !== 'play') fs.rmSync(`${D}/${f}`, { recursive: true });
fs.mkdirSync(D, { recursive: true });
for (const f of ['img', 'fonts', 'site.css', 'play.js', 'home.js', 'crew.js']) fs.cpSync(`src/${f}`, `${D}/${f}`, { recursive: true });

page({ out: 'index.html', tab: 'games', scripts: ['home.js'], title: '3i’d Fox Studios', desc: `${S.headline} Gritty, funny games you can play free in your browser.`, body: up => `
<header class="hero">${fox('h', 1)}<p class="word">3i’d Fox Studios</p>
${order.map((g, i) => `<div class="now" data-game="${g.id}"${i ? ' hidden' : ''}><h1>${esc(g.name)}</h1><p class="line">${esc(g.line)}</p><div class="go">${play(g, up)}<a href="${link(up, `games/${g.slug}/`)}">More about it</a></div><p class="state">${state(g)}</p></div>`).join('')}
<div class="worlds" role="group" aria-label="Pick a game">${order.map((g, i) => `<button type="button" data-eye="${g.id}" aria-label="${esc(g.name)}" aria-pressed="${!i}">${pic(up, g.id + '_dot', 200, 116)}</button>`).join('')}</div></header>
<section class="say"><h2>${esc(S.headline)}</h2><p>${esc(S.about)}</p></section>
<section class="bands"><h2>The games</h2>${order.map(g => `<a href="${link(up, `games/${g.slug}/`)}" class="${g.id}">${pic(up, g.id, 1024, 576, LAZY)}<span><b>${esc(g.name)}</b><i>${esc(g.kind)}. ${esc(g.status)}.</i></span></a>`).join('')}</section>
<section class="crewline"><h2>Who makes this</h2><p>One cook and five foxes.</p><a class="strip" href="${link(up, 'crew/')}" aria-label="Meet the crew">${S.crew.map(c => pic(up, c.id + '_s', 180, 180, LAZY)).join('')}</a><a class="blue-b" href="${link(up, 'crew/')}">Meet the crew</a></section>` });

order.forEach((g, i) => { const n = order[(i + 1) % order.length]; page({ out: `games/${g.slug}/index.html`, tab: 'games', title: `${g.name}, by 3i’d Fox Studios`, desc: `${g.line} Free to play in your browser, and still in development.`, img: `og-${g.id}.jpg`, body: up => `<article class="game ${g.id}">
<header>${pic(up, g.id + '_t', 640, 960, 'fetchpriority="high"')}<div><h1>${esc(g.name)}</h1><p>${esc(g.line)}</p>${play(g, up)}<p class="state">${state(g)}${g.warn ? ` ${esc(g.warn)}` : ''}</p>${g.artNote ? `<p class="state">${esc(g.artNote)}</p>` : ''}</div></header>
${g.how ? `<section class="how"><h2>${esc(g.how.title)}</h2>${g.how.steps.map(([a, b]) => `<div><h3>${esc(a)}</h3><p>${esc(b)}</p></div>`).join('')}</section>` : ''}
${g.shots ? `<section class="shots"><h2>What it looks like today</h2><div class="roll ${g.hold}" tabindex="0" role="group" aria-label="Screenshots">${g.shots.map(([s, c]) => `<figure>${g.hold === 'sideways' ? pic(up, s, 960, 444, LAZY) : pic(up, s, 480, 960, LAZY)}<figcaption>${esc(c)}</figcaption></figure>`).join('')}</div><p class="from">From ${esc(g.shotsFrom)}.</p></section>` : ''}
${g.peek ? `<section class="peek"><h2>Third eye</h2><p>${esc(g.peek.note)}</p><div class="look ${g.hold}"><img class="n" src="${up}img/${g.peek.now}.webp" alt="${esc(g.name)} on ${g.peek.nowDate}" ${LAZY}><img class="t" src="${up}img/${g.peek.then}.webp" alt="${esc(g.name)} on ${g.peek.thenDate}" hidden ${LAZY}></div><button type="button" class="blue-b" data-peek data-then="${g.peek.thenDate}" data-now="${g.peek.nowDate}" aria-pressed="false">See it on ${g.peek.thenDate}</button></section>` : ''}
<section class="truth"><h2>What’s done, and what isn’t</h2><div><div><h3>Done</h3>${list(g.done)}</div><div><h3>Not done</h3>${list(g.not)}</div></div><a class="blue-b" href="${g.itch}" target="_blank" rel="noopener">Tell us what broke, on itch.io</a></section>
<a class="next" href="${link(up, `games/${n.slug}/`)}">${pic(up, n.id, 1024, 576, LAZY)}<span>Next game<b>${esc(n.name)}</b></span></a></article>` }) });

page({ out: 'crew/index.html', tab: 'crew', scripts: ['crew.js'], title: 'The roster, 3i’d Fox Studios', desc: 'One line cook in Omaha and five AI foxes.', body: up => `<div class="pick"><h1>The roster</h1><div class="faces" role="group" aria-label="Pick a crew member">${S.crew.map((c, i) => `<button type="button" data-crew="${c.id}" aria-pressed="${!i}">${pic(up, c.id + '_s', 180, 180)}<span>${esc(c.name)}</span></button>`).join('')}</div>${S.crew.map((c, i) => `<div class="file" id="${c.id}"${i ? '' : ' data-on'}>${pic(up, c.id, 560, 560, i ? LAZY : '')}<div><h2>${esc(c.name)}</h2><p class="job">${esc(c.job)}</p><p>${esc(c.bio)}</p><h3>On the record</h3><p>${esc(c.did)}</p><h3>Known problem</h3><p>${esc(c.flaw)}</p><b class="stamp" aria-hidden="true">Cleared for release</b></div></div>`).join('')}</div>
<section class="say"><h2>${esc(S.aiNote[0])}</h2><p>${esc(S.aiNote[1])}</p></section>` });

page({ out: '404.html', title: 'Nothing here, 3i’d Fox Studios', desc: 'That page isn’t on the menu.', body: () => `<section class="lost"><h1>That’s not on the menu</h1><p>The page you wanted moved, or never existed.</p><a class="gold-b" href="${S.url}">See the games</a></section>` });
if (!PREVIEW) {
  fs.writeFileSync(`${D}/404.html`, fs.readFileSync(`${D}/404.html`, 'utf8').replace('<meta charset="utf-8">', `<meta charset="utf-8"><base href="${S.url}">`));
  const pages = ['', 'crew/', ...order.map(g => `games/${g.slug}/`)];
  fs.writeFileSync(`${D}/sitemap.xml`, `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${pages.map(p => `<url><loc>${S.url}${p}</loc></url>`).join('')}</urlset>\n`);
  fs.writeFileSync(`${D}/robots.txt`, `User-agent: *\nAllow: /\nDisallow: /play/\nSitemap: ${S.url}sitemap.xml\n`);
}
console.log(`BUILT ${D}/ first: ${S.first}, playable here: ${[...here].map(id => `${id} (${mb[id]} MB)`).join(', ')}${PREVIEW ? ', preview' : ''}`);

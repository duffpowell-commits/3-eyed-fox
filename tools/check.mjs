// Checks dist/ after a build. Prints SITE CHECK PASS, or every problem it found.
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib';
const bad = [], D = 'dist', S = JSON.parse(fs.readFileSync('site.json', 'utf8'));
const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(`${d}/${e.name}`) : [`${d}/${e.name}`]);
const all = walk(D), pages = all.filter(f => f.endsWith('.html') && !f.startsWith(`${D}/play/`));
if (pages.length !== S.games.length + 3) bad.push(`expected ${S.games.length + 3} pages, got ${pages.length}`);
for (const f of pages) {
  const h = fs.readFileSync(f, 'utf8'), dir = h.includes('<base ') ? D : path.dirname(f);
  if (/undefined|\[object|NaN/.test(h)) bad.push(`${f}: a value is missing`);
  if ((h.match(/<h1/g) || []).length < 1) bad.push(`${f}: no h1`);
  for (const [, u] of h.matchAll(/(?:href|src)="([^"#][^"]*)"/g)) {
    if (/^https?:/.test(u)) continue;
    let t = path.join(dir, u); if (u.endsWith('/') || u === './') t = path.join(t, 'index.html');
    if (!fs.existsSync(t)) bad.push(`${f}: ${u} goes nowhere`);
  }
  for (const [, u] of h.matchAll(/<(?:script|link|img|iframe)[^>]+(?:src|href)="(https?:[^"]+)"/g)) if (!u.startsWith(S.url)) bad.push(`${f}: loads from another site: ${u}`);
  for (const [, id] of h.matchAll(/data-play="([^"]+)"/g)) if (!fs.existsSync(`${D}/play/${id}/index.html`)) bad.push(`${f}: ${id} is not in dist/play, run tools/games.sh`);
}
for (const f of all) if (fs.statSync(f).size > 95e6) bad.push(`${f} is over 95 MB, GitHub refuses files over 100 MB`);
const total = all.reduce((n, f) => n + fs.statSync(f).size, 0); if (total > 900e6) bad.push('the site is near the 1 GB limit of GitHub Pages');
// What the home page loads before anyone taps Play (lazy pictures left out).
const home = fs.readFileSync(`${D}/index.html`, 'utf8');
const first = new Set(['index.html', 'site.css', 'play.js', 'home.js', 'fonts/protest.woff2', 'fonts/hanken.woff2', `img/${S.first}_eye.webp`, 'img/logo.svg']);
for (const [t, u] of home.matchAll(/<img[^>]+src="([^"]+)"[^>]*>/g)) if (!t.includes('lazy')) first.add(u);
const bytes = [...first].reduce((n, f) => { const b = fs.readFileSync(`${D}/${f}`); return n + (/\.(html|css|js|svg)$/.test(f) ? zlib.gzipSync(b).length : b.length) }, 0);
if (bytes > 1e6) bad.push(`home page is ${bytes} bytes before Play, over 1 MB`);
const words = pages.map(f => fs.readFileSync(f, 'utf8')).join(' ');
for (const w of ['Twisted Fork', 'Madison', 'Octavia', 'gmail.com']) if (words.includes(w)) bad.push(`private word on the site: ${w}`);
if (bad.length) { console.error(bad.join('\n')); console.error(`SITE CHECK FAIL (${bad.length})`); process.exit(1) }
console.log(`SITE CHECK PASS: ${pages.length} pages, home ${Math.round(bytes / 1000)} KB before Play, whole site ${Math.round(total / 1e6)} MB`);

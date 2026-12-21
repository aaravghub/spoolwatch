// Copies the shared static assets (frames, photos, fonts, docs page) from site/ into public/.
import { cpSync, rmSync, mkdirSync } from 'node:fs';
const src = new URL('../../site/', import.meta.url), dst = new URL('../public/', import.meta.url);
rmSync(dst, { recursive: true, force: true }); mkdirSync(dst);
for (const p of ['img', 'seq', 'fonts', 'css', 'src-data', 'docs.html', '404.html', 'robots.txt', 'sitemap.xml'])
  cpSync(new URL(p, src), new URL(p, dst), { recursive: true });
console.log('public synced');

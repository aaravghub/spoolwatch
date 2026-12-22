// Renders the React app to static HTML inside dist/index.html, so the page has its content without script.
import { readFileSync, writeFileSync, rmSync } from 'node:fs';
const dist = new URL('../../dist/index.html', import.meta.url);
const { render } = await import(new URL('../.ssr/entry-server.js', import.meta.url));
const html = readFileSync(dist, 'utf8');
if (!html.includes('<!--app-->')) throw new Error('no <!--app--> marker in dist/index.html');
writeFileSync(dist, html.replace('<!--app-->', render()));
rmSync(new URL('../.ssr', import.meta.url), { recursive: true, force: true });
// keep the design notes, frames and QA shots that get copied into dist for checking off the live site
// and the JPEG frames the page no longer loads (it serves WebP copies), plus folders only the old static page used
writeFileSync(new URL('../../dist/.assetsignore', import.meta.url),
  ['*.md', 'design', 'qa', 'src-data', 'seq/hero/*.jpg', 'img/field/*.jpg', 'img/stages/*.jpg', 'seq/fail', 'img/catch'].join('\n') + '\n');
console.log('prerendered dist/index.html');

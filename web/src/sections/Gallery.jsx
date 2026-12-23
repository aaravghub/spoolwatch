import { useEffect, useRef, useState } from 'react';
import { gsap, ScrollTrigger, reduced } from '../lib/motion.js';
import { helixTiles, stats, THRESHOLD, webp } from '../data/content.js';

const STEP = 30; // degrees between cards round the helix

// Act 6. Desktop (ref: helix-scroll-gallery): a spiral of curved cards that turns as you scroll;
// cards facing away are flipped back, so their labels still read. Phone (ref: smear-carousel): a row whose outer cards
// stretch into streaks the faster it moves. Reduced motion and no script: a plain grid.
export default function Gallery() {
  const root = useRef(null);
  const [open, setOpen] = useState(null);

  useEffect(() => {
    const sec = root.current;
    const track = sec.querySelector('.helix');
    const cards = [...track.children];
    if (reduced()) { sec.classList.add('grid-mode'); return; }

    if (innerWidth >= 1100) {
      sec.classList.add('helix-mode');
      const R = () => Math.min(560, innerWidth * 0.36);
      const PERSP = 1700; // .helix perspective
      // The spiral lives in the band under the heading and the stats. The front card travels down that
      // band and no further; cards rising past it fade before they reach the words.
      let band = 0, amp = 0, cy = 0, ch = 0, cw = 0;
      const measure = () => {
        const top = sec.querySelector('.gal-top'), stage = sec.querySelector('.gal-stage');
        band = top.offsetTop + top.offsetHeight + 48;
        cw = cards[0].offsetWidth; ch = cards[0].offsetHeight;
        const sFront = PERSP / (PERSP - R());
        const free = stage.clientHeight - band - 16;
        amp = Math.max(0, (free - ch * sFront) / 2) / sFront;
        cy = band + free / 2;
        track.style.top = `${cy}px`;
      };
      const render = (p) => {
        const turn = -p * (cards.length - 1) * STEP;
        const r = R();
        const k = Math.min(1, innerHeight / 900); // the spiral's rise scales with the screen height
        cards.forEach((el, i) => {
          const a = i * STEP + turn;
          const rad = (a * Math.PI) / 180;
          const y = (i - (cards.length - 1) * p) * 30 * k;
          const T = y + (2 * p - 1) * amp;
          const face = Math.cos(rad) * (1 - Math.min(1, Math.max(0, (Math.abs(y) - 150 * k) / (160 * k))));
          el.style.transform = `translate(-50%, -50%) translateY(${T.toFixed(1)}px) rotateY(${a.toFixed(2)}deg) translateZ(${r.toFixed(0)}px)${Math.cos(rad) < 0 ? ' scaleX(-1)' : ''}`;
          // Projected top edge, taken at the card's nearest corner so the estimate errs high.
          const s = PERSP / (PERSP - (r * Math.cos(rad) + (cw / 2) * Math.abs(Math.sin(rad))));
          const clear = Math.min(1, Math.max(0, (cy + (T - ch / 2) * s - band + 48) / 48));
          const o = Math.max(0, Math.abs(y) > 310 * k ? 0 : 0.2 + 0.8 * Math.max(0, face)) * clear;
          el.style.opacity = o.toFixed(2);
          // Only cards facing the reader take the pointer; hidden ones leave the page entirely.
          el.style.visibility = o < 0.02 ? 'hidden' : '';
          el.style.pointerEvents = face > 0.6 && clear > 0.9 ? '' : 'none';
          el.style.zIndex = String(Math.round(face * 100) + 100);
          el.tabIndex = face > 0.6 && clear > 0.9 ? 0 : -1;
        });
      };
      measure();
      render(0);
      const trig = ScrollTrigger.create({
        trigger: sec, start: 'top top', end: '+=240%', pin: true, scrub: true,
        onUpdate: (self) => render(self.progress),
        onRefresh: (self) => { measure(); render(self.progress); },
      });
      return () => { trig.kill(); sec.classList.remove('helix-mode'); };
    }

    sec.classList.add('smear-mode');
    let last = track.scrollLeft, v = 0, raf = 0;
    const tick = () => {
      v *= 0.88;
      const mid = track.scrollLeft + track.clientWidth / 2;
      cards.forEach((el) => {
        const off = (el.offsetLeft + el.offsetWidth / 2 - mid) / track.clientWidth;
        const smear = Math.min(1.8, Math.abs(v) * 0.02 * Math.abs(off) * 4);
        el.style.transformOrigin = off > 0 ? 'left center' : 'right center';
        el.style.transform = `scaleX(${(1 + smear).toFixed(3)})`;
        el.style.filter = smear > 0.05 ? `blur(${(smear * 2).toFixed(1)}px)` : '';
      });
      raf = Math.abs(v) > 0.2 ? requestAnimationFrame(tick) : 0;
    };
    const onScroll = () => { v = track.scrollLeft - last; last = track.scrollLeft; if (!raf) raf = requestAnimationFrame(tick); };
    track.addEventListener('scroll', onScroll, { passive: true });
    return () => { track.removeEventListener('scroll', onScroll); cancelAnimationFrame(raf); };
  }, []);

  useEffect(() => {
    const d = root.current.querySelector('dialog');
    if (open !== null && !d.open) d.showModal();
    if (open === null && d.open) d.close();
  }, [open]);

  const t = open !== null ? helixTiles[open] : null;
  return (
    <section className="gallery" data-act="5" data-tilt ref={root} aria-labelledby="gal-h">
      <div className="gal-stage">
        <div className="gal-top">
        <div className="gal-head">
          <h2 id="gal-h" data-reveal="left">What the model flags</h2>
          <p data-reveal="left">Sample Bambu frames with the shipped model's real score; the spaghetti is pasted in. It flags at {THRESHOLD.toFixed(2)}. Across the full held-out test it caught 80%.</p>
        </div>
        <dl className="gal-stats" data-reveal="right">
          <div><dt>Sample frames with spaghetti, flagged</dt><dd>{stats.pasteFlagged} of {stats.paste}</dd></div>
          <div><dt>Sample good frames, flagged anyway</dt><dd>{stats.goodFlagged} of {stats.good}</dd></div>
        </dl>
        </div>
        <div className="helix">
          {helixTiles.map((tile, i) => {
            const hit = tile.score >= THRESHOLD;
            return (
              <button className="hcard" type="button" key={tile.src} onClick={() => setOpen(i)} aria-label={`${hit ? 'Flagged' : 'Score'} ${tile.score.toFixed(2)}, open frame`}>
                <img src={webp(tile.src)} data-inset alt="" width="960" height="600" loading="lazy" decoding="async" />
                <span className={hit ? 'chip hit' : 'chip'}>{hit ? 'Flagged' : 'Score'} {tile.score.toFixed(2)}</span>
              </button>
            );
          })}
        </div>
      </div>
      <dialog className="lightbox" onClose={() => setOpen(null)} onClick={(e) => e.target === e.currentTarget && setOpen(null)}>
        {t && (
          <figure>
            <img src={webp(t.src)} data-inset alt={t.alt} width="960" height="600" />
            <figcaption>
              <span className={t.score >= THRESHOLD ? 'chip hit' : 'chip'}>{t.score >= THRESHOLD ? 'Flagged' : 'Passed'} {t.score.toFixed(2)}</span>
              {t.alt}
              <button className="btn ghost" type="button" onClick={() => setOpen(null)} autoFocus>Close</button>
            </figcaption>
          </figure>
        )}
      </dialog>
    </section>
  );
}

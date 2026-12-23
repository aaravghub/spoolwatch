import { useEffect, useRef } from 'react';
import { gsap, ScrollTrigger, reduced, finePointer, clamp01 } from '../lib/motion.js';
import { loadSequence, drawCover } from '../lib/seq.js';
import { HA_LINK } from '../data/content.js';

const LETTERS = 'Spoolwatch'.split('');
const PORTAL = 2; // the first "o": the spool
const FRAMES = 240; // 0-119 the rendered P1S, 120-239 the real chamber timelapse
const frameSrc = (i) => `seq/hero/${String(i).padStart(3, '0')}.webp`;
// Phones get an 800px set of every second frame (site/seq/hero-s), a fifth of the bytes.
const phoneSrc = (i) => `seq/hero-s/${String(i).padStart(3, '0')}.webp`;

// Act 1-2. The wordmark is the hero (ref: sticky-portal-reveal). The rendered P1S shows through
// the counter of the "o"; scrolling dives into it until the chamber fills the screen, the film
// plays from the P1S door into the real camera, and two lines close the act.
// Letters swell under the cursor (ref: pressure-type-hero); with no cursor a slow wave rolls through.
export default function Hero({ onProgress }) {
  const root = useRef(null);

  useEffect(() => {
    const sec = root.current;
    const word = sec.querySelector('.word');
    const spans = [...word.querySelectorAll('span')];
    const po = spans[PORTAL];
    const portal = sec.querySelector('.portal');
    const media = sec.querySelector('.portal-media');
    const canvas = sec.querySelector('canvas');
    const ctx = canvas.getContext('2d');
    const ui = sec.querySelectorAll('[data-hero-ui]');
    const lines = sec.querySelectorAll('.film-line');
    const scrim = sec.querySelector('.film-scrim');
    const cap = sec.querySelector('.hero-cap');
    const still = reduced();
    const phone = innerWidth < 768;

    const seq = loadSequence({
      count: FRAMES, step: phone ? 2 : 1, width: phone ? 800 : 1600, path: phone ? phoneSrc : frameSrc,
      onProgress: (f) => onProgress?.(f),
    });

    const st = { p: 0, W: 0, H: 0, c: [0, 0], r0: 40, sEnd: 30, drawn: -1, weights: spans.map(() => 560), px: -1e4, py: -1e4, lastMove: -1e4 };

    const size = () => {
      const dpr = Math.min(devicePixelRatio || 1, 2);
      st.W = innerWidth; st.H = sec.querySelector('.hero-stage').clientHeight;
      canvas.width = st.W * dpr; canvas.height = st.H * dpr;
      st.drawn = -1;
    };
    const measure = () => {
      const r = po.getBoundingClientRect();
      const s = sec.querySelector('.hero-stage').getBoundingClientRect();
      // The counter of the thin "o", measured in the rendered font: its centre sits 52.2% across and
      // 53.8% down the letter's box, and it is 73% of the box wide.
      st.c = [r.left - s.left + r.width * 0.522, r.top - s.top + r.height * 0.538];
      st.r0 = po.offsetWidth * 0.355; // offsetWidth ignores the zoom transform
      st.sEnd = (Math.hypot(st.W, st.H) / st.r0) * 1.15;
      word.style.transformOrigin = `${po.offsetLeft + po.offsetWidth * 0.522}px ${po.offsetTop + po.offsetHeight * 0.538}px`;
    };

    const render = () => {
      const { p, W, H, c, r0, sEnd } = st;
      const z = clamp01((p - 0.06) / 0.5);
      const s = Math.exp(z * Math.log(sEnd));
      word.style.transform = `translate(-50%, -50%) scale(${s})`;
      const fade = 1 - clamp01((s - 1.2) / 2.5);
      spans.forEach((el, i) => { if (i !== PORTAL) el.style.opacity = fade; });
      po.style.opacity = 1 - clamp01((z - 0.75) / 0.2);

      // The portal: a circle the size of the "o" counter, growing with the word.
      const r = r0 * s;
      portal.style.clipPath = `circle(${r.toFixed(1)}px at ${c[0].toFixed(1)}px ${c[1].toFixed(1)}px)`;
      // The film sits small inside the counter at first, then grows to fill the screen.
      const m0 = (r0 * 3.4) / H;
      const m = Math.min(1, m0 * s);
      const t = (m - m0) / (1 - m0);
      const cx = c[0] + (W / 2 - c[0]) * t, cy = c[1] + (H / 2 - c[1]) * t;
      media.style.transform = `translate(${(cx - (W * m) / 2).toFixed(1)}px, ${(cy - (H * m) / 2).toFixed(1)}px) scale(${m.toFixed(4)})`;

      const k = seq.nearest(Math.round(clamp01(p / 0.86) * (FRAMES - 1)));
      if (k >= 0 && k !== st.drawn) {
        // Phones: a portrait crop blows the camera frame up to a blur, so the camera half pulls back and shows more of it.
        const zoom = phone ? 1 - 0.4 * clamp01((k - 90) / 30) : 1;
        ctx.fillRect(0, 0, canvas.width, canvas.height); drawCover(ctx, seq.get(k), canvas.width, canvas.height, zoom); st.drawn = k; canvas.dataset.ready = '1';
      }
      cap.textContent = st.drawn < 120 ? 'Rendered P1S' : 'Real Bambu chamber camera';

      const u = clamp01(p / 0.08);
      ui.forEach((el) => { el.style.opacity = 1 - u; el.style.transform = `translateX(${-48 * u}px)`; el.style.visibility = u >= 1 ? 'hidden' : ''; });
      const l = clamp01((p - 0.8) / 0.12);
      scrim.style.opacity = clamp01(l * 5); // the scrim is in before the white lines reach the print
      lines.forEach((el, i) => {
        const k = clamp01((l - 0.1) * 1.78 - i * 0.6); // same end state, starts once the scrim is half in
        el.style.clipPath = `inset(-10% ${(100 - k * 100).toFixed(1)}% -10% 0)`;
        el.style.transform = `translateX(${(-60 * (1 - k)).toFixed(1)}px)`;
        el.style.visibility = k > 0 ? 'visible' : 'hidden';
      });
    };

    // Pressure type: weight follows the cursor, spring-smoothed; idle, a wave rolls through.
    const pressure = (time, dt) => {
      if (st.p > 0.02) return;
      const idle = time - st.lastMove > 2.5;
      let changed = false;
      spans.forEach((el, i) => {
        if (i === PORTAL) return;
        let target;
        if (idle || still) {
          target = still ? 560 : 520 + 220 * Math.sin(time * 1.4 - i * 0.55);
        } else {
          const b = el.getBoundingClientRect();
          const d = Math.hypot(b.left + b.width / 2 - st.px, b.top + b.height / 2 - st.py);
          target = 300 + 600 * Math.exp(-((d / 220) ** 2));
        }
        const w = st.weights[i] + (target - st.weights[i]) * (1 - Math.exp(-dt * 9));
        if (Math.abs(w - st.weights[i]) > 0.5) changed = true;
        st.weights[i] = w;
        el.style.fontWeight = w.toFixed(0);
      });
      if (changed) { measure(); render(); }
    };
    const onMove = (e) => { st.px = e.clientX; st.py = e.clientY; st.lastMove = gsap.ticker.time; };
    const tick = (time, dt) => pressure(time, dt / 1000);
    if (finePointer()) addEventListener('pointermove', onMove, { passive: true });
    if (!still) gsap.ticker.add(tick);

    const onResize = () => { size(); measure(); render(); };
    size(); measure(); render();
    document.fonts?.ready.then(onResize);
    addEventListener('resize', onResize);

    seq.ready.then(() => render());
    const first = setInterval(() => { st.drawn = -1; render(); if (canvas.dataset.ready) clearInterval(first); }, 120);

    let trig;
    if (!still) {
      trig = ScrollTrigger.create({
        trigger: sec, start: 'top top', end: '+=320%', pin: true, scrub: true,
        onUpdate: (self) => { st.p = self.progress; render(); },
      });
    }
    return () => {
      clearInterval(first);
      trig?.kill();
      gsap.ticker.remove(tick);
      removeEventListener('pointermove', onMove);
      removeEventListener('resize', onResize);
    };
  }, [onProgress]);

  return (
    <section className="hero" data-act="1" data-pin data-sequence="seq/hero" ref={root}>
      <div className="hero-stage">
        <div className="portal" aria-hidden="true">
          <div className="portal-media">
            <img className="portal-poster" src={frameSrc(0)} alt="" width="1600" height="981" />
            <canvas />
          </div>
        </div>
        <p className="word" aria-hidden="true">
          {LETTERS.map((ch, i) => [<span key={i} className={i === PORTAL ? 'spool' : undefined}>{ch}</span>, i === 4 && <br key="brk" className="brk" />])}
        </p>
        <div className="hero-copy" data-hero-ui>
          <h1><span className="visually-hidden">Spoolwatch: </span>Catches failed prints on Bambu Lab printers.</h1>
          <p>It reads the chamber camera, checks every layer against your G-code, and pauses the print.</p>
        </div>
        <div className="hero-actions" data-hero-ui>
          <a className="btn ghost" href="/docs" data-magnetic>Read the docs</a>
          <a className="btn" href={HA_LINK} data-magnetic>Install for Home Assistant</a>
        </div>
        <p className="hero-cap">Rendered P1S</p>
        <div className="film-scrim" aria-hidden="true" />
        <p className="film-lines">
          <span className="film-line">Layer by layer,</span>
          <span className="film-line dim">against its G-code.</span>
        </p>
      </div>
      <figure className="film-still">
        <img src={frameSrc(200)} alt="The real chamber camera of a Bambu Lab printer, mid-print" width="1600" height="981" loading="lazy" />
        <figcaption>The real chamber camera, mid-print.</figcaption>
      </figure>
    </section>
  );
}

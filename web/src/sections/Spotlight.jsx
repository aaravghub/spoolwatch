import { useEffect, useRef, useState } from 'react';
import { gsap, ScrollTrigger, reduced, finePointer } from '../lib/motion.js';

// Act 4 (refs: spotlight-reveal-hero, reveal-hover-effect skill). The cursor is a soft spotlight
// over a real chamber frame; under it is the picture Spoolwatch reasons about. On touch it sweeps
// by itself as you scroll, and a button shows the whole layer for keyboard and touch.
export default function Spotlight() {
  const root = useRef(null);
  const [all, setAll] = useState(false);

  useEffect(() => {
    const fig = root.current.querySelector('.see-frame');
    const st = { x: 0, y: 0, tx: 0, ty: 0, r: 0, tr: 0, inside: false, frame: 0 };
    const still = reduced();
    const radius = () => Math.min(260, Math.max(140, fig.clientWidth * 0.24));
    const set = () => {
      fig.style.setProperty('--rx', `${st.x.toFixed(1)}px`);
      fig.style.setProperty('--ry', `${st.y.toFixed(1)}px`);
      fig.style.setProperty('--rr', `${st.r.toFixed(1)}px`);
    };
    const tick = () => {
      st.frame = 0;
      const e = still ? 1 : 0.1, er = still ? 1 : 0.14;
      st.x += (st.tx - st.x) * e; st.y += (st.ty - st.y) * e; st.r += (st.tr - st.r) * er;
      set();
      if (Math.abs(st.tx - st.x) > 0.1 || Math.abs(st.ty - st.y) > 0.1 || Math.abs(st.tr - st.r) > 0.1) schedule();
    };
    const schedule = () => { if (!st.frame) st.frame = requestAnimationFrame(tick); };
    const target = (cx, cy) => { const b = fig.getBoundingClientRect(); st.tx = cx - b.left; st.ty = cy - b.top; };

    if (finePointer()) {
      // At rest the light parks on the left clump, so the idea reads before anyone moves the mouse.
      const park = () => { st.tx = fig.clientWidth * 0.3; st.ty = fig.clientHeight * 0.66; st.tr = radius() * 0.75; };
      park(); st.x = st.tx; st.y = st.ty; st.r = st.tr; set();
      const enter = (e) => {
        target(e.clientX, e.clientY);
        st.inside = true; st.tr = radius(); schedule();
      };
      const move = (e) => { if (!st.inside) return enter(e); target(e.clientX, e.clientY); schedule(); };
      const leave = () => { st.inside = false; park(); schedule(); };
      fig.addEventListener('pointerenter', enter);
      fig.addEventListener('pointermove', move);
      fig.addEventListener('pointerleave', leave);
      addEventListener('blur', leave);
      return () => {
        cancelAnimationFrame(st.frame);
        fig.removeEventListener('pointerenter', enter);
        fig.removeEventListener('pointermove', move);
        fig.removeEventListener('pointerleave', leave);
        removeEventListener('blur', leave);
      };
    }
    // Touch: the spotlight travels across the bed as the section scrolls through.
    const trig = ScrollTrigger.create({
      trigger: fig, start: 'top 85%', end: 'bottom 20%', scrub: true,
      onUpdate: (self) => {
        const w = fig.clientWidth, h = fig.clientHeight, p = self.progress;
        st.tx = w * (0.15 + 0.7 * p); st.ty = h * (0.62 - 0.12 * Math.sin(p * Math.PI)); st.tr = radius() * 0.8;
        if (st.r < 0.5) { st.x = st.tx; st.y = st.ty; }
        schedule();
      },
    });
    return () => { cancelAnimationFrame(st.frame); trig.kill(); };
  }, []);

  return (
    <section id="see" className="see" data-act="3" data-anim ref={root} aria-labelledby="see-h">
      <h2 id="see-h" data-reveal="left">See what it sees</h2>
      <div className="see-copy">
        <p data-reveal="right"><span className="see-fine">Move over the frame. Under your cursor is</span><span className="see-touch">As you scroll, the light sweeps across the frame and shows</span> the picture Spoolwatch actually reasons about.</p>
        <ul className="key" data-reveal="right">
          <li><i className="k-blue" />Where the G-code says plastic should be</li>
          <li><i className="k-heat" />Plastic the G-code never asked for</li>
        </ul>
        <button className="btn ghost" type="button" aria-pressed={all} onClick={() => setAll((v) => !v)} data-magnetic>
          {all ? 'Show the camera' : 'Show what it sees'}
        </button>
      </div>
      <figure className={all ? 'see-fig all' : 'see-fig'} data-reveal="up">
        <div className="see-frame">
        <img src="img/stages/camera.webp" data-inset alt="A real Bambu chamber frame with two printed parts and two clumps of spaghetti on the bed" width="1280" height="800" />
        <img className="see-over" src="img/stages/vision.webp" data-inset alt="" aria-hidden="true" width="1280" height="800" loading="lazy" />
        </div>
        <figcaption>A real Bambu chamber frame, with spaghetti pasted in on both sides.</figcaption>
      </figure>
    </section>
  );
}

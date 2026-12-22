import { useEffect, useRef } from 'react';
import { gsap, ScrollTrigger, reduced, clamp01 } from '../lib/motion.js';
import { steps, webp } from '../data/content.js';
import tp from '../data/toolpath.json';
import field from '../data/field.json';

// Two real frames for the camera panel: a clean layer, then the same printer with spaghetti in it.
const CLEAN = field.tiles.find((t) => t.src === 'img/field/good-00.jpg');
const FAIL = field.tiles.find((t) => t.src === 'img/field/paste-00.jpg');

// One real layer as a slicer lays it: two walls, the bore, 45-degree infill.
const LAYER = [...tp.walls, tp.hole, tp.infill].join(' ');
// A clump of spaghetti the G-code never asked for, off the gear's rim.
const SPAG = (() => {
  let d = 'M318 92';
  for (let i = 1; i <= 26; i++) {
    const a = i * 0.9;
    d += ` Q${(318 + 22 * Math.cos(a * 1.7) + i * 0.6).toFixed(1)} ${(92 + 18 * Math.sin(a * 2.3)).toFixed(1)} ${(320 + 16 * Math.sin(a)).toFixed(1)} ${(94 + 14 * Math.cos(a * 1.3)).toFixed(1)}`;
  }
  return d;
})();

// Act 5 (ref: taxiing-jet-steps). The nozzle travels the real toolpath with scroll and draws it;
// each step lights as the nozzle reaches it. Spaghetti appears, the strike lands, and the head
// takes off: it lifts clear of the part, which is what a pause looks like on the printer.
export default function HowItWorks() {
  const root = useRef(null);

  useEffect(() => {
    const sec = root.current;
    const drawn = sec.querySelector('.tp-drawn');
    const spag = sec.querySelector('.tp-spag');
    const gear = sec.querySelector('.tp-gear');
    const nozzle = sec.querySelector('.tp-nozzle');
    const glow = sec.querySelector('.tp-glow');
    const items = [...sec.querySelectorAll('.step')];
    const panels = [...sec.querySelectorAll('[data-panel]')];
    const strikes = [...sec.querySelectorAll('.strike')];
    const layers = [...sec.querySelectorAll('.layer')];
    const count = sec.querySelector('.strike-count');
    const fail = sec.querySelector('.cam-fail');
    const scoreEl = sec.querySelector('.cam-score');
    const L = drawn.getTotalLength();
    const LS = spag.getTotalLength();
    drawn.style.strokeDasharray = `${L} ${L}`;
    spag.style.strokeDasharray = `${LS} ${LS}`;

    const render = (p) => {
      const d = clamp01(p / 0.7);
      drawn.style.strokeDashoffset = (L * (1 - d)).toFixed(1);
      const rot = 30 * p;
      gear.setAttribute('transform', `rotate(${rot.toFixed(2)} 200 200)`);
      // Nozzle position: the head of the drawn path, carried round with the gear.
      const end = drawn.getPointAtLength(L);
      const hop = clamp01((p - 0.7) / 0.04); // the head travels from the last infill line to the clump
      const pt = d < 1 ? drawn.getPointAtLength(L * d) : { x: end.x + (318 - end.x) * hop, y: end.y + (92 - end.y) * hop };
      const a = (rot * Math.PI) / 180, dx = pt.x - 200, dy = pt.y - 200;
      let nx = 200 + dx * Math.cos(a) - dy * Math.sin(a), ny = 200 + dx * Math.sin(a) + dy * Math.cos(a);
      const s = clamp01((p - 0.72) / 0.1);
      spag.style.strokeDashoffset = (LS * (1 - s)).toFixed(1);
      // Takeoff: the head lifts clear and climbs out of frame.
      const lift = clamp01((p - 0.84) / 0.16);
      const e = lift * lift;
      ny -= 260 * e; nx += 60 * e;
      nozzle.setAttribute('transform', `translate(${nx.toFixed(1)} ${ny.toFixed(1)}) scale(${(1 + 0.8 * e).toFixed(3)})`);
      glow.style.opacity = (0.35 + 0.5 * lift).toFixed(2);
      sec.style.setProperty('--strike', s.toFixed(2));
      const k = p < 0.22 ? 0 : p < 0.45 ? 1 : p < 0.72 ? 2 : 3;
      items.forEach((el, i) => { el.classList.toggle('on', i === k); el.classList.toggle('done', i < k); });
      // Panels light with their step: the layer, the frame, the comparison, the strikes.
      panels.forEach((el) => el.classList.toggle('lit', el.dataset.panel.split(' ').includes(String(k))));
      fail.style.opacity = s.toFixed(2);
      scoreEl.textContent = s > 0.5 ? `Flagged ${FAIL.score.toFixed(2)}` : `Score ${CLEAN.score.toFixed(2)}`;
      scoreEl.classList.toggle('hit', s > 0.5);
      layers.forEach((el, i) => el.classList.toggle('on', i < Math.round(d * layers.length)));
      const n = p < 0.76 ? 0 : p < 0.82 ? 1 : p < 0.88 ? 2 : 3;
      strikes.forEach((el, i) => el.classList.toggle('on', i < n));
      count.textContent = n < 3 ? `${n} of 3 strikes` : 'Print paused';
      count.classList.toggle('paused', n === 3);
    };

    if (reduced()) { render(1); items.forEach((el) => el.classList.add('on')); return; }
    render(0);
    const trig = ScrollTrigger.create({
      trigger: sec, start: 'top top', end: '+=220%', pin: true, scrub: true,
      onUpdate: (self) => render(self.progress),
    });
    return () => trig.kill();
  }, []);

  return (
    <section id="how" className="how" data-act="4" data-pin ref={root} aria-labelledby="how-h">
      <div className="how-stage">
        <div className="how-copy">
          <h2 id="how-h">How it works</h2>
          <ol className="steps">
            {steps.map(([t, body]) => (
              <li className="step" key={t}><h3>{t}</h3><p>{body}</p></li>
            ))}
          </ol>
        </div>
        <div className="bento">
          <figure className="pnl pnl-gear" data-panel="0 3">
            <figcaption>This layer, read from the G-code</figcaption>
            <svg className="tp" viewBox="-20 -120 440 540" preserveAspectRatio="xMidYMax meet" role="img" aria-label="One layer of a gear drawn by the nozzle, then a clump of spaghetti, then the nozzle lifting away">
              <g className="tp-gear">
                <path className="tp-ghost" d={LAYER} />
                <path className="tp-drawn" d={LAYER} />
                <path className="tp-spag" d={SPAG} />
              </g>
              <g className="tp-nozzle">
                <circle className="tp-glow" r="18" />
                <circle className="tp-tip" r="5" />
              </g>
            </svg>
          </figure>
          <figure className="pnl pnl-cam" data-panel="1 2">
            <img src={webp(CLEAN.src)} data-inset alt="A real Bambu chamber frame of a clean layer" width="960" height="600" loading="lazy" />
            <img className="cam-fail" src={webp(FAIL.src)} data-inset alt="" aria-hidden="true" width="960" height="600" loading="lazy" />
            <figcaption><span className="cap-t">Chamber camera, this layer</span> <span className="chip cam-score">Score {CLEAN.score.toFixed(2)}</span></figcaption>
          </figure>
          <div className="pnl pnl-strike" data-panel="3">
            <p className="strike-count" aria-live="polite">0 of 3 strikes</p>
            <div className="strikes" aria-hidden="true">
              {Array.from({ length: 12 }, (_, i) => <i className="layer" key={i} />)}
              <i className="strike" /><i className="strike" /><i className="strike" />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

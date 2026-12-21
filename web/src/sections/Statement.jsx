import { useEffect, useRef, useState } from 'react';
import { gsap, reduced } from '../lib/motion.js';

const LINES = ['It starts in dry-run.', 'Pausing is your call.'];

// Act 7 (ref: scroll-fill-headline). The words fill from pale to ink as you scroll.
const NODES = [
  ['Chamber camera', 'A frame each layer'],
  ['Spoolwatch', 'Compares it with the G-code'],
  ['Home Assistant', 'Notifies you, keeps the evidence'],
];

export default function Statement() {
  const root = useRef(null);
  const [armed, setArmed] = useState(false);
  useEffect(() => {
    if (reduced()) return;
    const sec = root.current;
    const ctx = gsap.context(() => {
      gsap.fromTo(sec.querySelectorAll('.fw'), { opacity: 0.16 }, {
        opacity: 1, stagger: 0.12, ease: 'none',
        scrollTrigger: { trigger: sec.querySelector('h2'), start: 'top 82%', end: 'bottom 38%', scrub: true },
      });
      // The signal travels the path as you scroll (ref: ink-orbit-features live diagram).
      gsap.fromTo(sec.querySelector('.flow-dot'), { left: '0%' }, {
        left: '100%', ease: 'none',
        scrollTrigger: { trigger: sec.querySelector('.flow'), start: 'top 85%', end: 'bottom 35%', scrub: true },
      });
      gsap.fromTo(sec.querySelector('.statement-note'), { x: 60, autoAlpha: 0 }, {
        x: 0, autoAlpha: 1, ease: 'power2.out',
        scrollTrigger: { trigger: sec, start: 'top 45%', end: 'top 20%', scrub: true },
      });
    }, sec);
    return () => ctx.revert();
  }, []);
  return (
    <section className="statement" data-act="6" data-scrub ref={root} aria-labelledby="st-h">
      <h2 id="st-h">
        {LINES.map((line) => (
          <span className="fl" key={line}>{line.split(' ').map((w, i) => <span className="fw" key={i}>{w} </span>)}</span>
        ))}
      </h2>
      <div className="statement-foot">
        <p className="statement-note">Out of the box it saves evidence and sends you a notification. Turn on pausing once you trust it on your printer.</p>
        <button type="button" className={armed ? 'arm on' : 'arm'} aria-pressed={armed} onClick={() => setArmed(!armed)}>
          <span className="arm-knob" aria-hidden="true" />Pausing {armed ? 'on' : 'off'}
        </button>
      </div>
      <ol className="flow" aria-label="Where a failed print goes">
        <span className="flow-line" aria-hidden="true"><span className="flow-dot" /></span>
        {NODES.map(([t, d]) => <li key={t}><strong>{t}</strong><span>{d}</span></li>)}
        <li className={armed ? 'last on' : 'last'}><strong>Your printer</strong><span>{armed ? 'Pauses the print' : 'Would pause (dry-run)'}</span></li>
      </ol>
    </section>
  );
}

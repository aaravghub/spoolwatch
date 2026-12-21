import { useEffect, useRef } from 'react';
import { gsap, reduced } from '../lib/motion.js';

const LINES = ['It starts in dry-run.', 'Pausing is your call.'];

// Act 7 (ref: scroll-fill-headline). The words fill from pale to ink as you scroll.
export default function Statement() {
  const root = useRef(null);
  useEffect(() => {
    if (reduced()) return;
    const sec = root.current;
    const ctx = gsap.context(() => {
      gsap.fromTo(sec.querySelectorAll('.fw'), { opacity: 0.16 }, {
        opacity: 1, stagger: 0.12, ease: 'none',
        scrollTrigger: { trigger: sec.querySelector('h2'), start: 'top 82%', end: 'bottom 38%', scrub: true },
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
      <p className="statement-note">Out of the box it saves evidence and sends you a notification. Turn on pausing once you trust it on your printer.</p>
    </section>
  );
}

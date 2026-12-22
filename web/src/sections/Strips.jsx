import { useEffect, useRef } from 'react';
import { gsap, ScrollTrigger, reduced } from '../lib/motion.js';
import { passed, caught, webp } from '../data/content.js';

const Card = ({ t }) => (
  <figure className="strip-card">
    <img src={webp(t.src)} data-inset alt={t.alt} width="960" height="600" loading="lazy" decoding="async" />
  </figure>
);

// Act 3 (ref: counter-strips). Two endless rows of real chamber frames split by a diagonal band:
// frames the model let through hang from the top, frames it flagged stand on the bottom.
// They slide past each other with scroll and lean back the faster you go.
export default function Strips() {
  const root = useRef(null);
  useEffect(() => {
    if (reduced()) return;
    const sec = root.current;
    const top = sec.querySelector('.row-top'), bot = sec.querySelector('.row-bot');
    const lean = [top, bot].map((el) => gsap.quickTo(el, 'skewX', { duration: 0.5, ease: 'power3.out' }));
    const ctx = gsap.context(() => {
      gsap.fromTo(top, { xPercent: 0 }, { xPercent: -50, ease: 'none', scrollTrigger: { trigger: sec, start: 'top bottom', end: 'bottom top', scrub: true } });
      gsap.fromTo(bot, { xPercent: -50 }, { xPercent: 0, ease: 'none', scrollTrigger: {
        trigger: sec, start: 'top bottom', end: 'bottom top', scrub: true,
        onUpdate: (self) => {
          const v = gsap.utils.clamp(-10, 10, self.getVelocity() / 260);
          lean[0](-v); lean[1](v);
        },
        onLeave: () => lean.forEach((q) => q(0)), onLeaveBack: () => lean.forEach((q) => q(0)),
      } });
    }, sec);
    return () => ctx.revert();
  }, []);

  return (
    <section className="strips" data-act="2" data-scrub ref={root} aria-labelledby="strips-h">
      <div className="strips-tilt">
        <div className="row row-top">{[...passed, ...passed].map((t, i) => <Card key={i} t={t} />)}</div>
        <div className="band">
          <h2 id="strips-h" data-reveal="left">Good prints run. Failures stop.</h2>
          <p data-reveal="right">Real Bambu chamber frames, scored by the shipped model. Top row: let through. Bottom row: spaghetti pasted in, and flagged.</p>
        </div>
        <div className="row row-bot">{[...caught, ...caught].map((t, i) => <Card key={i} t={t} />)}</div>
      </div>
    </section>
  );
}

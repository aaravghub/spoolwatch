import { useEffect, useRef } from 'react';
import { gsap, reduced } from '../lib/motion.js';
import { HA_LINK } from '../data/content.js';

// Act 9 (ref: scroll-gradient-reveal). A soft hill of blue rises from the bottom with scroll,
// and the closing line and the install button come up on it.
export default function Close() {
  const root = useRef(null);
  useEffect(() => {
    if (reduced()) return;
    const sec = root.current;
    const ctx = gsap.context(() => {
      gsap.fromTo('.hill', { yPercent: 55, scaleX: 0.7 }, { yPercent: 0, scaleX: 1, ease: 'none', scrollTrigger: { trigger: sec, start: 'top bottom', end: 'top 15%', scrub: true } });
      gsap.from('.close-in > *:not(.btn)', { y: 40, opacity: 0.5, stagger: 0.08, duration: 0.9, ease: 'power3.out', scrollTrigger: { trigger: sec, start: 'top 45%', once: true } });
    }, sec);
    return () => ctx.revert();
  }, []);
  return (
    <section className="close" data-act="8" data-scrub ref={root} aria-labelledby="close-h">
      <div className="hill" aria-hidden="true" />
      <div className="close-in">
        <h2 id="close-h">Watch every layer</h2>
        <p>Free and open source. Runs next to the Bambu Lab integration you already have.</p>
        <a className="btn light" href={HA_LINK} data-magnetic>Install for Home Assistant</a>
      </div>
      <footer className="foot">
        <div className="foot-row">
          <span>MIT code, CC BY-SA model</span>
          <nav aria-label="Footer"><a href="/docs">Docs</a><a href="https://github.com/aaravghub/spoolwatch">GitHub</a><a href="https://aaravgupta.me">Built by Aarav Gupta</a></nav>
        </div>
        <p className="credits">Chamber timelapses by Borillion and Similar-Ad-1223, from the <a href="https://huggingface.co/datasets/v2thegreat/bambu-timelapse-dataset">bambu-timelapse-dataset</a>, CC BY 4.0. Failure frames from the <a href="https://huggingface.co/datasets/DasKunststoffZentrumSKZ/Errors_Additive_Manufacturing_Plattform_Cam">SKZ Errors in Additive Manufacturing dataset</a>, CC BY-SA 4.0. The opening P1S is a Blender render made for this site. Bambu Lab is a trademark of its owner.</p>
      </footer>
    </section>
  );
}

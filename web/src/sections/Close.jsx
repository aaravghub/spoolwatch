import { useEffect, useRef } from 'react';
import { gsap, reduced, finePointer } from '../lib/motion.js';
import { HA_LINK } from '../data/content.js';

// 24 real chamber frames of one print growing, cropped round the part (site/img/eye).
const EYE = Array.from({ length: 24 }, (_, i) => `img/eye/${String(i).padStart(2, '0')}.webp`); // taste-skill-ignore: file names, not labels
const WORD = 'Spoolwatch'.split('');
const EYE_AT = 2; // the first "o", as in the hero

// Act 9 (refs: kedhareswer shutter-glyph-footer, clevision lens-wordmark). The page closes on the
// name at full width. The hero dived into a rendered printer through the first "o"; here the same
// "o" is the real chamber camera, playing one print layer by layer while it is on screen.
// The letters swell toward the pointer, as the hero's do.
export default function Close() {
  const root = useRef(null);
  useEffect(() => {
    const sec = root.current;
    const word = sec.querySelector('.foot-word');
    const img = word.querySelector('.eye img');
    const letters = [...word.querySelectorAll('.fw-l')];
    if (reduced()) return;

    const ctx = gsap.context(() => {
      gsap.from('.close-in h2, .close-side p', { y: 40, opacity: 0.5, stagger: 0.08, duration: 0.9, ease: 'power3.out', scrollTrigger: { trigger: sec, start: 'top 60%', once: true } });
    }, sec);

    // The eye plays only while it is on screen; the frames load as it comes near.
    let k = 0, timer = 0, warmed = false;
    const io = new IntersectionObserver(([e]) => {
      clearInterval(timer);
      if (!e.isIntersecting) return;
      if (!warmed) { warmed = true; EYE.forEach((src) => { new Image().src = src; }); }
      timer = setInterval(() => { k = (k + 1) % EYE.length; img.src = EYE[k]; }, 160);
    }, { rootMargin: '240px 0px' });
    io.observe(word);

    let off = () => {};
    if (finePointer()) {
      const move = (e) => letters.forEach((el) => {
        const b = el.getBoundingClientRect();
        const d = Math.hypot(b.left + b.width / 2 - e.clientX, b.top + b.height / 2 - e.clientY);
        gsap.to(el, { fontWeight: 300 + 600 * Math.exp(-((d / 240) ** 2)), duration: 0.5, ease: 'power3.out', overwrite: true });
      });
      const leave = () => gsap.to(letters, { fontWeight: 560, duration: 0.7, ease: 'power3.out', overwrite: true });
      word.addEventListener('pointermove', move);
      word.addEventListener('pointerleave', leave);
      off = () => { word.removeEventListener('pointermove', move); word.removeEventListener('pointerleave', leave); };
    }
    return () => { ctx.revert(); io.disconnect(); clearInterval(timer); off(); };
  }, []);

  return (
    <section className="close" data-act="8" data-anim ref={root} aria-labelledby="close-h">
      <div className="close-in">
        <h2 id="close-h">Watch every layer</h2>
        <div className="close-side">
          <p>Free and open source. Runs next to the Bambu Lab integration you already have.</p>
          <a className="btn light" href={HA_LINK} data-magnetic>Install for Home Assistant</a>
        </div>
      </div>
      <footer className="foot">
        <div className="foot-row">
          <span>MIT code, CC BY-SA model</span>
          <nav aria-label="Footer"><a href="/docs">Docs</a><a href="https://github.com/aaravghub/spoolwatch">GitHub</a><a href="https://aaravgupta.me">Built by Aarav Gupta</a></nav>
        </div>
        <p className="credits">Chamber timelapses by Borillion and Similar-Ad-1223, from the <a href="https://huggingface.co/datasets/v2thegreat/bambu-timelapse-dataset">bambu-timelapse-dataset</a>, CC BY 4.0. Failure frames from the <a href="https://huggingface.co/datasets/DasKunststoffZentrumSKZ/Errors_Additive_Manufacturing_Plattform_Cam">SKZ Errors in Additive Manufacturing dataset</a>, CC BY-SA 4.0. The opening P1S is a Blender render made for this site. Bambu Lab is a trademark of its owner.</p>
        <p className="foot-word" aria-hidden="true">
          {WORD.map((ch, i) => (i === EYE_AT
            ? <span className="eye" key={i}>o<span className="eye-in"><img src={EYE[0]} data-inset alt="" width="360" height="360" loading="lazy" decoding="async" /></span></span>
            : [<span className="fw-l" key={i}>{ch}</span>, i === 4 ? <span className="brk" key="brk" /> : null]))}
        </p>
      </footer>
    </section>
  );
}

import { useCallback, useEffect, useRef } from 'react';
import Lenis from 'lenis';
import { gsap, ScrollTrigger, reduced, entrances, magnetic } from './lib/motion.js';
import { Background, Nav } from './sections/Chrome.jsx';
import Hero from './sections/Hero.jsx';
import Strips from './sections/Strips.jsx';
import Spotlight from './sections/Spotlight.jsx';
import HowItWorks from './sections/HowItWorks.jsx';
import Gallery from './sections/Gallery.jsx';
import Statement from './sections/Statement.jsx';
import Install from './sections/Install.jsx';
import Close from './sections/Close.jsx';

export default function App() {
  const main = useRef(null);

  // The loader shows real progress: the opening frames of the hero film.
  const loaded = useRef(false);
  const onProgress = useCallback((f) => {
    const l = document.querySelector('[data-loader]');
    if (!l || loaded.current) return;
    l.querySelector('i').style.transform = 'scaleX(1)';
    // The page shows as soon as the first frame of the film is ready; the rest stream in behind it.
    if (f > 0) { loaded.current = true; l.classList.add('done'); setTimeout(() => l.remove(), 500); }
  }, []);

  useEffect(() => {
    const scope = main.current;
    entrances(scope);
    const offMag = magnetic(document.body);
    let lenis;
    const raf = (t) => lenis.raf(t * 1000);
    if (!reduced()) {
      lenis = new Lenis({ lerp: 0.1 });
      lenis.on('scroll', ScrollTrigger.update);
      gsap.ticker.add(raf);
      gsap.ticker.lagSmoothing(0);
      document.querySelectorAll('a[href^="#"]').forEach((a) => a.addEventListener('click', (e) => {
        const t = document.querySelector(a.getAttribute('href'));
        if (t) { e.preventDefault(); lenis.scrollTo(t, { offset: 0 }); }
      }));
    } else {
      document.documentElement.classList.add('no-motion');
    }
    document.fonts?.ready.then(() => ScrollTrigger.refresh());
    addEventListener('load', () => ScrollTrigger.refresh());
    // Loader failsafe for a slow network: the page shows after 4 s whatever the film is doing.
    const fail = setTimeout(() => onProgress(1), 4000);
    return () => { clearTimeout(fail); offMag(); if (lenis) { gsap.ticker.remove(raf); lenis.destroy(); } };
  }, [onProgress]);

  return (
    <>
      <Background />
      <Nav />
      <main id="main" ref={main}>
        <Hero onProgress={onProgress} />
        <Strips />
        <Spotlight />
        <HowItWorks />
        <Gallery />
        <Statement />
        <Install />
        <Close />
      </main>
    </>
  );
}

import { useEffect, useRef, useState } from 'react';
import { gsap, reduced, finePointer } from '../lib/motion.js';

// The page background (ref: @ibelick tailwind-css-background-snippet): black falling into a blue
// glow. It leans toward the cursor and deepens as you scroll. No particles.
export function Background() {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    if (reduced()) return;
    let tx = 50, x = 50, raf = 0;
    const tick = () => {
      x += (tx - x) * 0.05;
      const g = Math.min(1, scrollY / innerHeight);
      el.style.setProperty('--gx', `${x.toFixed(2)}%`);
      el.style.setProperty('--gd', (0.8 + 0.2 * g).toFixed(3));
      raf = requestAnimationFrame(tick);
    };
    const move = (e) => { tx = 30 + (40 * e.clientX) / innerWidth; };
    if (finePointer()) addEventListener('pointermove', move, { passive: true });
    raf = requestAnimationFrame(tick);
    return () => { cancelAnimationFrame(raf); removeEventListener('pointermove', move); };
  }, []);
  return <div className="bg" ref={ref} aria-hidden="true" />;
}

const LINKS = [['#how', 'How it works'], ['#install', 'Install'], ['/docs', 'Docs']];
const GITHUB = 'https://github.com/aaravghub/spoolwatch';

export function Nav() {
  const ref = useRef(null);
  const btn = useRef(null);
  // Phones (ref: manuarora700 resizable-navbar): the links fold into a Menu button and a panel.
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const key = (e) => { if (e.key === 'Escape') { setOpen(false); btn.current.focus(); } };
    addEventListener('keydown', key);
    return () => removeEventListener('keydown', key);
  }, [open]);
  useEffect(() => {
    const nav = ref.current;
    const bar = document.querySelector('[data-progress] i');
    let last = scrollY;
    const on = () => {
      nav.classList.toggle('scrolled', scrollY > 40);
      // Out of the way while reading down, back as soon as the reader scrolls up.
      if (Math.abs(scrollY - last) > 4) { nav.classList.toggle('away', scrollY > last && scrollY > 160); last = scrollY; }
      const max = document.documentElement.scrollHeight - innerHeight;
      bar.style.transform = `scaleX(${max > 0 ? (scrollY / max).toFixed(4) : 0})`;
    };
    on();
    addEventListener('scroll', on, { passive: true });
    return () => removeEventListener('scroll', on);
  }, []);
  const toggle = () => {
    const root = document.documentElement;
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    try { localStorage.setItem('theme', next); } catch { /* private mode: the choice lasts this visit */ }
  };
  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <div className="progress" data-progress aria-hidden="true"><i /></div>
      <header className={open ? 'nav open' : 'nav'} data-nav ref={ref}>
        <a className="wordmark" href="/">Spoolwatch</a>
        <nav aria-label="Main">
          {LINKS.map(([href, label]) => <a key={href} href={href}>{label}</a>)}
        </nav>
        <button className="theme" type="button" data-theme-toggle onClick={toggle} aria-label="Switch between dark and light theme"><span /></button>
        <a className="btn ghost small gh" href={GITHUB} data-magnetic>GitHub</a>
        <button className="btn ghost small menu-btn" type="button" ref={btn} aria-expanded={open} aria-controls="menu" onClick={() => setOpen(!open)}>{open ? 'Close' : 'Menu'}</button>
        <nav className="menu" id="menu" aria-label="Menu" hidden={!open} onClick={(e) => e.target.closest('a') && setOpen(false)}>
          {LINKS.map(([href, label]) => <a key={href} href={href}>{label}</a>)}
          <a href={GITHUB}>GitHub</a>
        </nav>
      </header>
    </>
  );
}

export { gsap };

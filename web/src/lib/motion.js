import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);
export { gsap, ScrollTrigger };

export const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
export const finePointer = () => matchMedia('(hover: hover) and (pointer: fine)').matches;
export const clamp01 = gsap.utils.clamp(0, 1);

// Entrances: every [data-reveal] in a section arrives from its own side
// (data-reveal="left" | "right" | "up"), staggered, once, as the section enters.
export function entrances(scope) {
  if (reduced()) return;
  scope.querySelectorAll(':scope > [data-act], :scope [data-act]').forEach((section) => {
    const items = section.querySelectorAll('[data-reveal]');
    if (!items.length) return;
    const tl = gsap.timeline({ scrollTrigger: { trigger: section, start: 'top 78%', once: true } });
    items.forEach((el, i) => {
      const d = el.dataset.reveal;
      tl.from(el, {
        opacity: 0.5, // never fully hidden: content stays readable if a reveal never fires
        x: d === 'left' ? 24 : d === 'right' ? -24 : 0, // left items slide in from inside the margin
        y: d === 'up' ? 28 : 0,
        rotate: d === 'tilt' ? -4 : 0,
        duration: 0.7, ease: 'power3.out',
      }, i * 0.075);
    });
  });
}

// Magnetic buttons: they lean up to 8px toward the pointer.
export function magnetic(scope) {
  if (!finePointer() || reduced()) return () => {};
  const offs = [];
  scope.querySelectorAll('[data-magnetic]').forEach((el) => {
    const x = gsap.quickTo(el, 'x', { duration: 0.4, ease: 'power3.out' });
    const y = gsap.quickTo(el, 'y', { duration: 0.4, ease: 'power3.out' });
    const move = (e) => {
      const r = el.getBoundingClientRect();
      x(((e.clientX - r.left) / r.width - 0.5) * 16);
      y(((e.clientY - r.top) / r.height - 0.5) * 12);
    };
    const leave = () => { x(0); y(0); };
    el.addEventListener('pointermove', move);
    el.addEventListener('pointerleave', leave);
    offs.push(() => { el.removeEventListener('pointermove', move); el.removeEventListener('pointerleave', leave); });
  });
  return () => offs.forEach((f) => f());
}

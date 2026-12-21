import { useEffect, useRef, useState } from 'react';
import { gsap, reduced } from '../lib/motion.js';
import { installs, faq, HA_LINK } from '../data/content.js';

// Act 8. Install tabs slide sideways between the three ways in; the honest questions sit beside them.
export default function Install() {
  const [tab, setTab] = useState(0);
  const [copied, setCopied] = useState(false);
  const prev = useRef(0);
  const panel = useRef(null);

  useEffect(() => {
    if (prev.current === tab || reduced()) { prev.current = tab; return; }
    gsap.fromTo(panel.current, { x: tab > prev.current ? 60 : -60, autoAlpha: 0 }, { x: 0, autoAlpha: 1, duration: 0.45, ease: 'power3.out' });
    prev.current = tab;
  }, [tab]);

  const onKey = (e) => {
    const n = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
    if (!n) return;
    const next = (tab + n + installs.length) % installs.length;
    setTab(next);
    e.currentTarget.parentElement.children[next].focus();
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(installs[tab].code); setCopied(true); setTimeout(() => setCopied(false), 1600); } catch { /* clipboard blocked: the text stays selectable */ }
  };
  const it = installs[tab];

  return (
    <section id="install" className="install" data-act="7" data-anim aria-labelledby="install-h">
      <div className="inst-main">
        <h2 id="install-h">Install</h2>
        <p>One detector, three ways to run it. Pick the box that is already on at home.</p>
        <div className="tabs" role="tablist" aria-label="Ways to install">
          {installs.map((x, i) => (
            <button key={x.id} role="tab" type="button" id={`tab-${x.id}`} aria-selected={i === tab} aria-controls="inst-panel"
              tabIndex={i === tab ? 0 : -1} onClick={() => setTab(i)} onKeyDown={onKey}>{x.name}</button>
          ))}
        </div>
        <div className="inst-panel" id="inst-panel" role="tabpanel" aria-labelledby={`tab-${it.id}`} ref={panel}>
          <p>{it.lead}</p>
          <pre><code>{it.code}</code></pre>
          <div className="inst-actions">
            {it.id === 'ha' && <a className="btn" href={HA_LINK} data-magnetic>Add to Home Assistant</a>}
            <button className="btn ghost" type="button" onClick={copy} data-magnetic>{copied ? 'Copied' : 'Copy'}</button>
          </div>
        </div>
      </div>
      <div className="faq">
        <h2>Honest limits</h2>
        {faq.map(([q, a], i) => (
          <details key={q} open={i === 0}>
            <summary>{q}</summary>
            <p>{a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}

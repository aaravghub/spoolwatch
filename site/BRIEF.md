# Spoolwatch: brief

Answers come from the user's own words in the conversation. Where they handed the call to me
and then approved it ("Yes, run with it"), the answer is marked *(proposal, approved)*.

- Q: What is the product?
  A: A failure detector for Bambu Lab 3D printers that needs no extra computer. It watches the
  printer's own camera, compares it with the G-code ("so it knows what it is supposed to look like"),
  and pauses the print when it goes off track. It ships a trained model, a camera calibration tool
  and Home Assistant / Docker / Python installs.
- Q: Who is it for?
  A: All Bambu printer owners ("this will be used for all bambu printers"), as a public open-source
  project *(proposal, approved)*.
- Q: What should a visitor do?
  A: Install it and use it: "make it easy to install and use and give multiple options". So the page
  leads to the install options and the docs.
- Q: What must appear on the page?
  A: A landing page "where there are docs for how to use", several install options, and proof that
  "it should work" (we test it).
- Q: Feeling in the first 3 seconds?
  A: A real printer chamber, watched: the spaghetti appears, the machine catches it, the print stops.
  Calm confidence, not alarm *(proposal, approved)*.
- Q: Hero subject the scroll transforms?
  A: A real Bambu chamber-camera timelapse (CC BY 4.0, bambu-timelapse-dataset) scrubbed by scroll,
  with the G-code footprint drawn over it and a PAUSED stamp *(proposal, approved)*.
- Q: Motion taste?
  A: "Cinematic design skill", so movement in every direction across the acts; the user asked for
  this skill by name.
- Q: Brand constraints?
  A: None given. Name: Spoolwatch *(proposal, approved)*. Not "Bambu" in the name, so it never reads as
  an official Bambu Lab product.
- Q: Facts and numbers we can confirm?
  A: Only measured ones: the model's held-out test results (metrics.json), the self-test results,
  the dataset sizes and licences. No invented stats.
- Q: Outcomes?
  A: What it catches (spaghetti, detached part / air printing), on which printers, and the
  measured recall and false-alarm rate on held-out data.
- Q: Assets?
  A: No own photos. Use the CC BY Bambu timelapse footage (credited) and real 3D-printing photography
  from Unsplash.
- Q: Anti-goals?
  A: Over-promising (blob detection is not trained: no open data), hiding the Developer Mode trade-off,
  any look of being Bambu Lab's own product, fake numbers.

## Approaches offered
1. One landing page with docs as a second page (picked): cinematic story page, then `docs.html`
   with the step-by-step install for each route.
2. Docs inside the landing page as long sections: simpler, but buries the story.
3. A docs-site generator (MkDocs): good for docs, breaks the cinematic page.

Picked: 1.

Footer credit: the site carries a visible "Built by Aarav Gupta" link to https://aaravgupta.me.

Approved: 2026-12-20 "Yes, run with it"

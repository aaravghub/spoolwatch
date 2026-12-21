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


## Revision 3 interview (2026-12-21)
- Q: Background?
  A: The 21st.dev @ibelick black-to-colour radial glow, recoloured blue. Glow only: it leans toward the cursor and deepens on scroll. No particles.
- Q: Feeling in the first 3 seconds?
  A: Both a high-end pro tool (calm, precise, expensive, like Apple or Linear) and wild and cinematic (big motion).
- Q: Own footage of the user's printers?
  A: No. Use what exists: the online Bambu timelapse and the pasted-spaghetti frames.
- Q: What would make it a failure even if it works?
  A: Looking like a template, and cheap graphics (hand-drawn outlines, fake renders, mismatched styles).
- Q: Stack and theme?
  A: React. Dark by default.
- Q: References?
  A: The Revision 3 references in INSPIRATION.md: "those new ones are really nice, it better look like that".
- Q: Sections?
  A: Everything, but built with the Revision 3 21st.dev references. Remove the try-it calibration ("it looked so bad").
- Q: Hero?
  A: Blender P1S + portal: start on the rendered P1S, then dive through the "o" of the wordmark into the real chamber.
- Q: Motion?
  A: Zoom/depth, sideways/diagonal, rotate/3D and cursor-driven: all four.
- Q: Main action?
  A: Install for Home Assistant.

### Approach picked (Revision 3)
Vite + React + GSAP/ScrollTrigger + Lenis, static build deployed to the same Worker. Dark by default.
Acts: 1 wordmark portal over the P1S film (pressure-type letters) -> 2 chamber film with two lines -> 3 spotlight reveal (cursor shows the G-code footprint and change mask) -> 4 nozzle travels a toolpath, lighting four steps -> 5 helix of flagged frames -> 6 install + FAQ -> 7 blue hill close with the install button.
- Q: Which references go in?
  A: "dont forget all of the stuff you found on 21st like the helix the takeoff i want everything you found here". All Revision 3 references, including counter-strips, scroll-fill-headline and smear-carousel.

Approved: 2026-12-21 "dont forget all of the stuff you found on 21st like the helix the takeoff i want everything you found here" (approval of the Revision 3 frames, with every reference in)

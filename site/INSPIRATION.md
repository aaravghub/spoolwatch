# Inspiration

Facts on the page come only from this project: model/metrics.json, the self-test output and the
dataset licences. There is no prior business site to fetch.

- https://21st.dev/@systra-tools/components/stone-house-scroll-hero
  Take: a scroll-scrubbed film as the hero. Ours is a real Bambu chamber timelapse (CC BY 4.0)
  that plays forward as you scroll, while the type sits in a quiet zone beside the film.
- https://21st.dev/@deliverwebsite/components/xraylenshero
  Take: a lens that follows the cursor and reveals a second, truer layer. Ours shows what the
  detector sees under the lens: the G-code footprint and the changed-pixel mask over the camera frame.
- https://21st.dev/@arunachalam/components/scroll-expansion-hero
  Take: media that grows from an inset card to full bleed on scroll. We use it for the moment the
  pause triggers: the evidence frame expands to fill the screen.
- https://21st.dev/@osmosupply/components/parallax-scrolling
  Take: layered photos that move at different depths. We use it for the "every Bambu printer" act,
  with real printing photos on separate depth layers.
- https://www.apple.com/airpods-pro/
  Take: a pinned product scene where one subject changes state across a long scroll, with short
  copy that swaps per state. That rhythm drives the "how it sees" act: camera, then G-code, then mask.

## Revision 1 - "the background makes the site ugly, bland, empty"

- https://21st.dev/@meerbahadin10/components/glass-fold
  Take: broad translucent folds with lit creases and fine grain, moving very slowly behind everything. Here the folds are read as stacked print layers and drawn in the photo colours (bone #f6f3ea, sage #b4c5ba, slate #263939, taupe #83867a), low contrast in light, deep slate in dark. One WebGL background for the whole page, not tied to cursor or scroll speed.
- https://21st.dev/@reacthive/components/infinite-gallery
  Take: an endless field of frames you drag, throw or scroll in any direction, leaning away at the edges, a click opens one full size. Act 3 becomes this field: every held-out frame the model scored (real SKZ failures, the good dark Bambu print it doubted), each with its real score; flagged frames carry the alert stamp. Replaces the two thin pinned rows.
- https://21st.dev/@reacthive/components/infinite-gallery (same reference, second use)
  Take: the lean-at-the-edges curvature, reused lightly on the hero frame's tilt so the two acts feel like one camera.

## Revision 2 - "the site is still ugly ... so boring and sucky ... didnt follow the skill"

- https://21st.dev/@minhxthanh/components/sticky-scroll-cards-section
  Take: full-height cards that stick and stack as you scroll. First pass for act 2; replaced by the stone-house residence stage below, which does the same job with one frame and a lit index.
- https://21st.dev/@aloksivastava1025/components/cue-split-panel-image-synced-faq-features
  Take: accordion on the left, an image on the right that crossfades and un-blurs to match the open question. Act 6: each limit gets its own Bambu chamber frame (the 0.95 false alarm, the dim chamber, the pasted spaghetti at 0.97).
- 21st.dev orbit-cards-hero (sent by the user)
  Take: a tilted ring of curved glass panels orbiting the subject, built from thin strips on a cylinder; panels on the far side go flat grey. Act 1: the ring orbits the chamber camera frame, carrying real Bambu frames and small glass cards with their real scores. Fades out before the frame opens to full screen.
- https://21st.dev/@systra-tools/components/stone-house-scroll-hero (sent by the user, second use)
  Take 1: the residence stage: one frame that holds while four stills rise over each other (picture held back inside, the one underneath steps up and darkens) beside an index of names where the one in frame is lit. Act 2: the four looks become this stage.
  Take 2: type placed in film coordinates, rising out of masks in the slow zones of the scrub, with a darkening of the whole picture only while a line has to hold. Act 1: two lines over the full-screen chamber film.

## Revision 3 - "most of the things on the site dont look good and are cheap ... red hot outliners ... nothing with the cursor ... make dark default ... use react"

Rebuild in React (Vite), dark by default. Every reference below was opened on 21st.dev and its live preview viewed.

- https://21st.dev/@reacthive/components/sticky-portal-reveal
  Take: the wordmark is the hero. The chamber camera footage shows through the counter of the "o" in Spoolwatch (the spool), and scrolling dives into that "o" until the chamber fills the screen. This replaces the framed box with a ring of cards.
- https://21st.dev/@deliverwebsite/components/pressure-type-hero
  Take: the wordmark's letters swell in weight as the cursor passes (variable font, spring-smoothed); with no cursor, a slow wave rolls through it.
- https://21st.dev/@systra-tools/components/spotlight-reveal-hero
  Take: the cursor is a soft radial spotlight over a camera frame. Under it you see what Spoolwatch sees (the G-code footprint and the change mask). This replaces the red OpenCV outlines with one designed overlay language, and it is the page's live thing.
- https://21st.dev/@systra-tools/components/taxiing-jet-steps
  Take: how-it-works as one object travelling a path. The nozzle follows a real toolpath line drawn from G-code; each step lights as the nozzle reaches it.
- https://21st.dev/@cycloto/components/helix-scroll-gallery
  Take: the flagged frames on a scroll-turned helix of curved cards, replacing the flat drag field.
- https://21st.dev/@cycloto/components/scroll-gradient-reveal
  Take: the close. A soft hill of blue rises from the bottom, with grain, and the install call to action fades in on it.

### Revision 3 - also in (user: "i want everything you found here")
- https://21st.dev/@systra-tools/components/taxiing-jet-steps (the takeoff)
  Take: at the end of the path the nozzle lifts off. It Z-hops up, the finished layer drops one step, and the next layer starts, so the section ends on a takeoff.
- https://21st.dev/@reacthive/components/counter-strips
  Take: two endless rows of real chamber frames, split by a diagonal band. Good prints hang from the top and failures stand on the bottom. They slide past each other as you scroll and lean with speed.
- https://21st.dev/@sajad/components/scroll-fill-headline
  Take: a two-line statement whose words fill from pale to ink as you scroll, placed between the gallery and install.
- https://21st.dev/@reacthive/components/smear-carousel
  Take: on phones the helix becomes a row of flagged frames whose edges smear into streaks with speed.
- https://21st.dev/@ibelick/components/tailwind-css-background-snippet
  Take: the page background. A black-to-blue radial glow that leans toward the cursor and deepens on scroll. No particles (the user removed them).

## Revision 4 - "a lot of space is unused and most of the things look the same"

What is wrong now: every act is the same frame (heading left, small grey text, one object floating
right, black-to-blue glow), the top third of most screens is empty, and body text is about 14px.

- https://21st.dev/@themeocean/components/interactive-tech-stack-bento-grid-with-hover-effects
  Take: panels that each hold one live number or bar chart, packed edge to edge. "How it works"
  becomes a grid of live panels (the G-code layer, this layer's camera frame, the strike meter, the
  event log) that light up with each step, instead of one gear floating in black.
- https://21st.dev/@kedhareswer/components/ink-orbit-features
  Take: a live diagram with a dot travelling along connectors between nodes. The dry-run act gets
  the real path (chamber camera, Spoolwatch, Home Assistant, the printer) drawn across the full
  width, with the last hop reading "would pause" until you switch it on.
- https://21st.dev/@kinfe123/components/bento
  Take: cells that run their picture to the cell edge with the caption inside. The spotlight frame
  and the gallery stats stop floating: pictures fill their cells, numbers sit at heading size.

## Revision 5 - jury round 1: "hovers only change colour", "no page transition", "the phone loses the nav"
- https://21st.dev/community/components/vaib215/flow-hover-button
  Take: on hover a second fill floods across the button from the left, so every button changes shape-wise, not only in colour.
- https://21st.dev/community/components/jahed/limelight-nav
  Take: a lit bar drops over the link under the pointer; the same bar underlines the wordmark.
- https://21st.dev/community/components/s/page-transition (su2491251 page-transition)
  Take: pages hand over with a crossfade while the wordmark holds still (native cross-document view transition, wordmark as the shared element).
- https://21st.dev/@hyperiux/components/block-transition
  Take: rows of blocks close over the page and part on the next one; here six blue bands close bottom-up like printed layers.

## Revision 6 - "do everything possible to make sure everything is perfect"
Jury round 5 left: a generic centred closing call on a glow, an empty band under the helix, thin
code blocks and a contents list that lost its place on the docs, and a phone nav that hid links.
- https://21st.dev/@kedhareswer/components/shutter-glyph-footer
  Take: the name runs edge to edge at the foot of the page and one glyph is a camera that watches.
  Here the first "o" of the footer wordmark plays the real chamber camera, one print growing layer
  by layer, answering the hero, where the same "o" held the rendered printer.
- https://21st.dev/@clevision/components/lens-wordmark
  Take: the giant footer wordmark sits on the bottom edge of the page (kept whole here, so the "p"
  keeps its tail), and the letters near the pointer swell, as the hero's letters do.
- https://21st.dev/@vilqor/components/wordmark-footer
  Take: a short row of links and credits sits above the big name, so the name is the last thing.
- https://21st.dev/@manuarora700/components/resizable-navbar
  Take: on a phone the links fold into a Menu button that opens a panel with every link (How it
  works, Install, Docs, GitHub); a link, Escape or the button closes it.
- https://21st.dev/@abushaidislam7/components/flight-path-toc
  Take: the contents list marks the section you are reading from your place on the page, so a jump
  from a link lands on the right entry; the entry is marked by weight and an underline, no side bar.
- https://21st.dev/@manuarora700/components/code-block
  Take: code sits on its own visible surface with room around it, and wraps on a phone instead of
  running off the edge.

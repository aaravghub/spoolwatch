# STORY - Spoolwatch

Thread: one real Bambu chamber camera view, which the page turns from a picture you glance at into a print the software understands: the frame, then the G-code footprint on it, then the change mask, then the PAUSED stamp.
Audience: Bambu Lab owners (P1S/P1P, X1, P2S, H2D, A1) who have come back to a bird's nest, and Home Assistant users looking for local failure detection with no cloud and no extra computer.
Promise: Spoolwatch watches your printer's own camera, knows from the G-code what each layer should look like, and pauses the print when it drifts.
Palette: bg #f3f2ec / #0d100f, text #0d100f / #f3f2ec, accent #2b66d0 / #5a9bfc, alert #c8312f (detector output only)
Type: League Spartan 700 / Figtree 400-600

## Act 0 - Loader
Beat: anticipation, a camera warming up
Visual: the wordmark, and a counter of chamber frames decoded (0-120) as a thin filled bar
Motion: loader
Copy: Spoolwatch

## Act 1 - Hook (hero)
Beat: "that's my printer": the familiar chamber view in the first second
Visual: the name split by the frame: "Spool" flush left, "watch" flush right, with a real P1-series chamber timelapse between them. As you scroll, the print grows layer by layer, and the frame opens from 34vw to the full screen.
Motion: scroll-scrubbed image sequence plus a dolly zoom of the frame; the frame leans slightly toward the cursor
Copy: Spoolwatch / Open-source failure detection for Bambu Lab printers. It watches the chamber camera, checks each layer against your G-code, and pauses the print when it drifts. / Install for Home Assistant

## Act 2 - How it sees
Beat: understanding, "oh, it actually knows what the print should look like"
Visual: a 50/50 split. On the left is the stage clause; on the right is the detector's own panel at true size, with a range slider of four stops: Camera, G-code, Change, Verdict. Each stop swaps the panel to the real output of that stage.
Motion: a scan-line wipe reveals each stage's layer over the last; the clause changes with a masked word reveal
Copy: Four looks at every frame / The camera frame / the layer the G-code says is printing / what changed since the bed was empty / anything outside the footprint is a strike; three strikes pause the print.

## Act 3 - What it catches
Beat: proof, and its honest limit
Visual: two rows travel in opposite directions while pinned. Top: real spaghetti from the held-out SKZ test set, each with the shipped model's score; the first carries the PAUSED stamp. Bottom: a good Bambu print with dark draped shapes that the model never saw, with its real scores, some high. Below it is the held-out test table.
Motion: two opposing horizontal tracks driven by vertical scroll (diagonal read)
Copy: What the model flags / real scores per frame from the shipped model / why the classifier only warns on CoreXY printers / the test table (from metrics.json)

## Act 4 - Install it your way
Beat: relief, "I can run this"
Visual: three install cards on a shallow 3D arc (Home Assistant add-on, docker run, plain Python), each holding its real command
Motion: the arc rotates with scroll; the cards tilt toward the cursor; copy buttons give press feedback
Copy: Three ways in / Home Assistant add-on / Docker / Python

## Act 5 - Calibrate in five minutes
Beat: confidence, the live thing
Visual: a real chamber frame. Move the pointer, or drag on a phone, and a lens shows the calibrated view through it: the bed grid and the footprint projected onto the photo. Next to it are the three calibrate commands.
Motion: a cursor-driven reveal lens (mouse); grid lines draw in once
Copy: Calibrate in five minutes / snap, click four bed corners at two heights, check the grid

## Act 6 - What it can't do (FAQ)
Beat: trust through honesty
Visual: a sticky heading on the left, and filled accordion tiles on the right: bed-slingers, lighting, LAN-only mode, the classifier's limits, privacy
Motion: tiles enter with a clip reveal, staggered
Copy: Honest limits / six to eight real questions with answers

## Act 7 - Close (CTA)
Beat: decision
Visual: the hero frame returns, now holding the PAUSED stamp, and pulls back into the closing sentence: "Put Spoolwatch on my [printer select] - Install". The footer line carries the credit.
Motion: the frame zooms back out; the sentence reveals word by word with scroll
Copy: Put Spoolwatch on my [P1S] / Install / Open source (MIT code, CC BY-SA model). Not affiliated with Bambu Lab.

## Facts used (source page for each)
- P1-series camera stream over TLS on port 6000; X1/P2S/H2 over RTSPS on 322 - p1s_guard/bambu.py (verified in this project)
- Pause over local MQTT needs LAN Only and Developer Mode on recent firmware - docs.html, from Bambu Lab wiki research earlier in this session
- Model test numbers - p1s_guard/model/metrics.json (from this project's own held-out test sets)
- Hero timelapse and failure clip: public Bambu timelapse dataset, CC BY 4.0 (credited in the footer)

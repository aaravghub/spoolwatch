# Spoolwatch design system

## Where each part comes from

- **Direction and palette roles:** `design-taste-frontend` draw, direction "The product performs" (seed 546165840, 2026-12-21). It dealt the "Night and cornflower" palette, the League Spartan / Figtree type system and the section blueprints. Live product fragments carry the page; the hero frame shows the real chamber timelapse.
- **Type scale and spacing rhythm:** `impeccable` (typeset and layout). The pair is the dealt one, with a fluid `clamp()` scale of five steps and a 4px-based spacing scale.
- **Background:** sampled from the real photos (`img/*.jpg`) and the chamber timelapse frames (`seq/hero`, `seq/fail`), quantised to 10 colours with PIL.

## Photo colours (quantised, most to least common)

`#010200` `#181a19` `#83867a` `#605046` `#263939` `#0d100f` `#f6f3ea` `#b4c5ba` `#040a0c` `#331c1e`

The chamber is near-black with grey-green steel and warm white light. The dark theme uses the chamber blacks and greens. The light theme uses the warm white of the LED light and the pale sage of the steel. The cornflower accent from the dealt palette stays because none of the photos are blue, so it reads as the tool rather than the room.

## Tokens

| Role | Light (default) | Dark | Source |
|---|---|---|---|
| `--bg` | `#f3f2ec` | `#0d100f` | photo `#f6f3ea` / `#0d100f` |
| `--surface` | `#e4e8e1` | `#181a19` | photo `#b4c5ba` tint / `#181a19` |
| `--surface-2` | `#d6dcd4` | `#263939` | photo `#b4c5ba` / `#263939` |
| `--text` | `#0d100f` | `#f3f2ec` | photo |
| `--muted` | `#4b524d` | `#a9b0a7` | photo `#605046`/`#83867a` adjusted for 4.5:1 |
| `--line` | `#c3cac1` | `#2b3331` | `data-ui` fragments only |
| `--accent` | `#2b66d0` | `#5a9bfc` | dealt cornflower, darkened for light ground |
| `--accent-ink` | `#ffffff` | `#0d100f` | |
| `--alert` | `#c8312f` | `#ff5a52` | PAUSED stamp and failure marks inside `data-ui` only |

The accent marks the primary action, the theme toggle state and the G-code footprint overlay. `--alert` appears only on the detector's own output (the PAUSED stamp and the off-footprint blob outline).

## Type

- Display: **League Spartan 700**, tracking -0.04em, leading 0.88, sentence case.
- Text: **Figtree 400 / 600**, leading 1.5. On the dark theme, body leading is 1.55 with +0.005em tracking.
- Code: system monospace, only inside `<pre>`/`<code>` (install commands).

| Step | Value | 390px | 1440px |
|---|---|---|---|
| `--step-small` | `clamp(0.8125rem, 0.79rem + 0.1vw, 0.875rem)` | 13px | 14px |
| `--step-body` | `clamp(1.0625rem, 1rem + 0.25vw, 1.1875rem)` | 17px | 19px |
| `--step-lead` | `clamp(1.25rem, 1.1rem + 0.7vw, 1.625rem)` | 20px | 26px |
| `--step-head` | `clamp(2.25rem, 1.2rem + 4.2vw, 5rem)` | 36px | 80px |
| `--step-display` | `clamp(3.75rem, 0.5rem + 10vw, 11rem)` | 60px | 152px (10.5vw) |

Five steps, no more. Headline-to-body ratio at 1440 is 8:1. Body measure is 60ch maximum. Headings use `text-wrap: balance`, and body text uses `text-wrap: pretty`.

## Space

4px base. Tokens: `--s-1` 4, `--s-2` 8, `--s-3` 12, `--s-4` 16, `--s-5` 24, `--s-6` 32, `--s-7` 48, `--s-8` 72, `--s-9` 120.

- Page margin: `--margin: clamp(16px, 2.2vw, 32px)`, the same on both sides everywhere.
- Section gap: `--section: clamp(7.5rem, 5rem + 8vw, 15rem)` (120px on phones, 240px at 1440px).
- Grid: 12 columns, gutter `--s-5`.
- Radius: one value, `4px`, on frames, tiles and fragments. Buttons are square-cornered and share that 4px radius.

## Components

- Button: flat `--accent` fill, `--accent-ink` label, 4px radius, Figtree 600 at `--step-small`/`--step-body`. On hover it moves up 2px and darkens; on press it scales to 0.98.
- Nav: wordmark, three links (How it works, Install, Docs), theme toggle, and a GitHub action. It is compact and frosted while floating, and collapses to a small bar on scroll.
- Fragments (`data-ui`): the detector's own panels, drawn on `--surface` with `--line` borders inside them, Figtree at true interface size (13-15px).

## Revision 1 (background and contrast)
- Page background: one fixed WebGL layer of slow folded panes (ref: 21st.dev glass-fold) in the photo colours. Light: bg #f3f2ec, pane #d5ded3, crease #fffefa. Dark: bg #0d100f, pane #1b2a29, crease #2e4241. Time-driven only, about 0.25 grey levels per second, static grain.
- Light accent darkened #2b66d0 to #2559bd and alert #c8312f to #b02a27, so text in them keeps 4.5:1 against the darkest pane, measured on screenshots of the background alone.

## Revision 3 (React rebuild, dark by default)

Source of truth: `web/src/styles.css`. The palette comes from `design-taste-frontend` (one ground, one ink, one accent), recoloured to the user's black and blue. The type and spacing scales come from `impeccable` (typeset, layout).

- Dark (default): bg #000, surface #0b1120, surface-2 #131d36, text #eef2ff, muted #a9b6d8, accent #3b82f6, band #2563eb, heat #f5a524.
- Light: bg #f4f6fb, surface #e4e9f4, surface-2 #d6deee, text #070b16, muted #3f4a6e, accent #1d4ed8, heat #b45309.
- Background: the 21st.dev @ibelick radial glow, from black at the top into blue (37 99 235) with a sky lift (56 189 248). It follows the cursor and deepens on scroll. There are no particles (removed at the user's request).
- Type: League Spartan variable 100-900 (display; the wordmark's weight follows the cursor) and Figtree 400/600 (text).
- Type scale: step-0 clamp(1rem, .96rem + .2vw, 1.125rem); step-1 clamp(1.15rem, 1.05rem + .45vw, 1.4rem); step-3 clamp(1.9rem, 1.4rem + 1.8vw, 2.9rem); step-5 clamp(2.75rem, 1.4rem + 5vw, 6rem); wordmark clamp(5rem, 20.5vw, 24rem).
- Spacing: margin clamp(16px, 2.4vw, 36px); section gap clamp(120px, 14vw, 220px).
- Photo colours: these are the chamber frames' own blacks, greys and the blue of the printed parts. The page sets the frames on black and blue, so nothing looks pasted on.

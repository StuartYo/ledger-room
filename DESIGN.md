# Ledger Room design system

The web app (`web/static/`) is a work tool, not a landing page: a bookkeeper at a firm decides on held vouchers at a
desk, on a laptop (1366 or 1440 wide) or an office monitor (1920). Everything here serves one job: read the evidence,
press one of four keys, export a filing file that stands up to an audit. The tokens live in `web/static/style.css`
(`:root`); this file says what they are and why.

## Starting points

| Borrowed from | What we took | What we left |
|---|---|---|
| Linear (`design-md-library/linear.app`) | Dense tables with hairline rules, one quiet accent, 4 px spacing grid, small radius scale, keyboard first | The near-black canvas and lavender accent (a bookkeeper works in daylight on paper) |
| Stripe (`design-md-library/stripe`) | Money shown with tabular figures, right aligned, with the unit (`NT$`); one strong primary action per screen | The gradient mesh and thin display weights (marketing only) |

## Typefaces

| Role | Face | Why | Licence |
|---|---|---|---|
| Text, headings, numbers in tables | **Work Sans** 400 / 700 | A grotesk with its own voice (open apertures, plain geometric caps) that stays readable at 12 to 14 px, has tabular figures (`tnum`) and a slashed-zero option (`zero`). It is not one of the stock faces that machine-made screens fall back to (Inter, Geist, Roboto, system UI). | SIL OFL 1.1, `web/static/fonts/OFL-WorkSans.txt` |
| Invoice numbers, tax IDs, file names, codes | **IBM Plex Mono** 400 / 700 | Codes are compared character by character against the paper; a mono face with distinct `0 O 1 l` makes that easy. | SIL OFL 1.1, `web/static/fonts/OFL-IBMPlexMono.txt` |
| Chinese | Microsoft JhengHei UI / JhengHei, then Noto Sans TC | Already on the firm's Windows machines; no 10 MB download. | System font |

The font files are in the repository and served by the app itself: the box runs offline and makes no outside request.
Only weights 400 and 700 are bundled; CSS weights 500 and 600 resolve to them. IBM Plex Sans or Public Sans were the
first candidates for text, but neither is on this offline machine; swapping is two `@font-face` lines and `--sans`.

## Type scale

Four layers, each a clear step from the next. Line height 1.45 for body text, 1.2 for titles.

| Token | Size / weight | Used for |
|---|---|---|
| `--fs-title` | 26 px / 700, tracking -0.02em | Page title: "35 vouchers are waiting for you", "Export done" |
| `--fs-section` | 16 px / 700 (the review panel's voucher name: 18 px) | Card and panel headings: Clients, Before you export, Files |
| `--fs-body` | 14 px / 400 | Table cells, read field values, buttons, list rows |
| `--fs-meta` | 13 px / 400 | One-line explanations under a title, the lede, hints |
| `--fs-label` | 12 px / 500, colour `--muted`, tracking +0.01em | Column headings, field names, legends, small counts |

Big numbers (the before and after counts, legend counts) are 20 to 30 px / 700. Numbers in tables use tabular
figures and are right aligned with the `NT$` unit; codes use IBM Plex Mono at 12.5 px.

## Colour

One accent, the rest ink and greys. Colour always has a job; nothing is coloured for decoration.

| Token | Value | Job |
|---|---|---|
| `--text` | `#0b0d10` | Ink: titles, values, the primary button |
| `--text-2` | `#3a4048` | Secondary text |
| `--muted` / `--faint` | `#5f6670` / `#8b929c` | Labels, meta, hints |
| `--ground` / `--surface` / `--raised` | `#f2f4f7` / `#ffffff` / `#eceff3` | Page, cards, ghost buttons and chips |
| `--border` / `--rule` | `#e3e6ea` / `#eef0f3` | Card edges, table rules |
| `--hue` (accent) | `#1d5fbf` (soft `#e8f0fb`, ink `#174d9c`) | What waits for a person: must decide, the "need you" count, demo mode |
| `--amber` | `#a15c07` | A value read only once (needs the paper) |
| `--pos` / `--neg` | `#2e7d32` / `#b3261e` | Log verified, done / log broken |

The primary action is ink (`--accent`), not the accent blue, so the blue keeps meaning "this needs you".

## Shape and space

- Radius: 4 px (chips, keys, tags), 6 px (buttons, inputs, `--r-ctl`), 8 px (cards, `--r-card`). Dialogs 10 px.
- Spacing on a 4 px grid: 4, 8, 12, 16 (`--gap`), 24 (`--pad`, card padding), 32 (page side padding).
- Depth by surface and hairline, not shadow. Shadows only on things that float: popovers, dialogs, the toast.

## Layout rules

- Frame: icon rail (56 px), top bar (52 px), canvas, key bar (36 px). The page itself never scrolls on a desktop;
  tables and panels scroll inside.
- Overview: one line saying what the product is, the title, then a before and after pair (everything checked, then
  how many need a person; both numbers come from the run), the strip of one cell per voucher, the queue table and
  the side column.
- Review: list, voucher image, decision panel. At 1366 and 1440 the list folds to 112 px and still names each
  voucher (client code, last four digits, amount); the four decision keys sit in one row; a second reason and the
  "check the paper" hint fold to one line. At least seven read fields stay in view at 1366 x 768.
- The end of the flow is a result screen: files, counts, the file's lines, next steps.
- Checked at 1366 x 768, 1440 x 900 and 1920 x 945, in Chinese and English.

## Do and do not

- Do: one primary button per screen with a concrete label ("Start deciding", "Build the demo export").
- Do: show the evidence (field, crop, law, hash chain) next to the decision it supports.
- Do: label synthetic data and demo mode in words, on screen.
- Do not: marketing layouts (centred hero, scroll story, three icon cards), gradients, glow, glass, emoji icons.
- Do not: colour a whole row or card edge to signal state; use the dot, the tag or the text.

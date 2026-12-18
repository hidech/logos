# Logos — Design

> Logos analyzes debate videos (Christianity versus atheism, agnosticism, Judaism, Gnosticism…) so you can
> learn to debate: arguments, possible fallacies, tactics, whether questions were answered, and **measured**
> non-verbal signals. It runs on your machine, and the AI is swappable.
> This document explains **why** the design looks the way it does. The values live in `tokens.css`.
>
> Spanish translation: [DESIGN-es.md](DESIGN-es.md).

Contents: 1 Concept · 2 References · 3 UX laws applied · 4 Typography · 5 Color ·
6 Accessibility (measured contrast) · 7 Keyboard shortcuts · 8 Honesty in the interface · 9 Files

---

## 1. Concept: "the reading room"

**Analogy:** Logos is a reading room with a film editing desk. The video is the primary source; the
transcript is the annotated text; the analysis cards are a scholar's **margin notes**. A good academic
commentary never confuses what the text says with what the commentator thinks, and Logos never confuses
what is **measured** with what the **model interprets**.

- **Mood:** sober, editorial, nocturnal. Warm graphite (not the bluish black of a typical "AI app"),
  bone-colored ink, library paper in the light theme. No crosses, stained glass, parchment or church gold:
  the intended user is Christian, but the product has to be fair to an atheist or a Jewish user who opens it.
- **The nod to "Logos"** lives in the typography, not the iconography. Headings and quotes are set in
  **Newsreader** (a long-form text serif with an optical-size axis) and the interface in **Inter**. The mark
  is an **italic λ**: the initial of *λόγος* (word, reason), with no religious symbol at all.
- **Model observations look like marginalia:** italic serif, sepia, dotted border. Measured data looks like
  a table: sans, full-strength ink, solid border, unit always visible.
- **One "loud" color per screen:** the primary action is light ink on graphite (the way Linear and Vercel
  use white), not a brand color. Color is reserved for **information**: speakers and markers.

## 2. References (only pages that were actually opened)

| Reference | What the source says (opened on 2026-12-14) | What Logos took from it |
|---|---|---|
| Claap · Speaker insights — https://help.claap.io/en/articles/7252571-speaker-insights | One timeline per speaker with their total time and % of talk time; timeline, video bar and transcript are **synced** (moving one moves the others); clicking an avatar plays only that person. | Per-speaker lanes + a **fairness meter** (% of talk time). The three views (video, transcript, timeline) are three remotes for the same TV. Shortcut `S` = this speaker only. |
| Hudl · Navigate video (volleyball) — https://www.hudl.com/support/hudl-volleyball/guides/navigate-video | A **context bar** at the top left of the video (action, player, score); a separate *Timeline* view per team with one row per action type; tapping any action jumps the video there. | The **context label** over the video ("B · Possible fallacy") and the idea of one row per type: "Answered?", "Interruptions" and "Movement" lanes. |
| Hudl Sportscode · Components of a timeline — https://www.hudl.com/support/manuals/sportscode/code/the-timeline/components-of-a-timeline | Code rows created in order; each *instance* is a box in its row; a draggable playhead (triangle). | Speaking turns as boxes in their lane; a playhead with a triangle. (The page has screenshots from 2015.) |
| Frame.io V4 · Player and commenting — https://blog.frame.io/2024/05/28/frame-io-v4-features-player-and-commenting/ | Frame preview when hovering the timeline; after posting a comment **focus returns to the player** so you can keep using the keyboard; starting to type pauses the video. | After "I disagree", focus returns to the player; typing in search pauses. Preview on hover over the minimap. |
| Descript · Editing with the script — https://help.descript.com/hc/en-us/articles/10164806394509-Editing-with-the-script | Detected filler words show up **underlined** in the text editor. | In training, measured filler words are underlined in amber in your transcript. |
| Kialo Edu · Features — https://kialo-edu.com/features | One central thesis; below it, pros and cons that have their own pros and cons; tree and *sunburst* views; you can see which branches are underdeveloped. | The **Steelman** card and the thesis → arguments → counter-arguments structure (`counter_arguments` in the schema). The page says **nothing** about green/red colors, so that was not taken from it. |
| Linear · How we redesigned the Linear UI — https://linear.app/now/how-we-redesigned-the-linear-ui | Themes generated in LCH (perceptually uniform); a theme is defined by 3 variables (base, accent, contrast); *Inter Display* for headings; less noise and more density in navigation. | Neutrals with no blue tint, a palette validated in a perceptual space (OKLab), desktop density, an "inverted L" (rail + top bar) around the content. |
| Vercel Geist · Colors — https://vercel.com/geist/colors | Scale by function: 100–300 backgrounds, 400–600 borders, 700–800 high-contrast backgrounds, 900–1000 text. | Tokens by **function** (`surface-1..3`, `line`, `line-strong`, `line-input`, `text`, `text-2`, `text-3`) rather than by hue. |
| Raycast · A fresh look and feel — https://www.raycast.com/blog/a-fresh-look-and-feel | An action bar that shows the shortcut next to each action to **teach** shortcuts; ⌘K opens the actions. | Every button shows its `kbd`; ⌘K is the global palette. (Post from July 2022.) |
| Color Universal Design (Okabe & Ito) — https://jfly.uni-koeln.de/color/ | Use vermilion instead of red, bluish green, reddish purple; avoid the yellow-green band; alternate warm and cool; if two colors are in the same group, make them differ in brightness. | Principles for the speaker palette. **The hex values do not come from that page** (it has none): they came from the search in §5 and are measured with `scripts/contraste.mjs`. |

**Searched for but inaccessible or not useful** (not cited as sources): Catapult ProVideo (403), the
Superhuman help center (403), the Raycast manual (404), a Happyscribe shot on Dribbble (empty page), and
Dribbble's "Video Timelines" collection (2 gallery shots, no timelines). **Not consulted:** Mobbin,
Behance, Pinterest and Arc; nothing in this design comes from them. What these pages say may have
changed; check them before citing them elsewhere.

## 3. UX laws applied

| Law / principle | Where | How |
|---|---|---|
| **Jakob** (people expect things to work like what they already use) | Analysis | Player + transcript + lane timeline, like Descript, Frame.io and video editors. `J K L` as in editors; ⌘K as in Linear/Raycast. |
| **Fitts** (big, close targets are faster) | Everywhere | Primary action at the top right, and in the bottom bar on mobile (48 px, within thumb reach). 16 px markers on desktop inside 46 px lanes (the whole row is clickable); `[` `]` shortcuts so you don't have to aim. |
| **Hick** (more options, longer decisions) | Inspector, filters | 5 tabs at most; timeline filters in 4 segments; 4 tabs on mobile. Provider: 3 options, one preselected (local). |
| **Miller** (small chunks) | Markers, cards | 4 marker types + 3 answer types. Card: label → title → confidence → quote → explanation → how to respond. A 14-minute zoomed timeline plus a minimap of the whole debate. |
| **Von Restorff** (what stands out is remembered) | Fallacies | The possible fallacy is the only thing with a colored left border and a wavy underline; the playhead is the only solid white element on the timeline. |
| **Zeigarnik** (unfinished things pull at you) | Library, training | A pipeline with steps (3 of 5) and time remaining; "attempt 3 of 3" + a trend bar; a rubric with one half-met point (…). |
| **Tesler** (complexity doesn't go away; someone has to carry it) | Providers | Logos carries the cost and time estimate (words × rate) instead of asking the user to work it out. |
| **Refactoring UI** (hierarchy through weight and color, not just size) | Everywhere | Three text levels (`text`, `text-2`, `text-3`); labels in small gray caps; tabular numbers; fewer borders, more spacing and backgrounds. |
| **Norman** (affordances and signifiers) | Timeline, video | Markers are buttons with their own shape; the playhead has a triangle; the drop zone has a dotted border that *looks* droppable; focus is always visible. |
| **Krug** (don't make me think) | Copy | Direct microcopy: "Separating voices · ~9 min left", "Couldn't extract the audio · The file has no sound track · Choose another file". Errors come with a cause and an action. |
| **Shneiderman** (overview first, zoom and details on demand) | Timeline | Minimap of the whole debate + a 14-minute window + the card for the current moment. |

## 4. Typography

| Role | Font | Sizes | Why |
|---|---|---|---|
| Headings, quotes, model observations | Newsreader (Production Type, OFL) | 18 / 22 / 28 / 36 / 48 px | A reading serif with an optical-size axis: it feels scholarly without looking old. Italics mark what is interpreted. |
| Interface, data | Inter (OFL) | 11 / 12 / 13 / 14 / 16 px | Very legible at small sizes; tabular figures for times and percentages. |
| Timestamps | JetBrains Mono (OFL) | 12 px | Times don't "dance" during playback. |

All three are served from `fonts/` (woff2, Latin and Latin Extended only): **zero CDN**, consistent with a
100% local app. Licenses are in `fonts/LICENSE-*.txt`. Checked in every screenshot: the script prints the
loaded fonts (Newsreader regular and italic, Inter, JetBrains Mono).

## 5. Color

**Neutrals** by function (Geist): `bg` → `surface-1/2/3` → `line` / `line-strong` / `line-input` →
`text-3` / `text-2` / `text`. The video always sits on a dark `well`, even in the light theme (the video
area forces `data-theme="dark"` so labels over the image keep their contrast).

**Speakers (up to 4).** Each speaker gets **three channels**, so nobody has to rely on color:
1. color, 2. a **monogram** (A, B, M…) in a square, 3. a lane **pattern**: solid, striped, dotted,
checkered.

| Token | Dark | Light | Pattern |
|---|---|---|---|
| `--spk-1` | `#6F9EFA` blue | `#083F93` | solid |
| `--spk-2` | `#DCB749` gold | `#914F0E` | striped |
| `--spk-3` | `#D67C98` pink | `#7C2539` | dotted |
| `--spk-4` | `#A0ECD6` mint | `#006B5C` | checkered |

How they were chosen (in two parts, and the distinction matters):
1. **Exploration (not reproducible to the digit):** `scripts/buscar-paleta.mjs` tries random combinations in
   OKLCH, discards those that miss the required contrast, and keeps the one that maximizes the minimum
   pairwise distance under normal vision and simulated protan/deutan/tritan vision (Machado et al. 2009
   matrices, severity 1.0). Dark speakers: 60,000 combinations, 5.5:1 filter on `#0E0E0F`. Light speakers:
   60,000 combinations, 4.5:1 filter on `#FBF9F4`. The **dark markers** came out of a run like that and were
   then picked and adjusted by hand; the light ones too.
2. **Hand-tuning and measurement (reproducible):** dark `--spk-3` was lightened, and light `--spk-4`,
   `--mk-fallacy` and `--mk-evidence` were darkened so text on chips reaches 4.5:1; that reduced the
   separation in the light theme (deutan from 9.9 to 6.9). The final numbers are measured by
   `scripts/contraste.mjs`.

The Machado matrices were written from memory: every row sums to 1.0000 (a basic check that passes), but
they were not checked against the paper; [Likely] they are correct. Results table in §6.

**Semantic markers.** Always **glyph + word**; color reinforces, it never carries the meaning alone.

| Marker | Glyph | Dark | Light |
|---|---|---|---|
| Strong argument | ▲ | `#B9E8A2` | `#204B1C` |
| Possible fallacy | ✕ (+ wavy underline) | `#F2857B` | `#9E4535` |
| Evidence | ■ | `#6CC6E2` | `#02677F` |
| Tactic | ◆ | `#A487E6` | `#69349B` |
| Answers / Answers something else / Evades | ● / ◐ / ○ | `#8BD3A0` / `#E7B75A` / `#F2857B` | `#276E41` / `#8A5A00` / `#9E4535` |

Speakers and markers share some hues (there aren't 8 hues that colorblind users can tell apart at this
contrast). That is why markers are never painted as lanes and lanes never carry a glyph: **shape**
separates the two families.

**Measured vs. model observation.**

| | Measured | Model observation |
|---|---|---|
| Border | solid `line-strong` | dotted `--observed` (sepia) |
| Text | sans, large tabular figure **with its unit** | **italic** serif, a sentence |
| Label | "✓ MEASURED" + technical source (e.g. "pose · 30 fps") | "◌ MODEL OBSERVATION" + "not a fact · based on …" |

The observation label is the same fixed string the backend uses (`NONVERBAL_LABEL` in
`backend/logos/schema.py`).

**Motion.** 80 / 140 / 200 / 320 ms with `ease-out`; nothing bounces except confirmations
(`ease-spring`). `prefers-reduced-motion` sets everything to 0.

## 6. Accessibility — measured contrast

Generated with `node scripts/contraste.mjs` (WCAG 2.x; the script exits with an error if anything falls
below the minimum). Minimums used: text 4.5:1; focus and control borders 3:1 (WCAG 1.4.11). Current
result: **0 failures**.

Other baselines:
- **Visible focus** on every control: a 2 px `--focus` ring with a 2 px offset (ivory in dark, ink in light;
  13–16:1).
- **Touch targets:** 48 px on mobile (`--hit-min`): bottom bar, tabs, buttons, filters (40 px visible +
  hit area extended to 48). On desktop with a fine pointer, 32 px (`--hit-dense`, above WCAG 2.5.8's 24 px).
- **Nothing by color alone:** speaker = color + monogram + pattern; marker = color + glyph + word;
  answer = color + glyph + word; filler words = underline.
- **Screen readers:** every marker is a `button` with an `aria-label` such as "Possible fallacy · 45:10";
  tabs use `role="tab"`; provider radios use `role="radio"`.
- **Known weakness:** colorblind separation drops in the light theme. Worst simulated pair (ΔE OKLab,
  tables below): speakers **6.9** (deutan) in light versus **11.9** (tritan) in dark; markers **6.1**
  (protan) in light versus **10.9** (deutan) in dark. This happens because on paper the colors have to get
  darker to reach 4.5:1. That is where the monogram, pattern and glyph do more of the work. The dark theme
  is the primary one.

### Dark theme

| Foreground | Background | Ratio | Level |
|---|---|---|---|
| text #EEEAE1 | bg #0E0E0F | 16.07 | AAA |
| text #EEEAE1 | surface-1 #151516 | 15.20 | AAA |
| text #EEEAE1 | surface-2 #1C1C1E | 14.17 | AAA |
| text #EEEAE1 | surface-3 #252528 | 12.73 | AAA |
| text-2 #B7B2A8 | bg #0E0E0F |  9.14 | AAA |
| text-2 #B7B2A8 | surface-1 #151516 |  8.64 | AAA |
| text-2 #B7B2A8 | surface-2 #1C1C1E |  8.06 | AAA |
| text-2 #B7B2A8 | surface-3 #252528 |  7.24 | AAA |
| text-3 #969189 | bg #0E0E0F |  6.16 | AA |
| text-3 #969189 | surface-1 #151516 |  5.83 | AA |
| text-3 #969189 | surface-2 #1C1C1E |  5.44 | AA |
| text-3 #969189 | surface-3 #252528 |  4.88 | AA |
| on-primary #111112 | primary #EEEAE1 | 15.72 | AAA |
| spk-1 #6F9EFA | bg #0E0E0F |  7.30 | AAA |
| spk-1 #6F9EFA | surface-2 #1C1C1E |  6.44 | AA |
| spk-2 #DCB749 | bg #0E0E0F | 10.03 | AAA |
| spk-2 #DCB749 | surface-2 #1C1C1E |  8.84 | AAA |
| spk-3 #D67C98 | bg #0E0E0F |  6.61 | AA |
| spk-3 #D67C98 | surface-2 #1C1C1E |  5.83 | AA |
| spk-4 #A0ECD6 | bg #0E0E0F | 14.21 | AAA |
| spk-4 #A0ECD6 | surface-2 #1C1C1E | 12.53 | AAA |
| mk-fallacy #F2857B | bg #0E0E0F |  7.73 | AAA |
| mk-fallacy #F2857B | surface-2 #1C1C1E |  6.82 | AA |
| mk-argument #B9E8A2 | bg #0E0E0F | 13.90 | AAA |
| mk-argument #B9E8A2 | surface-2 #1C1C1E | 12.26 | AAA |
| mk-evidence #6CC6E2 | bg #0E0E0F |  9.94 | AAA |
| mk-evidence #6CC6E2 | surface-2 #1C1C1E |  8.76 | AAA |
| mk-tactic #A487E6 | bg #0E0E0F |  6.60 | AA |
| mk-tactic #A487E6 | surface-2 #1C1C1E |  5.82 | AA |
| ans-yes #8BD3A0 | bg #0E0E0F | 10.95 | AAA |
| ans-yes #8BD3A0 | surface-2 #1C1C1E |  9.66 | AAA |
| ans-dodge #F2857B | bg #0E0E0F |  7.73 | AAA |
| ans-dodge #F2857B | surface-2 #1C1C1E |  6.82 | AA |
| ans-other #E7B75A | bg #0E0E0F | 10.40 | AAA |
| ans-other #E7B75A | surface-2 #1C1C1E |  9.17 | AAA |
| ok #8BD3A0 | bg #0E0E0F | 10.95 | AAA |
| ok #8BD3A0 | surface-2 #1C1C1E |  9.66 | AAA |
| warn #E7B75A | bg #0E0E0F | 10.40 | AAA |
| warn #E7B75A | surface-2 #1C1C1E |  9.17 | AAA |
| danger #FF8070 | bg #0E0E0F |  7.88 | AAA |
| danger #FF8070 | surface-2 #1C1C1E |  6.95 | AA |
| info #8AB4F8 | bg #0E0E0F |  9.16 | AAA |
| info #8AB4F8 | surface-2 #1C1C1E |  8.07 | AAA |
| measured #EEEAE1 | bg #0E0E0F | 16.07 | AAA |
| measured #EEEAE1 | surface-2 #1C1C1E | 14.17 | AAA |
| observed #C2B59B | bg #0E0E0F |  9.53 | AAA |
| observed #C2B59B | surface-2 #1C1C1E |  8.41 | AAA |
| focus #F4E3B5 | bg #0E0E0F | 15.16 | AAA |
| focus #F4E3B5 | surface-2 #1C1C1E | 13.37 | AAA |
| line-input #6E6A64 | bg #0E0E0F |  3.59 | AA (UI) |
| line-input #6E6A64 | surface-1 #151516 |  3.40 | AA (UI) |
| on-well #B7B2A8 | well #070708 |  9.54 | AAA |

| Text on tinted chip | Ratio |
|---|---|
| mk-fallacy on its chip #3a2b2b |  5.39 (AA) · body text 11.21 |
| mk-argument on its chip #323930 |  8.58 (AAA) · body text  9.92 |
| mk-evidence on its chip #273439 |  6.61 (AA) · body text 10.69 |
| mk-tactic on its chip #2f2b3a |  4.70 (AA) · body text 11.45 |
| spk-1 on its chip #282e3d |  5.13 (AA) · body text 11.30 |
| spk-2 on its chip #373224 |  6.64 (AA) · body text 10.64 |
| spk-3 on its chip #36292f |  4.75 (AA) · body text 11.55 |
| spk-4 on its chip #2e3938 |  8.79 (AAA) · body text  9.95 |

| Group | Vision | Minimum pairwise ΔE (OKLab) | Closest pair |
|---|---|---|---|
| Speakers | normal | 17.6 | spk-2 / spk-4 |
| Speakers | protan | 14.7 | spk-1 / spk-3 |
| Speakers | deutan | 15.7 | spk-2 / spk-4 |
| Speakers | tritan | 11.9 | spk-2 / spk-3 |
| Markers | normal | 16.8 | mk-argument / mk-evidence |
| Markers | protan | 15.6 | mk-argument / mk-evidence |
| Markers | deutan | 10.9 | mk-evidence / mk-tactic |
| Markers | tritan | 13.8 | mk-argument / mk-evidence |

### Light theme

| Foreground | Background | Ratio | Level |
|---|---|---|---|
| text #1A1916 | bg #FAF8F3 | 16.56 | AAA |
| text #1A1916 | surface-1 #FFFFFF | 17.58 | AAA |
| text #1A1916 | surface-2 #F3F0E8 | 15.44 | AAA |
| text #1A1916 | surface-3 #E9E5DA | 13.97 | AAA |
| text-2 #4F4B44 | bg #FAF8F3 |  8.17 | AAA |
| text-2 #4F4B44 | surface-1 #FFFFFF |  8.67 | AAA |
| text-2 #4F4B44 | surface-2 #F3F0E8 |  7.61 | AAA |
| text-2 #4F4B44 | surface-3 #E9E5DA |  6.89 | AA |
| text-3 #6B665D | bg #FAF8F3 |  5.37 | AA |
| text-3 #6B665D | surface-1 #FFFFFF |  5.70 | AA |
| text-3 #6B665D | surface-2 #F3F0E8 |  5.01 | AA |
| text-3 #6B665D | surface-3 #E9E5DA |  4.53 | AA |
| on-primary #FAF8F3 | primary #1A1916 | 16.56 | AAA |
| spk-1 #083F93 | bg #FAF8F3 |  9.23 | AAA |
| spk-1 #083F93 | surface-2 #F3F0E8 |  8.61 | AAA |
| spk-2 #914F0E | bg #FAF8F3 |  5.94 | AA |
| spk-2 #914F0E | surface-2 #F3F0E8 |  5.54 | AA |
| spk-3 #7C2539 | bg #FAF8F3 |  9.07 | AAA |
| spk-3 #7C2539 | surface-2 #F3F0E8 |  8.46 | AAA |
| spk-4 #006B5C | bg #FAF8F3 |  6.07 | AA |
| spk-4 #006B5C | surface-2 #F3F0E8 |  5.66 | AA |
| mk-fallacy #9E4535 | bg #FAF8F3 |  5.89 | AA |
| mk-fallacy #9E4535 | surface-2 #F3F0E8 |  5.49 | AA |
| mk-argument #204B1C | bg #FAF8F3 |  9.49 | AAA |
| mk-argument #204B1C | surface-2 #F3F0E8 |  8.85 | AAA |
| mk-evidence #02677F | bg #FAF8F3 |  6.09 | AA |
| mk-evidence #02677F | surface-2 #F3F0E8 |  5.68 | AA |
| mk-tactic #69349B | bg #FAF8F3 |  7.71 | AAA |
| mk-tactic #69349B | surface-2 #F3F0E8 |  7.19 | AAA |
| ans-yes #276E41 | bg #FAF8F3 |  5.83 | AA |
| ans-yes #276E41 | surface-2 #F3F0E8 |  5.43 | AA |
| ans-dodge #9E4535 | bg #FAF8F3 |  5.89 | AA |
| ans-dodge #9E4535 | surface-2 #F3F0E8 |  5.49 | AA |
| ans-other #8A5A00 | bg #FAF8F3 |  5.58 | AA |
| ans-other #8A5A00 | surface-2 #F3F0E8 |  5.20 | AA |
| ok #276E41 | bg #FAF8F3 |  5.83 | AA |
| ok #276E41 | surface-2 #F3F0E8 |  5.43 | AA |
| warn #8A5A00 | bg #FAF8F3 |  5.58 | AA |
| warn #8A5A00 | surface-2 #F3F0E8 |  5.20 | AA |
| danger #B3261E | bg #FAF8F3 |  6.16 | AA |
| danger #B3261E | surface-2 #F3F0E8 |  5.74 | AA |
| info #2F5FC4 | bg #FAF8F3 |  5.57 | AA |
| info #2F5FC4 | surface-2 #F3F0E8 |  5.19 | AA |
| measured #1A1916 | bg #FAF8F3 | 16.56 | AAA |
| measured #1A1916 | surface-2 #F3F0E8 | 15.44 | AAA |
| observed #6E5A36 | bg #FAF8F3 |  6.22 | AA |
| observed #6E5A36 | surface-2 #F3F0E8 |  5.80 | AA |
| focus #1A1916 | bg #FAF8F3 | 16.56 | AAA |
| focus #1A1916 | surface-2 #F3F0E8 | 15.44 | AAA |
| line-input #8C8576 | bg #FAF8F3 |  3.45 | AA (UI) |
| line-input #8C8576 | surface-1 #FFFFFF |  3.66 | AA (UI) |
| on-well #B7B2A8 | well #0E0E0F |  9.14 | AAA |

| Text on tinted chip | Ratio |
|---|---|
| mk-fallacy on its chip #ece2da |  4.90 (AA) · body text 13.78 |
| mk-argument on its chip #e2e3d8 |  7.78 (AAA) · body text 13.57 |
| mk-evidence on its chip #e0e5e0 |  5.06 (AA) · body text 13.77 |
| mk-tactic on its chip #e8e1e2 |  6.35 (AA) · body text 13.64 |
| spk-1 on its chip #e0e2e1 |  7.53 (AAA) · body text 13.51 |
| spk-2 on its chip #ebe3d7 |  4.96 (AA) · body text 13.81 |
| spk-3 on its chip #e9e0da |  7.40 (AAA) · body text 13.51 |
| spk-4 on its chip #e0e5dd |  5.04 (AA) · body text 13.75 |

| Group | Vision | Minimum pairwise ΔE (OKLab) | Closest pair |
|---|---|---|---|
| Speakers | normal | 13.1 | spk-2 / spk-3 |
| Speakers | protan | 9.3 | spk-2 / spk-4 |
| Speakers | deutan | 6.9 | spk-3 / spk-4 |
| Speakers | tritan | 8.1 | spk-1 / spk-4 |
| Markers | normal | 15.5 | mk-argument / mk-evidence |
| Markers | protan | 6.1 | mk-fallacy / mk-argument |
| Markers | deutan | 8.1 | mk-evidence / mk-tactic |
| Markers | tritan | 11.9 | mk-argument / mk-tactic |

Failures: 0

## 7. Keyboard shortcuts

Shortcuts are shown next to each action (the Raycast pattern), and `?` opens the full sheet. Player skips
follow YouTube (Jakob's law: it's the player people already know): `J`/`L` ±10 s and `←`/`→` ±5 s.
Shortcuts marked *(planned)* don't exist in the app yet; the `?` sheet only shows the ones that do.

| Context | Shortcut | Action |
|---|---|---|
| Global | `⌘K` | Palette: search debates and actions (search quotes and fallacies: *planned*) |
| | `G` `B` / `G` `A` / `G` `E` / `G` `,` | Go to Library / Analysis / Training / Settings *(planned)* |
| | `?` | Shortcut sheet |
| | `⌘⇧L` (`Ctrl+Shift+L` on Linux) | Toggle light / dark theme (also from the rail button) |
| Player | `K` or `Space` | Play / pause |
| | `J` / `L` | −10 s / +10 s |
| | `←` / `→` | −5 s / +5 s |
| | `<` / `>` | Speed −/+ *(planned)* |
| | `C` / `F` / `M` | Captions / fullscreen / mute *(planned)* |
| Timeline | `[` / `]` | Previous / next marker |
| | `⌥[` / `⌥]` | Previous / next fallacy *(planned)* |
| | `Q` | Next moderator question *(planned)* |
| | `1`–`4` | Filter: All / Fallacies / Questions / Non-verbal *(planned)* |
| | `+` / `−` | Zoom in / out *(planned; today with the + and − buttons)* |
| | `S` | Play only the selected speaker (Claap pattern) *(planned)* |
| Transcript | `/` | Search the transcript (pauses the video) *(planned)* |
| | `↵` | Jump to the moment of the focused sentence |
| Inspector | `←` / `→` | Previous / next tab (with focus on the tabs) |
| | `↵` / `Esc` | Open / close card *(planned)* |
| | `D` | "I disagree" (focus returns to the video, Frame.io pattern) *(planned)* |
| | `T` | Practice this moment (goes to Training) *(planned)* |
| Library | `U` | Choose video |
| | `⌘V` | Paste link *(planned)* |
| | `⌘↵` | Analyze |
| | `↑` `↓` `↵` | Move and open *(planned)* |
| Training | `R` | Record / stop *(planned)* |
| | `Space` | Play you and the reference at the same time *(planned)* |

## 8. Honesty in the interface

Design rules that mirror the backend schema's rules:
1. **No winner.** There is no score, trophy or "who won". The fairness meter shows conditions (talk time,
   interruptions, questions), not outcomes.
2. **"Possible fallacy", never "fallacy".** Always with a confidence (low / medium / high + value) and the
   line "Why 'possible': the model can misread intent", plus the "I disagree" button.
3. **Measured vs. model** everywhere (see §5). In the fairness table, talk time and interruptions are
   measured; "Answers / Answers something else / Evades" carries an asterisk: it's the model's judgment.
4. **A steelman for both sides** (an "A's / B's" switch): it teaches you to answer the other side at its
   strongest.
5. **Fictional sample data.** Arriaga, Benavente, Toledano, etc. are not real people; the quotes were
   made up for the mockup. The possible fallacies are spread across both sides.

## 9. Files

| File | What it is |
|---|---|
| `tokens.css` | **Single source of truth**: fonts, scale, spacing, radii, motion, dark/light colors |
| `tailwind.preset.js` | Preset for Tailwind v3 (only `var(--…)`, no hex values) |
| `tailwind.v4.css` | `@theme` mapping for Tailwind v4. **Not tested** against a real build (written before the app had a frontend) |
| `COMPONENTS.md` | Component and state specification |
| `mockups/*.html` | Static mockups (built from `mockups/_src/` with `scripts/build.py`, which inlines the SVG sprite) |
| `mockups/logos.css` | Component styles for the mockups (consumes tokens only) |
| `capturas/*.png` | 1440×900 and 390×844 of each mockup; `-claro` = light theme; `-inspector` = right panel scrolled; `-completa` = full page. `2-analisis-390x844` is only the stacked **fallback** of the desktop layout: the real mobile design is `2-analisis-movil` |
| `scripts/buscar-paleta.mjs` | Exploratory (random) palette search |
| `scripts/contraste.mjs` | WCAG contrast and colorblind separation, read from `tokens.css` |
| `scripts/check-sync.mjs` | Checks that `tailwind.v4.css` repeats fonts/radii/curves correctly |
| `scripts/capturas.mjs` | Screenshots with Playwright (`PLAYWRIGHT_DIR=…/node_modules`) |

The mockups and screenshots still show the original Spanish interface.

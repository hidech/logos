# Logos — Components

Each component: **anatomy → states → behavior → accessibility → data it consumes** (fields from
`backend/logos/schema.py` where they exist; anything not yet in the schema is marked **[new]** for the
backend to add). Reference classes are in `mockups/logos.css`.

Spanish translation: [COMPONENTS-es.md](COMPONENTS-es.md).

---

## 1. Video player (`.player`)

- **Anatomy:** dark 16:9 well (`--well`, always dark theme) · context label at the top left (speaker
  monogram + active marker, Hudl pattern) · captions at the bottom (60% black background, 16 px) · control
  bar: −10 s, play/pause, +10 s, current / total time (mono), progress bar with marker ticks, speed,
  captions, fullscreen.
- **States:** loading (frame skeleton + disabled bar) · playing · paused · codec error ("This format can't
  be played here. Convert to MP4" + button) · no video (audio only: waveform in the well).
- **Behavior:** typing in any field pauses (Frame.io); closing a card or sending "I disagree" returns focus
  to the player. Hovering the bar shows a frame preview + the nearest marker.
- **A11y:** every button has an `aria-label` that includes its shortcut ("Pause (K / space)"); the time
  uses `aria-live="off"` (it isn't announced every second).

## 2. Lane timeline (`.tl`)

- **Anatomy (top → bottom):** header (title · visible range · **minimap** of the whole debate with a
  window · All/Fallacies/Questions/Non-verbal filters · zoom) · time ruler · **Sections** (topic chapters) ·
  one **lane per speaker** (46 px) with turns as boxes (color + pattern + top border) and markers on top ·
  **Answered?** lane (●/◐/○) · **Interruptions** (a tick in the color of whoever interrupts) · measured
  signals (**Movement A/B**, sparkline) · legend with shortcuts.
- **Marker (`.pin`):** 16 px button with a glyph; selected = `--focus` ring. The whole row is a click
  target (Fitts): clicking an empty part of the lane moves the playhead.
- **States:** empty (no AI analysis: only turns and signals; message "Run the analysis to see markers") ·
  loading (skeleton lanes) · filtered (other markers drop to 25% opacity instead of disappearing, so you
  keep context) · zoom (8 levels, from 2 min to the whole debate).
- **Behavior:** draggable playhead; `[` `]` jump between visible markers; hover shows a tooltip
  "Possible fallacy · 45:10 · Benavente"; click opens the card in the inspector and moves the video.
- **Data:** turns and overlaps = diarization; markers = `key_arguments[].t_start`, `fallacies[].t`,
  `evidence[].t`, `tactics[].t`; questions **[new]**
  `questions[] {t, asked_by, to, answer_t, verdict: "answers"|"evades"|"answers something else", confidence}`;
  sections **[new]** `chapters[] {t_start, t_end, title}`; signals = non-verbal pipeline.

## 3. Synced transcript (`.tr`)

- **Anatomy:** each turn = monogram · name · timestamp (button) · answer label if relevant · text at
  13 px / 1.65. Flagged passages are underlined in the marker's color (wavy for a possible fallacy, Von
  Restorff). The current word has a `--selection` background.
- **States:** follows the video (default; it lets go when you scroll manually and a "Back to the current
  moment" button appears) · search (`/`, highlighted results, `↵` jumps) · transcribing (skeleton
  paragraphs after the last processed second).
- **Data:** transcript segments with words and timings; each finding's `quote` to place the underline.

## 4. Analysis cards (`.card`)

Shared structure: **label** (glyph + type in small caps) · speaker · time → **title** in serif →
(confidence) → **quote** in italic serif → explanation → "How to respond" block → footer with actions.

| Type | Specifics | Fields |
|---|---|---|
| Argument ▲ | Support + linked evidence | `Argument.claim/support/quote/t_start/t_end` |
| **Possible fallacy** ✕ | Title = the fallacy's name; 3-bar confidence meter + value ("medium · 0.62"); "Why 'possible'"; **I disagree** button | `Fallacy.name/explanation/quote/t/confidence` + numeric value **[new]** `confidence_score` |
| Evidence ■ | Type (scripture, history, science…) as a chip | `Evidence.type/description/t` |
| Tactic ◆ | What it does and why it works | `Tactic.name/description/quote/t` |
| **Answered?** ●◐○ | Question + summary of the answer + verdict with glyph and word (Answers / Answers something else / Evades) | **[new]** `questions[]` |
| **Steelman** | "A's / B's" switch; title = the strongest version of the position; 2–4 numbered premises; "Use it to answer the strongest version" | **[new]** `SpeakerAnalysis.steelman {thesis, premises[], moments[]}` |
| Lesson | Title, why, drill ("Practice" → Training) | `Lesson.title/why/drill/t` |

- **States:** default · selected (left border in the marker's color) · disagreed (dimmed, labeled "You
  marked that you disagree") · skeleton.

## 5. Non-verbal: measured vs. model observation (`.nv`)

| | `.nv.measured` | `.nv.observed` |
|---|---|---|
| Border | solid | dotted sepia |
| Header | "✓ MEASURED" | "◌ MODEL OBSERVATION" |
| Body | large tabular figure + unit + what it is | a sentence in italic serif |
| Footer | technical source ("pose · 30 fps · MediaPipe") | "not a fact · based on '<related_signal>'" |

Always shown as a pair when an observation exists: the observation shows **which measured signal it rests
on** (`NonVerbalObservation.related_signal`), and its label is the backend's fixed one (`NONVERBAL_LABEL`).

## 6. Fairness meter (`.fair`)

- **Anatomy:** stacked talk-time bar (color + pattern per speaker) · table: participant · % and minutes ·
  interruptions · answers (● ◐ ○ out of N questions) · note "Talk time and interruptions: measured.
  * Answers: the model's judgment".
- **Rules:** no "winner" and no red/green per person. Only the maximum of each column is bolded, nothing
  else.
- **Data [new]:** `fairness {speakers[]: {id, talk_seconds, interruptions_made, questions_received,
  answers: {"answers", "evades", "answers something else"}}}`. Talk time and interruptions come from diarization
  (overlaps > 0.5 s), not from the LLM.

## 7. Pipeline progress (`.steps`)

- **5 fixed steps:** Extract audio → Transcribe → Separate voices → Non-verbal signals → AI analysis.
  Segments: done (light gray), in progress (partial fill), pending (empty).
- **Copy:** "Separating voices · 68% · ~9 min left · step 3 of 5" (Zeigarnik + Krug). Queued: "Queued ·
  2nd". Cancel with `⌫` on the row.
- **Error:** what happened in red `--danger`, the cause in plain language below it, and **one** action
  ("Choose another file", "Retry", "Switch to a smaller model"). Never an error code on its own.

## 8. Provider and settings with estimated cost (`.opt`)

- **Options (radio):** Local · Ollama (preselected, PRIVATE badge, "US$0 · ~22 min") · Cloud API with your
  own key ("≈ US$0.40 estimated · the text leaves your machine; the video doesn't") · Measure only, no AI.
- **Estimate:** `transcript words × tokens per word × configured rate`; local time = the machine's
  benchmark. It is labeled "estimated" with the basis of the calculation underneath. The figures in the
  mockup are examples.
- **Settings:** API key (field with `line-input`, "Test" button), local model (list of installed Ollama
  models), transcription language, "Delete all data".

## 9. Upload zone (`.drop`)

- **States:** idle (dotted border, icon, "Drag in a debate video", formats, `U`) · drag over (solid
  `--text` border, `surface-2` background, "Drop to analyze") · validating · rejected ("That file isn't a
  video" in `--danger`) · pasted link (preview with title and duration).
- **Mobile:** collapses to a single row at least 48 px tall; the provider picker moves to a bottom sheet.

## 10. Empty / loading / error states

- **Empty (new library):** a large italic "λ" + "Your library is empty" + "Drag in a debate or paste a
  link" + one button. No religious illustrations.
- **Loading:** skeletons in the final shape (no spinners) with a shimmer that turns off under
  `prefers-reduced-motion`.
- **Section error:** `.alert` with a `--danger` border at 45%, cause and action; the rest of the screen stays
  usable.
- **Model unavailable:** "Ollama isn't running" + the command to start it + "Retry".

## 11. Training: comparison view

- **Columns (desktop):** brief (the drill, the objection in its steelman version, a rubric with ✓ / … / ✕,
  time used) · comparison (you and the reference side by side, simultaneous playback, "Sync by idea", a
  comparison timeline with You / Fillers / Reference / Pauses lanes, the 4-step structure of each answer,
  your transcript with filler words underlined) · **measured** metrics (pace, filler words, pauses > 1 s,
  eye contact with the camera, movement energy; with the reference and the trend over the last 3 attempts)
  + dotted **model observations** + "Next attempt".
- **States:** ready (camera, 3-2-1 countdown) · recording (red dot, time remaining, live captions; `R`
  stops) · processing · review (what the mockup shows).
- **Mobile:** brief → your video → metrics; the reference opens as a sheet; a fixed 48 px "Record again"
  button.
- **Data [new]:** `attempt {id, exercise_id, duration, metrics {wpm, fillers[], pauses[], gaze_pct,
  motion_delta}, rubric[] {criterion, verdict, t, confidence}, structure[] {step, t_start, t_end}}`.

## 12. Mobile analysis (390 px)

Video pinned at the top · a condensed timeline strip (2 lanes + ticks, draggable) · 4 tabs at 48 px
(Moment, Transcript, Fairness, Lessons) · 16 px cards · fixed bottom bar: previous marker ·
**Practice this answer** · next. This is not the desktop squeezed down: the full timeline is replaced by
the strip and navigation moves to the thumb bar.

Implemented in `frontend/src/VideoView.tsx` (`MobileAnalysis`, `Strip`), below 760 px. How content is split
across the 4 tabs: **Moment** = the marker's card + Findings (possible fallacies / questions) + steelman ·
**Transcript** = transcript · **Fairness** = fairness table + measured signals · **Lessons** = lessons +
summary and participants. Deviation from the mockup: until Practice exists, the center button is
**Play / Pause** (we don't show an action that doesn't work). The rail is hidden in analysis: you go back
with the arrow in the header.

Desktop inspector: 5 tabs (Moment · Summary · Findings · Lessons · Measured). Fallacies and Questions share
"Findings" with a switch inside it (Hick's law).

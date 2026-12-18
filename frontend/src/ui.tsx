// Shared visual pieces: glyphs, speaker avatar, confidence, icons.
import { useEffect, useState, type ReactNode } from "react";
import { humanError, type Analysis, type Meta, type QA } from "./api";
import { num, t, type Key } from "./i18n";

export const LETTERS = ["A", "B", "C", "D", "E", "F"];

export function spkIndex(meta: Meta | undefined, sid: string): number {
  const ids = Object.keys(meta?.speakers ?? {}).sort((a, b) => Number(a.slice(1)) - Number(b.slice(1)));
  const i = ids.indexOf(sid);
  return i < 0 ? 0 : i;
}
export function spkName(meta: Meta | undefined, sid: string): string {
  const s = meta?.speakers?.[sid];
  return s?.name || s?.label || sid;
}
export function spkClass(i: number) {
  return `spk${i % 4 ? ` s${(i % 4) + 1}` : ""}`;
}

export function Avatar({ i, lg }: { i: number; lg?: boolean }) {
  return <span className={`${spkClass(i)}`}><span className={`mono-av${lg ? " lg" : ""}`} aria-hidden>{LETTERS[i] ?? "?"}</span></span>;
}

export type Kind = "arg" | "fal" | "evi" | "tac";
const KIND_KEY: Record<Kind, Key> = { arg: "kind.arg", fal: "kind.fal", evi: "kind.evi", tac: "kind.tac" };
export const kindLabel = (k: Kind) => t(KIND_KEY[k]);

export function Glyph({ kind }: { kind: Kind | "yes" | "dodge" | "other" }) {
  switch (kind) {
    case "arg": return <svg className="g" viewBox="0 0 10 10" aria-hidden><path d="M5 1 9.5 9h-9z" /></svg>;
    case "fal": return <svg className="g" viewBox="0 0 10 10" aria-hidden><path d="M1.5 1.5l7 7M8.5 1.5l-7 7" stroke="currentColor" strokeWidth="2.2" /></svg>;
    case "evi": return <svg className="g" viewBox="0 0 10 10" aria-hidden><rect x="1.5" y="1.5" width="7" height="7" /></svg>;
    case "tac": return <svg className="g" viewBox="0 0 10 10" aria-hidden><path d="M5 .5 9.5 5 5 9.5.5 5z" /></svg>;
    case "yes": return <svg className="g" viewBox="0 0 10 10" aria-hidden><circle cx="5" cy="5" r="4" /></svg>;
    case "dodge": return <svg className="g" viewBox="0 0 10 10" aria-hidden><circle cx="5" cy="5" r="3.4" fill="none" stroke="currentColor" strokeWidth="1.6" /></svg>;
    case "other": return <svg className="g" viewBox="0 0 10 10" aria-hidden><circle cx="5" cy="5" r="3.4" fill="none" stroke="currentColor" strokeWidth="1.6" /><path d="M5 1.6a3.4 3.4 0 0 1 0 6.8z" /></svg>;
  }
}

const VERDICTS: Record<QA["verdict"], { cls: "yes" | "dodge" | "other"; key: Key }> = {
  "answers": { cls: "yes", key: "verdict.answers" },
  "evades": { cls: "dodge", key: "verdict.evades" },
  "answers something else": { cls: "other", key: "verdict.other" },
};
// analyses saved before the English schema used Spanish ids (the backend normalizes them; this is a safety net)
const LEGACY_VERDICT: Record<string, QA["verdict"]> = { "responde": "answers", "evade": "evades", "responde a otra cosa": "answers something else" };
export function verdict(v: string | undefined | null): { cls: "yes" | "dodge" | "other"; label: string } {
  const x = VERDICTS[(LEGACY_VERDICT[v ?? ""] ?? v) as QA["verdict"]] ?? VERDICTS["answers something else"];
  return { cls: x.cls, label: t(x.key) };
}

export function Conf({ v }: { v: number }) {
  const n = v >= 0.75 ? 3 : v >= 0.5 ? 2 : 1;
  const level = t(n === 3 ? "conf.high" : n === 2 ? "conf.medium" : "conf.low");
  return (
    <span className="conf" title={t("conf.title")}>
      <i aria-hidden>{[1, 2, 3].map((k) => <b key={k} className={k <= n ? "on" : ""} />)}</i>
      {t("conf.label", { level, v: num(v, 2) })}
    </span>
  );
}

export interface Marker {
  id: string; kind: Kind | "qa"; speaker: string; t: number; title: string; quote?: string;
  confidence?: number; verdict?: QA["verdict"]; body?: string; extra?: unknown; quoteFound?: boolean;
}

export function buildMarkers(a: Analysis | undefined | null): Marker[] {
  if (!a) return [];
  const out: Marker[] = [];
  a.speakers.forEach((s) => {
    s.key_arguments.forEach((x, i) => out.push({ id: `arg-${s.speaker_id}-${i}`, kind: "arg", speaker: s.speaker_id, t: x.t_start, title: x.claim, quote: x.quote, body: x.support, quoteFound: x.quote_found }));
    s.fallacies.forEach((x, i) => out.push({ id: `fal-${s.speaker_id}-${i}`, kind: "fal", speaker: s.speaker_id, t: x.t, title: x.name, quote: x.quote, body: x.explanation, confidence: x.confidence, quoteFound: x.quote_found }));
    s.evidence.forEach((x, i) => x.t != null && out.push({ id: `evi-${s.speaker_id}-${i}`, kind: "evi", speaker: s.speaker_id, t: x.t, title: x.description, body: x.type }));
    s.tactics.forEach((x, i) => x.t != null && out.push({ id: `tac-${s.speaker_id}-${i}`, kind: "tac", speaker: s.speaker_id, t: x.t!, title: x.name, quote: x.quote, body: x.description }));
  });
  a.questions.forEach((q, i) => out.push({ id: `qa-${i}`, kind: "qa", speaker: q.answer_speaker, t: q.answer_t ?? q.question_t, title: q.question_quote, quote: q.answer_quote, verdict: q.verdict, confidence: q.confidence, body: q.tactic, extra: q }));
  return out.sort((x, y) => x.t - y.t);
}

export type IconName = "library" | "analysis" | "mic" | "settings" | "upload" | "play" | "pause" | "back" | "fwd" | "help" | "download" | "lock" | "retry" | "trash" | "sun" | "moon" | "chev" | "dots" | "contrast";
export function Icon({ name, flip }: { name: IconName; flip?: boolean }) {
  const p: Record<string, ReactNode> = {
    library: <><path d="M4 4v16M9 4v16" /><path d="m14 4 5 15.5" /></>,
    analysis: <><path d="M4 6h16M4 12h10M4 18h7" /><path d="M17 15l3 3-3 3" /></>,
    mic: <><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></>,
    settings: <><circle cx="12" cy="12" r="3" /><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1" /></>,
    upload: <><path d="M12 16V4M7 9l5-5 5 5" /><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" /></>,
    play: <path d="M7 4.5v15l12-7.5z" />,
    pause: <><path d="M8 5v14M16 5v14" /></>,
    back: <><path d="M11 6 5 12l6 6M19 6l-6 6 6 6" /></>,
    fwd: <><path d="m13 6 6 6-6 6M5 6l6 6-6 6" /></>,
    help: <><circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14M12 17.5v.01" /></>,
    download: <><path d="M12 4v12M7 11l5 5 5-5M4 20h16" /></>,
    lock: <><rect x="5" y="11" width="14" height="9" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></>,
    retry: <><path d="M4 12a8 8 0 1 0 2.3-5.6M4 4v4h4" /></>,
    trash: <><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" /></>,
    sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>,
    moon: <path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z" />,
    chev: <path d="m9 6 6 6-6 6" />,
    contrast: <><circle cx="12" cy="12" r="8" /><path d="M12 4a8 8 0 0 1 0 16z" style={{ fill: "currentColor" }} /></>,
    dots: <><circle cx="5" cy="12" r="1.2" /><circle cx="12" cy="12" r="1.2" /><circle cx="19" cy="12" r="1.2" /></>,
  };
  return <svg className="i" viewBox="0 0 24 24" aria-hidden style={flip ? { transform: "scaleX(-1)" } : undefined}>{p[name]}</svg>;
}

/** Matches a media query and updates on resize. */
export function useMedia(q: string): boolean {
  const [m, setM] = useState(() => matchMedia(q).matches);
  useEffect(() => {
    const mq = matchMedia(q);
    const f = () => setM(mq.matches);
    mq.addEventListener("change", f);
    f();
    return () => mq.removeEventListener("change", f);
  }, [q]);
  return m;
}
export const MOBILE_Q = "(max-width: 760px)";

/** Light / dark theme: data-theme attribute on <html>, saved in localStorage (index.html applies it before first paint). */
export type Theme = "dark" | "light";
export function getTheme(): Theme { return document.documentElement.dataset.theme === "light" ? "light" : "dark"; }
export function setTheme(t: Theme) {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem("logos:theme", t); } catch { /* modo privado */ }
  dispatchEvent(new Event("logos:theme"));
}
export function useTheme(): [Theme, () => void] {
  const [t, setT] = useState<Theme>(getTheme);
  useEffect(() => {
    const f = () => setT(getTheme());
    addEventListener("logos:theme", f);
    return () => removeEventListener("logos:theme", f);
  }, []);
  return [t, () => setTheme(getTheme() === "dark" ? "light" : "dark")];
}

/** Human-readable error with a concrete action (never "Failed to fetch"). */
export function ErrorBox({ error, onRetry, children }: { error: unknown; onRetry?: () => void; children?: ReactNode }) {
  const h = humanError(error);
  return (
    <div className="alert" role="alert">
      <div className="grow">
        <b>{h.title}</b>
        <div className="muted" style={{ marginTop: 4 }}>{h.hint}</div>
        {children}
      </div>
      {onRetry && h.kind !== "no_existe" && <button className="btn" onClick={onRetry}><Icon name="retry" /> {t("common.retry")}</button>}
    </div>
  );
}

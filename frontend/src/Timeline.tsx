import { useEffect, useMemo, useRef, useState } from "react";
import { fmtT, type AudioSignals, type NonverbalSignals, type Report } from "./api";
import { Avatar, Glyph, kindLabel, LETTERS, spkClass, spkIndex, spkName, verdict, type Kind, type Marker } from "./ui";
import { quote, t as tr, tx, type Key } from "./i18n";

type Filter = "all" | "fallacies" | "questions" | "nonverbal";

export default function Timeline({ rep, t, dur, markers, sel, seek, onMarker, signals }: {
  rep: Report; t: number; dur: number; markers: Marker[]; sel: string | null;
  seek: (s: number) => void; onMarker: (m: Marker) => void; signals: AudioSignals;
}) {
  const [zoom, setZoom] = useState(1);
  const [filter, setFilter] = useState<Filter>("all");
  const scroll = useRef<HTMLDivElement>(null);
  const sids = Object.keys(rep.meta.speakers ?? {}).sort((a, b) => Number(a.slice(1)) - Number(b.slice(1)));
  const pct = (s: number) => `${dur ? (s / dur) * 100 : 0}%`;

  // keep the playhead in view while zoomed
  useEffect(() => {
    const el = scroll.current;
    if (!el || zoom === 1) return;
    const x = (t / dur) * el.scrollWidth;
    if (x < el.scrollLeft + 40 || x > el.scrollLeft + el.clientWidth - 40) el.scrollLeft = x - el.clientWidth / 3;
  }, [t, dur, zoom]);

  const ticks = useMemo(() => {
    const target = 8 * zoom;
    const steps = [5, 10, 15, 30, 60, 120, 300, 600, 900, 1800];
    const step = steps.find((s) => dur / s <= target) ?? 3600;
    const out: number[] = [];
    for (let s = 0; s <= dur; s += step) out.push(s);
    return out;
  }, [dur, zoom]);

  // filtering dims (25%) instead of hiding: context is never lost
  const show = (m: Marker) => filter === "all" || (filter === "fallacies" && m.kind === "fal") || (filter === "questions" && m.kind === "qa");
  const dim = (m: Marker) => (show(m) ? undefined : 0.25);
  const chapters = rep.analysis?.analysis.chapters ?? [];
  const nv = rep.signals.nonverbal as NonverbalSignals;
  const motion = Object.entries(nv?.personas ?? {})
    .filter(([, p]) => p.serie && p.serie.t.length > 1)
    .map(([pid, p]) => ({ pid, spk: p.hablante, serie: p.serie! }));
  const spark = (serie: { t: number[]; energia_movimiento: (number | null)[] }) => {
    const vals = serie.energia_movimiento.map((v) => v ?? 0);
    const max = Math.max(1e-9, ...vals);
    const pts = serie.t.map((x, k) => `${(x / dur) * 1000},${30 - (vals[k] / max) * 28}`).join(" ");
    return `0,30 ${pts} ${(serie.t[serie.t.length - 1] / dur) * 1000},30`;
  };
  // markers that land on almost the same second shift right instead of overlapping (Fitts)
  const stack = (ms: Marker[]): [Marker, number][] => {
    const near = (dur / zoom) * 0.015;
    let lastT = -1e9, k = 0;
    return [...ms].sort((a, b) => a.t - b.t).map((m) => {
      k = m.t - lastT < near ? k + 1 : 0;
      if (k === 0) lastT = m.t;
      return [m, k];
    });
  };
  const click = (e: React.MouseEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    seek(((e.clientX - r.left) / r.width) * dur);
  };
  const fillers = sids.flatMap((s) => (signals.speakers?.[s]?.fillers?.items ?? []).map((f) => ({ ...f, s })));

  return (
    <section className="tl" aria-label={tr("tl.title")}>
      <div className="tl-head">
        <span className="caps">{tr("tl.title")}</span>
        <span className="mono faint hide-sm" style={{ fontSize: "var(--text-2xs)" }}>{fmtT(0)} – {fmtT(dur)}</span>
        <span className="grow" />
        <div className="seg" role="group" aria-label={tr("tl.filter")}>
          {(["all", "fallacies", "questions", "nonverbal"] as Filter[]).map((f) => (
            <button key={f} aria-pressed={filter === f} onClick={() => setFilter(f)}>{tr(`tl.${f}` as Key)}</button>
          ))}
        </div>
        <button className="btn icon ghost" aria-label={tr("tl.zoomOut")} onClick={() => setZoom((z) => Math.max(1, z / 2))} disabled={zoom === 1}>−</button>
        <button className="btn icon ghost" aria-label={tr("tl.zoomIn")} onClick={() => setZoom((z) => Math.min(16, z * 2))}>+</button>
      </div>
      <div className="tl-body">
        <div className="tl-labels">
          <div className="ruler" />
          {chapters.length > 0 && <div className="sub" style={{ paddingLeft: 12 }}><span className="lbl-txt">{tr("tl.chapters")}</span><span className="lbl-short">{tr("tl.chaptersShort")}</span></div>}
          {sids.map((s) => (
            <div key={s} title={spkName(rep.meta, s)}><Avatar i={spkIndex(rep.meta, s)} /> <span className="ellipsis lbl-txt">{spkName(rep.meta, s)}</span></div>
          ))}
          <div title={tr("tl.answeredTitle")}><span className="dot" style={{ background: "var(--text-3)" }} /> <span className="lbl-txt">{tr("tl.answered")}</span></div>
          <div className="sub" title={tr("tl.interruptionsTitle")}><span className="lbl-txt">{tr("tl.interruptions")}</span><span className="lbl-short">{tr("tl.interruptionsShort")}</span></div>
          <div className="sub" title={tr("tl.fillersTitle")}><span className="lbl-txt">{tr("tl.fillers")}</span><span className="lbl-short">{tr("tl.fillersShort")}</span></div>
          {motion.map((m) => <div key={m.pid} className="sub ellipsis" title={tr("tl.movementTitle", { who: m.spk ? spkName(rep.meta, m.spk) : m.pid })}><span className="lbl-txt">{tr("tl.movement")} </span><span className="lbl-short">{tr("tl.movementShort")} </span>{m.spk ? LETTERS[spkIndex(rep.meta, m.spk)] : m.pid}</div>)}
        </div>
        <div className="tl-scroll" ref={scroll}>
          <div className="tl-tracks tl-inner" style={{ width: `${zoom * 100}%`, minWidth: "100%" }}>
            <div className="ruler" onClick={click} style={{ cursor: "pointer" }}>
              {/* the last tick is right-aligned so it is not clipped at the edge */}
              {ticks.map((s) => <span key={s} className={dur && s / dur > 0.96 ? "end" : undefined} style={{ left: pct(s) }}>{fmtT(s)}</span>)}
            </div>
            {chapters.length > 0 && (
              <div className="sub">
                {chapters.map((c, k) => (
                  <button key={k} className="ellipsis" onClick={() => seek(c.t_start)} title={`${fmtT(c.t_start)} · ${c.title}`}
                    style={{ position: "absolute", left: pct(c.t_start), width: `calc(${pct(Math.max(1, c.t_end - c.t_start))} - 4px)`, top: 2, bottom: 2, border: "1px solid var(--line-strong)", borderRadius: 3, background: "var(--surface-2)", color: "var(--text-2)", fontSize: 11, textAlign: "left", padding: "0 6px", cursor: "pointer" }}>
                    {c.title}
                  </button>
                ))}
              </div>
            )}
            {sids.map((s) => {
              const i = spkIndex(rep.meta, s);
              return (
                <div key={s} className={spkClass(i)}>
                  <div className="lane-click" onClick={click} />
                  {rep.turns.filter((x) => x.speaker === s).map((x, k) => (
                    <div key={k} className="seg-b pat" style={{ left: pct(x.start), width: pct(Math.max(0.3, x.end - x.start)), pointerEvents: "none" }} />
                  ))}
                  {stack(markers.filter((m) => m.speaker === s && m.kind !== "qa")).map(([m, k]) => (
                    <button key={m.id} className={`pin mk ${m.kind}${sel === m.id ? " sel" : ""}`}
                      style={{ left: pct(m.t), opacity: dim(m), transform: `translate(calc(-50% + ${k * 16}px), -50%)`, zIndex: m.kind === "fal" ? 2 : 1 }}
                      aria-label={`${kindLabel(m.kind as Kind)}: ${m.kind === "fal" ? tx("fal", m.title) : m.title}, ${fmtT(m.t)}`}
                      title={`${fmtT(m.t)} · ${m.kind === "fal" ? tx("fal", m.title) : m.title}`} onClick={() => onMarker(m)}><Glyph kind={m.kind as any} /></button>
                  ))}
                </div>
              );
            })}
            {(
              <div>
                <div className="lane-click" onClick={click} />
                {!markers.some((m) => m.kind === "qa") && (
                  <span className="lane-empty">{rep.analysis ? tr("tl.noQuestions") : tr("tl.runAi")}</span>
                )}
                {markers.filter((m) => m.kind === "qa").map((m) => {
                  const v = verdict(m.verdict);
                  return (
                    <button key={m.id} className={`pin a ${v.cls}${sel === m.id ? " sel" : ""}`} style={{ left: pct(m.t), opacity: dim(m) }}
                      aria-label={tr("tl.qa", { v: v.label, t: fmtT(m.t) })} title={`${fmtT(m.t)} · ${v.label}`} onClick={() => onMarker(m)}><Glyph kind={v.cls} /></button>
                  );
                })}
              </div>
            )}
            <div className="sub">
              <div className="lane-click" onClick={click} />
              {(signals.interruptions ?? []).map((x, k) => {
                const i = spkIndex(rep.meta, x.by);
                return <span key={k} className={spkClass(i)} title={tr("tl.interrupts", { t: fmtT(x.t), a: spkName(rep.meta, x.by), b: spkName(rep.meta, x.of) })}
                  style={{ position: "absolute", left: pct(x.t), top: 5, bottom: 5, width: 3, borderRadius: 2, background: "var(--c)" }} />;
              })}
            </div>
            <div className="sub">
              <div className="lane-click" onClick={click} />
              {fillers.map((f, k) => {
                const i = spkIndex(rep.meta, f.s);
                return <span key={k} className={spkClass(i)} title={tr("tl.filler", { t: fmtT(f.t), w: quote(f.w) })}
                  style={{ position: "absolute", left: pct(f.t), top: 9, width: 5, height: 5, borderRadius: 3, background: "var(--c)" }} />;
              })}
            </div>
            {motion.map((m) => {
              const i = m.spk ? spkIndex(rep.meta, m.spk) : 3;
              return (
                <div key={m.pid} className={`sub ${spkClass(i)}`} style={{ opacity: filter === "all" || filter === "nonverbal" ? 1 : 0.25 }}>
                  <div className="lane-click" onClick={click} />
                  <svg className="spark" viewBox="0 0 1000 30" preserveAspectRatio="none" aria-hidden style={{ pointerEvents: "none" }}>
                    <polygon points={spark(m.serie)} fill="var(--t)" stroke="var(--c)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
                  </svg>
                </div>
              );
            })}
            <div className="playhead" style={{ left: pct(t) }} />
          </div>
        </div>
      </div>
      <div className="row faint" style={{ padding: "8px 12px", borderTop: "1px solid var(--line)", fontSize: "var(--text-2xs)", flexWrap: "wrap", gap: 12 }}>
        <span className="mk" style={{ color: "var(--mk-argument)" }}><Glyph kind="arg" /> {kindLabel("arg")}</span>
        <span style={{ color: "var(--mk-fallacy)" }}><Glyph kind="fal" /> {kindLabel("fal")}</span>
        <span style={{ color: "var(--mk-evidence)" }}><Glyph kind="evi" /> {kindLabel("evi")}</span>
        <span style={{ color: "var(--mk-tactic)" }}><Glyph kind="tac" /> {kindLabel("tac")}</span>
        <span style={{ color: "var(--ans-yes)" }}><Glyph kind="yes" /> {tr("verdict.answers")}</span>
        <span style={{ color: "var(--ans-other)" }}><Glyph kind="other" /> {tr("verdict.other")}</span>
        <span style={{ color: "var(--ans-dodge)" }}><Glyph kind="dodge" /> {tr("verdict.evades")}</span>
        <span className="grow" />
        <span className="hide-sm"><kbd>[</kbd> <kbd>]</kbd> {tr("tl.prevNext")} · <kbd>?</kbd> {tr("tl.shortcuts")}</span>
      </div>
    </section>
  );
}

import { useState } from "react";
import { api, fmtT, type AudioSignals, type NonverbalSignals, type QA, type Report } from "./api";
import { Avatar, Conf, Glyph, kindLabel, LETTERS, spkClass, spkIndex, spkName, verdict, type Kind, type Marker } from "./ui";
import { num, pct, quote, rich, t as tt, tx, type Key } from "./i18n";

const WORLDVIEWS = ["", "christianity", "atheism", "agnosticism", "judaism", "gnosticism", "islam", "other"];

export const isModerator = (r?: string) => r === "moderator" || r === "moderador";

export function Ts({ t, seek }: { t?: number | null; seek: (s: number) => void }) {
  if (t == null) return null;
  return <button className="ts" style={{ border: 0, cursor: "pointer" }} onClick={() => seek(t)} aria-label={tt("ins.goTo", { t: fmtT(t) })}>{fmtT(t)}</button>;
}

export default function Inspector({ rep, id, tab, setTab, marker, markers, seek, onMarker, reload }: {
  rep: Report; id: string; tab: string; setTab: (t: string) => void; marker: Marker | null; markers: Marker[];
  seek: (s: number) => void; onMarker: (m: Marker) => void; reload: () => void;
}) {
  const a = rep.analysis?.analysis;
  const nFal = markers.filter((m) => m.kind === "fal").length;
  const nQ = a?.questions.length ?? 0;
  // Hick: 5 tabs at most; Fallacies and Questions share "Findings", with a toggle inside
  const tabs: [string, string, number?][] = [["momento", tt("tab.moment")], ["resumen", tt("tab.summary")], ["hallazgos", tt("tab.findings"), nFal + nQ], ["lecciones", tt("tab.lessons")], ["medido", tt("tab.measured")]];
  return (
    <>
      <Tabs tabs={tabs} tab={tab} setTab={setTab} />
      <div className="pane" id="pane" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        {!a && tab !== "medido" ? <NoAnalysis rep={rep} /> : (
          <>
            {tab !== "medido" && <Banners rep={rep} />}
            {tab === "momento" && <Momento rep={rep} marker={marker} markers={markers} seek={seek} onMarker={onMarker} />}
            {tab === "resumen" && <Resumen rep={rep} id={id} seek={seek} reload={reload} />}
            {tab === "hallazgos" && <Hallazgos rep={rep} markers={markers} onMarker={onMarker} seek={seek} />}
            {tab === "lecciones" && <Lecciones rep={rep} seek={seek} />}
            {tab === "medido" && <Medido rep={rep} seek={seek} />}
          </>
        )}
      </div>
    </>
  );
}

/** Tabs with ←/→, Home and End (WAI-ARIA tabs pattern). */
export function Tabs({ tabs, tab, setTab, className = "tabs" }: { tabs: [string, string, number?][]; tab: string; setTab: (t: string) => void; className?: string }) {
  const onKey = (e: React.KeyboardEvent) => {
    const i = tabs.findIndex(([k]) => k === tab);
    let n = -1;
    if (e.key === "ArrowRight") n = (i + 1) % tabs.length;
    else if (e.key === "ArrowLeft") n = (i - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") n = 0;
    else if (e.key === "End") n = tabs.length - 1;
    if (n < 0) return;
    e.preventDefault(); e.stopPropagation();
    setTab(tabs[n][0]);
    (e.currentTarget.querySelectorAll<HTMLElement>("[role=tab]")[n])?.focus();
  };
  return (
    <div className={className} role="tablist" aria-label={tt("tab.aria")} onKeyDown={onKey}>
      {tabs.map(([k, l, n]) => (
        <button key={k} role="tab" aria-selected={tab === k} tabIndex={tab === k ? 0 : -1} id={`tab-${k}`} aria-controls="pane" onClick={() => setTab(k)}>
          {l}{n != null && <span className="n">{n}</span>}
        </button>
      ))}
    </div>
  );
}

export function NoAnalysis({ rep }: { rep: Report }) {
  return (
    <div className="empty">
      <div className="mark">…</div>
      <p className="muted">{rep.status.stages?.analysis?.state === "error" ? tt("ins.analysisFailed", { e: rep.status.stages.analysis.error ?? "" }) : tt("ins.noAnalysis")}</p>
    </div>
  );
}

export function Banners({ rep }: { rep: Report }) {
  return (
    <>
      {rep.analysis?.is_example && (
        <div className="alert" style={{ borderColor: "color-mix(in srgb, var(--warn) 45%, transparent)", background: "color-mix(in srgb, var(--warn) 7%, transparent)", marginBottom: 12 }}>
          <span><b style={{ color: "var(--warn)" }}>{tt("ins.sampleB")}</b> {tt("ins.sample")}</span>
        </div>
      )}
      {rep.meta.analysis_outdated && (
        <div className="alert" style={{ marginBottom: 12 }}><span><b>{tt("ins.outdatedB")}</b> {tt("ins.outdated")}</span></div>
      )}
    </>
  );
}

/** Fallacies and questions in a single tab, with a toggle (they used to be 2 tabs). */
export function Hallazgos({ rep, markers, onMarker, seek }: { rep: Report; markers: Marker[]; onMarker: (m: Marker) => void; seek: (s: number) => void }) {
  const [k, setK] = useState<"falacias" | "preguntas">("falacias");
  const nFal = markers.filter((m) => m.kind === "fal").length;
  const nQ = rep.analysis?.analysis.questions.length ?? 0;
  return (
    <>
      <div className="seg" role="group" aria-label={tt("ins.findingType")} style={{ marginBottom: 12 }}>
        <button aria-pressed={k === "falacias"} onClick={() => setK("falacias")}>{tt("ins.fallaciesN", { n: nFal })}</button>
        <button aria-pressed={k === "preguntas"} onClick={() => setK("preguntas")}>{tt("ins.questionsN", { n: nQ })}</button>
      </div>
      {k === "falacias" ? <Falacias rep={rep} markers={markers} onMarker={onMarker} seek={seek} /> : <Preguntas rep={rep} seek={seek} />}
    </>
  );
}

function useDisagree(key: string) {
  const k = `logos:desacuerdo:${key}`;
  const [v, setV] = useState(() => localStorage.getItem(k) === "1");
  return [v, () => { const n = !v; n ? localStorage.setItem(k, "1") : localStorage.removeItem(k); setV(n); }] as const;
}

function MarkerCard(props: { rep: Report; m: Marker; seek: (s: number) => void }) {
  if (props.m.kind === "qa") return <QACard rep={props.rep} q={props.m.extra as QA} seek={props.seek} />;
  return <FindingCard {...props} />;
}

function FindingCard({ rep, m, seek }: { rep: Report; m: Marker; seek: (s: number) => void }) {
  const si = spkIndex(rep.meta, m.speaker);
  const [dis, toggleDis] = useDisagree(`${rep.meta.id}:${rep.analysis?.created}:${m.id}`);

  const sp = rep.analysis?.analysis.speakers.find((s) => s.speaker_id === m.speaker);
  const counter = m.kind === "arg" ? sp?.counter_arguments.find((c) => c.target_claim.trim() === m.title.trim()) : undefined;
  return (
    <article className={`card marked mk ${m.kind}`} style={{ opacity: dis ? 0.55 : 1 }}>
      <div className="meta">
        <span className="tag"><Glyph kind={m.kind as Kind} /> {kindLabel(m.kind as Kind).toUpperCase()}</span>
        <Avatar i={si} /> {spkName(rep.meta, m.speaker)}
        <span className="grow" /><Ts t={m.t} seek={seek} />
      </div>
      <h4>{m.kind === "fal" ? tx("fal", m.title) || m.title : m.title}</h4>
      {m.confidence != null && <Conf v={m.confidence} />}
      {m.quote && <blockquote className="q">{quote(m.quote)}</blockquote>}
      {m.quote && m.quoteFound === false && <p style={{ color: "var(--warn)", fontSize: "var(--text-xs)" }}>{tt("ins.quoteMissing")}</p>}
      {m.body && <p>{m.body}</p>}
      {counter && (
        <div className="card" style={{ background: "var(--surface-2)", marginTop: 12 }}>
          <b style={{ fontSize: "var(--text-sm)" }}>{tt("ins.howRespond")}</b>
          <p>{counter.response}</p>
          {counter.sources_hint && <p className="faint">{tt("ins.sources", { s: counter.sources_hint })}</p>}
        </div>
      )}
      <div className="foot">
        <span className="grow">{dis ? tt("ins.disagreed") : m.kind === "fal" ? tt("ins.whyPossible") : tt("ins.interpretation")}</span>
        <button className="btn ghost" onClick={toggleDis} aria-pressed={dis}>{dis ? tt("common.undo") : tt("ins.disagree")}</button>
      </div>
    </article>
  );
}

export function Momento({ rep, marker, markers, seek, onMarker, fairness = true }: { rep: Report; marker: Marker | null; markers: Marker[]; seek: (s: number) => void; onMarker: (m: Marker) => void; fairness?: boolean }) {
  const a = rep.analysis!.analysis;
  const debaters = a.speakers.filter((x) => !isModerator(x.role));
  const [steel, setSteel] = useState(debaters[0]?.speaker_id);
  const s = a.speakers.find((x) => x.speaker_id === steel);
  // older analyses stored the steelman as plain text: normalize it so the view does not break
  const raw = s?.steelman as unknown;
  const st = !raw ? null : typeof raw === "string" ? { thesis: raw, premises: [] as string[], moments: [] as { t: number; description: string }[] }
    : { thesis: (raw as { thesis?: string }).thesis ?? "", premises: (raw as { premises?: string[] }).premises ?? [], moments: (raw as { moments?: { t: number; description: string }[] }).moments ?? [] };
  const audio = rep.signals.audio as AudioSignals;
  return (
    <>
      {marker ? <MarkerCard rep={rep} m={marker} seek={seek} /> : (
        <div className="card">
          <p style={{ marginTop: 0 }}>{(() => { const [a, b] = tt("ins.pickMarker").split("{key}"); return <>{a}<kbd>]</kbd>{b}</>; })()}</p>
          {markers[0] && <button className="btn" style={{ marginTop: 12 }} onClick={() => onMarker(markers[0])}>{tt("ins.firstMarker")}</button>}
        </div>
      )}
      {fairness && audio?.fairness && <Fairness rep={rep} audio={audio} />}
      {s && (
        <>
          <div className="section-h" style={{ marginTop: 24 }}>
            <span className="caps">{tt("ins.steelman")}</span>
            <div className="seg" role="group" aria-label={tt("ins.speaker")}>
              {debaters.map((x) => <button key={x.speaker_id} aria-pressed={steel === x.speaker_id} title={spkName(rep.meta, x.speaker_id)} onClick={() => setSteel(x.speaker_id)}>{tt("ins.side", { l: LETTERS[spkIndex(rep.meta, x.speaker_id)] })}</button>)}
            </div>
          </div>
          <article className="card steel">
            <span className="lbl">{tt("ins.bestVersion", { name: spkName(rep.meta, s.speaker_id) })}</span>
            {st ? (
              <>
                <h4>{st.thesis}</h4>
                {st.premises.length > 0 && <ol>{st.premises.map((p, i) => <li key={i}>{p}</li>)}</ol>}
                {st.moments.length > 0 && (
                  <p className="row" style={{ flexWrap: "wrap", gap: 6, marginTop: 12 }}>
                    <span className="faint">{tt("ins.bestMoments")}</span>
                    {st.moments.map((m, i) => <span key={i} title={m.description}><Ts t={m.t} seek={seek} /></span>)}
                  </p>
                )}
              </>
            ) : <p>{tt("ins.noSteelman")}</p>}
            <div className="foot">{tt("ins.steelFoot")}</div>
          </article>
        </>
      )}
    </>
  );
}

export function Fairness({ rep, audio }: { rep: Report; audio: AudioSignals }) {
  const sids = Object.keys(audio.speakers).sort((a, b) => Number(a.slice(1)) - Number(b.slice(1)));
  return (
    <>
      <div className="section-h" style={{ marginTop: 24 }}><span className="caps">{tt("fair.title")}</span><span className="faint" style={{ fontSize: "var(--text-2xs)" }}>{tt("fair.src")}</span></div>
      <div className="card fair">
        <div className="bar" role="img" aria-label={sids.map((s) => `${spkName(rep.meta, s)} ${pct(Math.round(audio.speakers[s].speaking_share * 100))}`).join(", ")}>
          {sids.map((s) => <span key={s} className={`pat ${spkClass(spkIndex(rep.meta, s))}`} style={{ width: `${audio.speakers[s].speaking_share * 100}%` }} />)}
        </div>
        <table>
          <thead><tr><th>{tt("fair.participant")}</th><th>{tt("fair.talk")}</th><th title={tt("fair.interrTitle")}>{tt("fair.interr")}</th><th title={tt("fair.longestTitle")}>{tt("fair.longest")}</th><th title={tt("fair.answersTitle")}>{tt("fair.answers")}</th></tr></thead>
          <tbody>
            {sids.map((s) => {
              const v = audio.speakers[s];
              return (
                <tr key={s}>
                  <td><span className="row" title={spkName(rep.meta, s)}><Avatar i={spkIndex(rep.meta, s)} /> <span className="ellipsis" style={{ maxWidth: 110 }}>{spkName(rep.meta, s)}</span></span></td>
                  <td><strong>{pct(Math.round(v.speaking_share * 100))}</strong> {fmtT(v.speaking_time_s)}</td>
                  <td>{v.interruptions_made} / {v.interrupted_by_others}</td>
                  <td>{Math.round(v.longest_turn_s)} s</td>
                  <td>{(() => {
                    const qs = (rep.analysis?.analysis.questions ?? []).filter((q) => q.answer_speaker === s);
                    if (!qs.length) return "—";
                    const c = (k: string) => qs.filter((q) => verdict(q.verdict).cls === k).length;
                    return <span title={tt("fair.answersCell", { a: c("yes"), b: c("other"), c: c("dodge"), n: qs.length })}><span style={{ color: "var(--ans-yes)" }}>{c("yes")}</span>/{qs.length}{c("dodge") ? <span style={{ color: "var(--ans-dodge)" }}> ○{c("dodge")}</span> : null}</span>;
                  })()}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <p className="disclaimer">{tt("fair.note", { b: audio.fairness.balance != null ? num(audio.fairness.balance, 2) : "—" })}</p>
      </div>
    </>
  );
}

export function Resumen({ rep, id, seek, reload }: { rep: Report; id: string; seek: (s: number) => void; reload: () => void }) {
  const a = rep.analysis!.analysis;
  return (
    <>
      {a.topic && <h3 className="serif" style={{ fontWeight: 400, fontSize: "var(--text-xl)", margin: "0 0 8px" }}>{a.topic}</h3>}
      <p className="muted" style={{ lineHeight: 1.6 }}>{a.summary}</p>
      <p className="disclaimer">{tt("sum.disclaimer")}</p>
      {a.speakers.map((s) => {
        const si = spkIndex(rep.meta, s.speaker_id);
        const meta = rep.meta.speakers[s.speaker_id];
        return (
          <article key={s.speaker_id} className="card" style={{ marginTop: 16 }}>
            <div className="row">
              <Avatar i={si} lg />
              <label className="sr" htmlFor={`n-${s.speaker_id}`}>{tt("sum.name")}</label>
              <input id={`n-${s.speaker_id}`} className="input sm" defaultValue={meta?.name || ""} placeholder={meta?.label || s.speaker_id}
                onBlur={(e) => e.target.value !== (meta?.name || "") && api.patchSpeaker(id, s.speaker_id, { name: e.target.value }).then(reload)} />
              <select aria-label={tt("sum.worldview")} className="input sm" style={{ width: 150 }} defaultValue={meta?.worldview || ""}
                onChange={(e) => api.patchSpeaker(id, s.speaker_id, { worldview: e.target.value }).then(reload)}>
                {WORLDVIEWS.map((w) => <option key={w} value={w}>{w ? tx("wv", w) : tt("wv.placeholder")}</option>)}
              </select>
            </div>
            {!meta?.worldview && meta?.worldview_suggested && <p className="faint" style={{ fontSize: "var(--text-xs)" }}>{tt("sum.suggestedWv", { w: quote(tx("wv", meta.worldview_suggested)) })}</p>}
            {meta?.name_source === "modelo" && <p className="faint" style={{ fontSize: "var(--text-xs)" }}>{tt("sum.suggestedName")}</p>}
            {isModerator(s.role) ? <p className="muted">{tt("sum.moderator")}</p> : <>
              <h4>{tt("sum.thesis")}</h4>
              <p style={{ color: "var(--text)" }}>{s.thesis || "—"}</p>
            </>}
            {s.key_arguments.length > 0 && <><h4 style={{ fontSize: "var(--text-base)", fontFamily: "var(--font-sans)", fontWeight: 600 }}>{tt("sum.keyArgs")}</h4>
              <ul style={{ paddingLeft: 18, margin: 0 }}>{s.key_arguments.map((g, i) => <li key={i} className="muted" style={{ marginTop: 6 }}>{g.claim} <Ts t={g.t_start} seek={seek} /></li>)}</ul></>}
            {s.evidence.length > 0 && <><h4 style={{ fontSize: "var(--text-base)", fontFamily: "var(--font-sans)", fontWeight: 600 }}>{tt("sum.evidence")}</h4>
              <ul style={{ paddingLeft: 18, margin: 0 }}>{s.evidence.map((g, i) => <li key={i} className="muted" style={{ marginTop: 6 }}><span className="faint">[{tx("ev", g.type)}]</span> {g.description} <Ts t={g.t} seek={seek} /></li>)}</ul></>}
            {(s.strongest_moment || s.weakest_moment) && (
              <div className="row" style={{ marginTop: 12, gap: 12, alignItems: "flex-start", flexWrap: "wrap" }}>
                {s.strongest_moment && <div className="grow"><span className="caps">{tt("sum.strongest")}</span><p>{s.strongest_moment.description} <Ts t={s.strongest_moment.t} seek={seek} /></p></div>}
                {s.weakest_moment && <div className="grow"><span className="caps">{tt("sum.weakest")}</span><p>{s.weakest_moment.description} <Ts t={s.weakest_moment.t} seek={seek} /></p></div>}
              </div>
            )}
            {s.counter_arguments.length > 0 && <><h4 style={{ fontSize: "var(--text-base)", fontFamily: "var(--font-sans)", fontWeight: 600 }}>{tt("sum.howRespond")}</h4>
              {s.counter_arguments.map((c, i) => <p key={i}><span className="faint">{tt("sum.to", { c: quote(c.target_claim) })}</span> {c.response}{c.sources_hint && <span className="faint">{tt("sum.checkIn", { s: c.sources_hint })}</span>}</p>)}</>}
          </article>
        );
      })}
      <a className="btn" style={{ marginTop: 16 }} href={api.argdownUrl(id)} download>{tt("sum.export")}</a>
    </>
  );
}

export function Falacias({ rep, markers, onMarker, seek }: { rep: Report; markers: Marker[]; onMarker: (m: Marker) => void; seek: (s: number) => void }) {
  const fs = markers.filter((m) => m.kind === "fal");
  if (!fs.length) return <div className="empty"><p className="muted">{tt("fal.none")}</p></div>;
  return (
    <>
      <p className="disclaimer" style={{ marginTop: 0 }}>{rich(tt("fal.disclaimer"))}</p>
      {fs.map((m) => (
        <div key={m.id} onClick={() => onMarker(m)} style={{ cursor: "pointer" }}><MarkerCard rep={rep} m={m} seek={seek} /></div>
      ))}
    </>
  );
}

function QACard({ rep, q, seek }: { rep: Report; q: QA; seek: (s: number) => void }) {
  const v = verdict(q.verdict);
  return (
    <article className="card">
      <div className="meta">
        <span className={`ans ${v.cls}`}><Glyph kind={v.cls} /> {v.label}</span>
        <span className="grow" /><Conf v={q.confidence} />
      </div>
      <p style={{ marginTop: 10 }}><span className="row" style={{ display: "inline-flex" }}><Avatar i={spkIndex(rep.meta, q.question_speaker)} /> <b style={{ color: "var(--text)" }}>{spkName(rep.meta, q.question_speaker)}</b> {tt("qa.asks")}</span> <Ts t={q.question_t} seek={seek} /></p>
      <blockquote className="q">{quote(q.question_quote)}</blockquote>
      <p style={{ marginTop: 12 }}><span className="row" style={{ display: "inline-flex" }}><Avatar i={spkIndex(rep.meta, q.answer_speaker)} /> <b style={{ color: "var(--text)" }}>{spkName(rep.meta, q.answer_speaker)}</b> {tt("qa.replies")}</span> <Ts t={q.answer_t} seek={seek} /></p>
      {q.answer_quote && <blockquote className="q">{quote(q.answer_quote)}</blockquote>}
      {q.tactic && <p><b>{tt("qa.tactic")}</b> {q.tactic}</p>}
      {(q.question_found === false || q.answer_found === false) && <p style={{ color: "var(--warn)", fontSize: "var(--text-xs)" }}>{tt("qa.quoteMissing")}</p>}
      <div className="foot">{tt("label.modelOutput")}</div>
    </article>
  );
}

export function Preguntas({ rep, seek }: { rep: Report; seek: (s: number) => void }) {
  const qs = rep.analysis!.analysis.questions;
  if (!qs.length) return <div className="empty"><p className="muted">{tt("qa.none")}</p></div>;
  return <>{qs.map((q, i) => <QACard key={i} rep={rep} q={q} seek={seek} />)}</>;
}

export function Lecciones({ rep, seek }: { rep: Report; seek: (s: number) => void }) {
  const ls = rep.analysis!.analysis.lessons;
  if (!ls.length) return <div className="empty"><p className="muted">{tt("les.none")}</p></div>;
  return (
    <>
      <h3 className="serif" style={{ fontWeight: 400, margin: "0 0 12px" }}>{tt("les.title")}</h3>
      {ls.map((l, i) => (
        <article key={i} className="card">
          <div className="meta"><span className="caps">{tt("les.n", { n: i + 1 })}</span><span className="grow" /><Ts t={l.t} seek={seek} /></div>
          <h4>{l.title}</h4>
          <p>{l.why}</p>
          <div className="card" style={{ background: "var(--surface-2)", marginTop: 12 }}><b style={{ fontSize: "var(--text-sm)" }}>{tt("les.drill")}</b><p>{l.drill}</p></div>
        </article>
      ))}
    </>
  );
}

// keys are the nonverbal package's JSON fields (a persisted contract); labels are translated
const NV_FIELDS: [string, Key, string][] = [
  ["energia_movimiento", "nv.energy", ""], ["gestos_por_min", "nv.gestures", "/min"], ["asentimientos_por_min", "nv.nods", "/min"],
  ["negaciones_por_min", "nv.shakes", "/min"], ["contacto_visual_aprox_pct", "nv.gaze", "%"], ["apertura_postural", "nv.openness", ""],
];
const fmtN = (v: number | null | undefined, u: string) => v == null ? "—" : u === "%" ? `${Math.round(v)}` : v >= 10 ? num(v, 0) : num(v, 2);

function NonVerbal({ rep, nv }: { rep: Report; nv: NonverbalSignals }) {
  const [busy, setBusy] = useState(false);
  if (!nv || nv.status !== "ok") {
    return <div className="card"><b>{tt("nv.unavailableTitle")}</b><p>{tt("nv.unavailable", { r: nv?.reason ?? tt("nv.notInstalled") })}</p></div>;
  }
  const personas = Object.entries(nv.personas ?? {});
  const sids = Object.keys(rep.meta.speakers).sort();
  const manual = Object.keys(rep.meta.person_map ?? {}).length > 0;
  const unavailable = Array.isArray(nv.senales_no_disponibles) ? nv.senales_no_disponibles : Object.entries(nv.senales_no_disponibles ?? {}).map(([k, v]) => `${k}: ${v}`);
  const assign = async (pid: string, sid: string) => {
    const cur = { ...(rep.meta.person_map ?? {}) };
    Object.keys(cur).forEach((k) => { if (cur[k] === pid) delete cur[k]; });
    if (sid) cur[sid] = pid;
    setBusy(true);
    await api.personMap(rep.meta.id, cur);
  };
  return (
    <section style={{ marginTop: 8 }}>
      <div className="section-h"><span className="caps">{tt("nv.title")}</span><span className="faint" style={{ fontSize: "var(--text-2xs)" }}>MediaPipe · {nv.fps} fps</span></div>
      {busy && <p className="faint">{tt("nv.recalc")}</p>}
      {personas.length === 0 && <p className="muted">{tt("nv.nobody")}</p>}
      {personas.map(([pid, p]) => {
        const sid = p.hablante;
        const r = p.al_hablar ?? p.resumen;
        return (
          <div key={pid} className="card" style={{ marginTop: 8 }}>
            <div className="row" style={{ flexWrap: "wrap" }}>
              <b>{pid}</b>
              <span className="faint" style={{ fontSize: "var(--text-xs)" }}>{tt("nv.onScreen", { p: pct(Math.round(p.presencia_pct)) })} · {p.posicion_media?.[0] != null ? (p.posicion_media[0] < 0.5 ? tt("nv.left") : tt("nv.right")) : ""}</span>
              <span className="grow" />
              <label className="row" style={{ fontSize: "var(--text-xs)" }}>
                {tt("nv.is")}
                <select className="input sm" style={{ width: 150 }} value={sid ?? ""} onChange={(e) => assign(pid, e.target.value)} aria-label={tt("nv.speakerOf", { pid })}>
                  <option value="">{tt("nv.unassigned")}</option>
                  {sids.map((x) => <option key={x} value={x}>{spkName(rep.meta, x)}</option>)}
                </select>
              </label>
            </div>
            {sid && <p className="faint" style={{ fontSize: "var(--text-2xs)", marginTop: 4 }}>{manual ? tt("nv.byYou") : tt("nv.heuristic")}</p>}
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginTop: 8 }}>
              {NV_FIELDS.map(([k, l, u]) => (
                <div key={k} className="nv measured">
                  <span className="kind">{tt("nv.measured")}</span>
                  <div className="val" style={{ marginTop: 6, fontSize: "var(--text-xl)" }}>{fmtN(r?.[k] as number, u)}<small>{u}</small></div>
                  <div className="src" title={nv.definiciones?.[k]}>{tt(l)}{p.al_hablar ? tt("nv.whileSpeaking") : ""}</div>
                </div>
              ))}
            </div>
          </div>
        );
      })}
      {(nv.advertencias?.length ?? 0) > 0 && (
        <div className="card" style={{ marginTop: 8, borderColor: "color-mix(in srgb, var(--warn) 45%, transparent)" }}>
          <b style={{ color: "var(--warn)" }}>{tt("nv.warnings")}</b>
          <ul style={{ paddingLeft: 18, margin: "6px 0 0" }}>{nv.advertencias!.map((w, i) => <li key={i} className="muted" style={{ fontSize: "var(--text-xs)" }}>{w}</li>)}</ul>
        </div>
      )}
      {unavailable.length > 0 && <p className="disclaimer">{tt("nv.notAvailable", { x: unavailable.join(" · ") })}</p>}
      {nv.aviso && <p className="disclaimer">{nv.aviso}</p>}
    </section>
  );
}

export function Medido({ rep, seek }: { rep: Report; seek: (s: number) => void }) {
  const audio = rep.signals.audio as AudioSignals;
  const nv = rep.signals.nonverbal as NonverbalSignals;
  const a = rep.analysis?.analysis;
  const sids = Object.keys(audio.speakers ?? {}).sort((x, y) => Number(x.slice(1)) - Number(y.slice(1)));
  return (
    <>
      <p className="disclaimer" style={{ marginTop: 0 }}>{rich(tt("med.disclaimer"))}</p>
      {sids.map((s) => {
        const v = audio.speakers[s];
        const obs = a?.speakers.find((x) => x.speaker_id === s)?.nonverbal_observations ?? [];
        const cells: [string, string, string][] = [
          [tt("med.pace"), `${Math.round(v.wpm)}`, tt("med.wpm")], [tt("med.fillers"), num(v.fillers_per_min, 1), tt("med.perMin")],
          [tt("med.pauses", { s: num(0.7, 1) }), `${v.pauses.count}`, tt("med.avg", { x: num(v.pauses.mean_s, 1) })], [tt("med.latency"), v.response_latency_s != null ? num(v.response_latency_s, 1) : "—", "s"],
        ];
        return (
          <section key={s} style={{ marginBottom: 24 }}>
            <div className="row" style={{ marginBottom: 8 }}><Avatar i={spkIndex(rep.meta, s)} /> <b>{spkName(rep.meta, s)}</b></div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
              {cells.map(([k, val, u]) => (
                <div key={k} className="nv measured">
                  <span className="kind">{tt("nv.measured")}</span>
                  <div className="val" style={{ marginTop: 6 }}>{val}<small>{u}</small></div>
                  <div className="src">{k}</div>
                </div>
              ))}
            </div>
            {Object.keys(v.fillers.by_word).length > 0 && <p className="faint" style={{ fontSize: "var(--text-xs)" }}>{tt("med.fillersFound", { list: Object.entries(v.fillers.by_word).map(([w, n]) => `${quote(w)} ×${n}`).join(", ") })}</p>}
            {obs.map((o, i) => (
              <div key={i} className="nv observed" style={{ marginTop: 8 }}>
                <span className="kind">○ {tt("label.nonverbal")}</span>
                <p>{o.observation}</p>
                <div className="src">{tt("med.basedOn", { s: o.related_signal })} <Ts t={o.t} seek={seek} /></div>
              </div>
            ))}
          </section>
        );
      })}
      <NonVerbal rep={rep} nv={nv} />
      <p className="disclaimer">{(audio.notes ?? []).join(" ")}</p>
    </>
  );
}

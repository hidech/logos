import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, fmtT, prettyTitle, type AudioSignals, type ProviderInfo, type Report, type Status } from "./api";
import { Avatar, buildMarkers, ErrorBox, Glyph, Icon, MOBILE_Q, spkClass, spkIndex, spkName, useMedia, useTheme, type Marker } from "./ui";
import Timeline from "./Timeline";
import Inspector, { isModerator, Banners, Fairness, Hallazgos, Lecciones, Medido, Momento, NoAnalysis, Resumen, Tabs } from "./Inspector";
import { getLang, t as tt, tx, type Key } from "./i18n";

const STAGE_IDS = ["ingest", "proxy", "audio", "transcript", "diarize", "turns", "frames", "nonverbal", "analysis"] as const;
const STAGES = () => STAGE_IDS.map((id) => ({ id, label: tt(`stage.${id}` as Key), hint: tt(`stage.${id}.hint` as Key) }));

export default function VideoView({ id }: { id: string }) {
  const [rep, setRep] = useState<Report | null>(null);
  const [status, setStatus] = useState<Status | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const load = useCallback(() => api.report(id).then((r) => { setRep(r); setStatus(r.status); setErr(null); }).catch(setErr), [id]);
  const loaded = rep != null;

  useEffect(() => { load(); }, [load]);
  // live progress over SSE (only once the debate exists: otherwise the browser retries a 404 forever)
  useEffect(() => {
    if (!loaded) return;
    const es = new EventSource(`/api/videos/${id}/events`);
    let lastDone = -1;
    es.addEventListener("status", (ev) => {
      const st: Status = JSON.parse((ev as MessageEvent).data);
      setStatus(st);
      const done = Object.values(st.stages ?? {}).filter((s) => s.state === "hecho").length;
      if (done !== lastDone || st.state === "listo") { lastDone = done; load(); }
    });
    return () => es.close();
  }, [id, load, loaded]);

  if (err != null && !rep) return (
    <>
      <header className="topbar"><nav className="crumbs"><a href="#/">{tt("nav.library")}</a></nav></header>
      <div className="view" style={{ padding: "32px clamp(16px, 4vw, 48px)" }}>
        <div style={{ maxWidth: 720 }}>
          <ErrorBox error={err} onRetry={load}><a className="btn" href="#/" style={{ marginTop: 12 }}>{tt("nav.backToLibrary")}</a></ErrorBox>
        </div>
      </div>
    </>
  );
  if (!rep || !status) return <LoadingAnalysis />;
  const ready = rep.turns.length > 0 && status.stages?.turns?.state === "hecho";
  if (!ready) return <Processing rep={rep} status={status} id={id} />;
  return <AnalysisScreen rep={rep} status={status} id={id} reload={load} />;
}

/** Skeleton shaped like the final screen (video, transcript, timeline, inspector). */
function LoadingAnalysis() {
  return (
    <>
      <header className="topbar"><div className="skel" style={{ height: 18, width: 280 }} /></header>
      <div className="view" aria-busy="true" aria-label={tt("vv.loading")}>
        <div className="av">
          <div className="av-left">
            <div className="av-top">
              <div className="skel" style={{ aspectRatio: "16 / 9" }} />
              <div className="skel hide-sm" style={{ minHeight: 200 }} />
            </div>
            <div className="skel" style={{ height: 220 }} />
          </div>
          <div className="av-right hide-sm" style={{ padding: 16, gap: 12 }}>
            <div className="skel" style={{ height: 32 }} /><div className="skel" style={{ height: 160 }} /><div className="skel" style={{ height: 120 }} />
          </div>
        </div>
      </div>
    </>
  );
}

function Processing({ rep, status, id }: { rep: Report; status: Status; id: string }) {
  const stages = STAGES();
  const done = stages.filter((s) => status.stages?.[s.id]?.state === "hecho").length;
  return (
    <>
      <header className="topbar"><nav className="crumbs"><a href="#/">{tt("nav.library")}</a> <span>›</span> <strong>{prettyTitle(rep.meta.title)}</strong></nav></header>
      <div className="view" style={{ padding: "32px clamp(16px, 4vw, 48px)" }}>
        <div style={{ maxWidth: 720 }}>
          <h1 className="serif" style={{ fontWeight: 400, fontSize: "var(--text-2xl)", margin: 0 }}>
            {status.state === "error" ? tt("vv.failed") : status.state === "en_cola" ? tt("vv.queued") : tt("vv.processing")}
          </h1>
          <p className="muted">{tt("vv.local")} <span className="tnum">{tt("vv.steps", { done, total: stages.length })}</span></p>
          {status.state === "error" && (
            <div className="alert" role="alert" style={{ margin: "16px 0" }}>
              <div className="grow"><b>{tt("vv.error")}</b> {status.error}</div>
              <button className="btn" onClick={() => api.retry(id).catch(() => {})}><Icon name="retry" /> {tt("common.retry")}</button>
            </div>
          )}
          <ol className="stagelist" style={{ listStyle: "none", padding: 0, margin: "24px 0 0" }} aria-live="polite">
            {stages.map((s) => {
              const st = status.stages?.[s.id];
              const state = st?.state ?? "pendiente";
              return (
                <li key={s.id}>
                  <span aria-hidden style={{ display: "grid", placeItems: "center" }}>
                    {state === "hecho" ? <span style={{ color: "var(--ok)" }}>✓</span> : state === "en_curso" ? <span className="spin" /> : state === "error" ? <span style={{ color: "var(--danger)" }}>✕</span> : <span className="faint">·</span>}
                  </span>
                  <span>
                    <span style={{ color: state === "pendiente" ? "var(--text-3)" : "var(--text)", fontWeight: state === "en_curso" ? 600 : 400 }}>{s.label}</span>
                    <span className="faint" style={{ display: "block", fontSize: "var(--text-xs)" }}>{state === "error" ? st?.error : s.hint}</span>
                  </span>
                  <span className="faint tnum" style={{ fontSize: "var(--text-xs)" }}>{st?.seconds != null ? `${st.seconds.toLocaleString(getLang())} s` : state === "en_curso" ? tt("vv.running") : ""}</span>
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </>
  );
}

function AnalysisScreen({ rep, status, id, reload }: { rep: Report; status: Status; id: string; reload: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [sel, setSel] = useState<string | null>(null);
  const [help, setHelp] = useState(false);
  const [tab, setTab] = useState("momento");
  const [mtab, setMtab] = useState("momento");
  const mobile = useMedia(MOBILE_Q);
  const dur = rep.meta.duration_s ?? 0;
  const a = rep.analysis?.analysis;
  const markers = useMemo(() => buildMarkers(a), [a]);
  const signals = rep.signals.audio as AudioSignals;

  // clock: requestAnimationFrame while playing (timeupdate only fires at ~4 Hz)
  useEffect(() => {
    let raf = 0;
    const tick = () => { if (video.current) setT(video.current.currentTime); raf = requestAnimationFrame(tick); };
    if (playing) raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing]);

  const seek = useCallback((s: number) => {
    const v = video.current;
    if (!v) return;
    v.currentTime = Math.max(0, Math.min(dur || v.duration || 0, s));
    setT(v.currentTime);
  }, [dur]);
  const toggle = useCallback(() => { const v = video.current; if (!v) return; v.paused ? v.play().catch(() => {}) : v.pause(); }, []);
  const selectMarker = useCallback((m: Marker) => { setSel(m.id); setTab("momento"); setMtab("momento"); seek(Math.max(0, m.t - 1)); }, [seek]);
  const prevMarker = useCallback(() => { const now = video.current?.currentTime ?? 0; const m = [...markers].reverse().find((x) => x.t < now - 0.5); if (m) selectMarker(m); }, [markers, selectMarker]);
  const nextMarker = useCallback(() => { const now = video.current?.currentTime ?? 0; const m = markers.find((x) => x.t > now + 1.01); if (m) selectMarker(m); }, [markers, selectMarker]);

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el.closest("input,textarea,select,[contenteditable]")) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const now = video.current?.currentTime ?? 0;
      switch (e.key) {
        case " ": if (el.closest("button,[role=button],[role=slider]")) return; e.preventDefault(); toggle(); break;
        case "k": case "K": toggle(); break;
        case "j": case "J": seek(now - 10); break;
        case "l": case "L": seek(now + 10); break;
        case "ArrowLeft": if (el.closest("[role=tablist],[role=slider]")) return; e.preventDefault(); seek(now - 5); break;
        case "ArrowRight": if (el.closest("[role=tablist],[role=slider]")) return; e.preventDefault(); seek(now + 5); break;
        case "]": nextMarker(); break;
        case "[": prevMarker(); break;
        case "?": setHelp((h) => !h); break;
        case "Escape": setHelp(false); break;
      }
    };
    addEventListener("keydown", k);
    return () => removeEventListener("keydown", k);
  }, [toggle, seek, nextMarker, prevMarker]);

  const curTurn = rep.turns.find((x) => t >= x.start - 0.05 && t <= x.end + 0.3);
  const curMarker = markers.find((m) => m.id === sel) ?? null;
  const caption = curTurn ? curTurn.words.filter((w) => w.start <= t + 2.5 && w.end >= t - 2.5).map((w) => w.w).join(" ") : "";

  // a single <video>: mounted in whichever layout applies (desktop or mobile), never both
  const frame = (
    <div className="frame">
      <video ref={video} src={api.mediaUrl(id)} preload="metadata" playsInline
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onSeeked={(e) => setT(e.currentTarget.currentTime)} onClick={toggle}
        onLoadedMetadata={(e) => { if (t > 0) e.currentTarget.currentTime = t; }} />
      {curTurn && (
        <div className="ctx">
          <Avatar i={spkIndex(rep.meta, curTurn.speaker)} /> {spkName(rep.meta, curTurn.speaker)}
          {curMarker && Math.abs(curMarker.t - t) < 6 && curMarker.kind === "fal" && <span className="mk fal"><span className="tag"><Glyph kind="fal" /> {tt("kind.fal")}</span></span>}
        </div>
      )}
      {caption && <div className="caption"><span>{caption}</span></div>}
    </div>
  );

  if (mobile) {
    return (
      <MobileAnalysis rep={rep} id={id} frame={frame} t={t} dur={dur} playing={playing} toggle={toggle} seek={seek}
        markers={markers} curMarker={curMarker} onMarker={selectMarker} prev={prevMarker} next={nextMarker}
        tab={mtab} setTab={setMtab} reload={reload} />
    );
  }

  return (
    <>
      <TopBar rep={rep} id={id} status={status} reload={reload} />
      <div className="view">
        <div className="av">
          <div className="av-left">
            <div className="av-top">
              <div className="player">
                {frame}
                <div className="controls">
                  <button className="btn icon ghost" aria-label={tt("vv.back10")} title={tt("vv.back10")} onClick={() => seek(t - 10)}><Icon name="back" /></button>
                  <button className="btn icon" aria-label={playing ? tt("vv.pause") : tt("vv.play")} title={tt("vv.playPause")} onClick={toggle}><Icon name={playing ? "pause" : "play"} /></button>
                  <button className="btn icon ghost" aria-label={tt("vv.fwd10")} title={tt("vv.fwd10")} onClick={() => seek(t + 10)}><Icon name="fwd" /></button>
                  <span className="mono tnum" style={{ color: "var(--text)" }}>{fmtT(t)}</span><span className="mono faint">/ {fmtT(dur)}</span>
                  <div className="scrub" role="slider" aria-label={tt("vv.position")} aria-valuemin={0} aria-valuemax={Math.round(dur)} aria-valuenow={Math.round(t)} aria-valuetext={tt("vv.of", { a: fmtT(t), b: fmtT(dur) })} tabIndex={0}
                    onKeyDown={(e) => { if (e.key === "ArrowLeft") { e.preventDefault(); seek(t - 5); } else if (e.key === "ArrowRight") { e.preventDefault(); seek(t + 5); } }}
                    onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); seek(((e.clientX - r.left) / r.width) * dur); }}>
                    <b style={{ width: `${dur ? (t / dur) * 100 : 0}%` }} />
                    {markers.filter((m) => m.kind === "fal").map((m) => <i key={m.id} style={{ left: `${(m.t / dur) * 100}%`, background: "var(--mk-fallacy)" }} />)}
                  </div>
                  <button className="btn icon ghost" aria-label={tt("vv.shortcutsAria")} title={tt("vv.shortcutsTitle")} onClick={() => setHelp(true)}><Icon name="help" /></button>
                </div>
              </div>
              <Transcript rep={rep} t={t} seek={seek} markers={markers} onMarker={selectMarker} />
            </div>
            <Timeline rep={rep} t={t} dur={dur} markers={markers} sel={sel} seek={seek} onMarker={selectMarker} signals={signals} />
          </div>
          <div className="av-right">
            <Inspector rep={rep} id={id} tab={tab} setTab={setTab} marker={curMarker} markers={markers} seek={seek} onMarker={selectMarker} reload={reload} />
          </div>
        </div>
      </div>
      {help && <Help close={() => setHelp(false)} />}
    </>
  );
}

/** Mobile analysis (COMPONENTS.md §12): pinned video, time strip, 4 tabs and a thumb bar. Not the desktop shrunk down. */
function MobileAnalysis({ rep, id, frame, t, dur, playing, toggle, seek, markers, curMarker, onMarker, prev, next, tab, setTab, reload }: {
  rep: Report; id: string; frame: React.ReactNode; t: number; dur: number; playing: boolean; toggle: () => void; seek: (s: number) => void;
  markers: Marker[]; curMarker: Marker | null; onMarker: (m: Marker) => void; prev: () => void; next: () => void;
  tab: string; setTab: (t: string) => void; reload: () => void;
}) {
  const [menu, setMenu] = useState(false);
  const [theme, toggleTheme] = useTheme();
  const a = rep.analysis?.analysis;
  const audio = rep.signals.audio as AudioSignals;
  const sids = Object.keys(rep.meta.speakers ?? {}).sort((x, y) => Number(x.slice(1)) - Number(y.slice(1)));
  const debaters = sids.filter((s) => !isModerator(a?.speakers.find((x) => x.speaker_id === s)?.role)).map((s) => spkName(rep.meta, s));
  const tabs: [string, string, number?][] = [["momento", tt("tab.moment")], ["texto", tt("tab.transcript")], ["equidad", tt("tab.fairness")], ["lecciones", tt("tab.lessons")]];
  return (
    <div className="ma">
      <div className="ma-top">
        <header className="mhead">
          <a className="btn icon ghost" href="#/" aria-label={tt("nav.backToLibrary")}><Icon name="chev" flip /></a>
          <div className="grow" style={{ minWidth: 0 }}>
            <strong className="ellipsis" style={{ display: "block" }}>{prettyTitle(rep.meta.title)}</strong>
            <span className="faint ellipsis" style={{ display: "block" }}>{debaters.slice(0, 2).join(` ${tt("lib.vs")} `)}{debaters.length ? " · " : ""}{fmtT(dur)}</span>
          </div>
          <div style={{ position: "relative" }}>
            <button className="btn icon ghost" aria-label={tt("vv.more")} aria-haspopup="menu" aria-expanded={menu} onClick={() => setMenu((m) => !m)}><Icon name="dots" /></button>
            {menu && (
              <div className="menu" role="menu" onClick={() => setMenu(false)}>
                <a role="menuitem" className="btn ghost" href={api.argdownUrl(id)} download><Icon name="download" /> {tt("vv.exportMap")}</a>
                <button role="menuitem" className="btn ghost" onClick={toggleTheme}><Icon name="contrast" /> {theme === "dark" ? tt("theme.light") : tt("theme.dark")}</button>
                <a role="menuitem" className="btn ghost" href="#/settings"><Icon name="settings" /> {tt("nav.settings")}</a>
              </div>
            )}
          </div>
        </header>
        <div className="player m">{frame}</div>
        <Strip rep={rep} t={t} dur={dur} markers={markers} seek={seek} />
        <Tabs className="mtabs" tabs={tabs} tab={tab} setTab={setTab} />
      </div>
      <main className={`mbody${tab === "texto" ? " flush" : ""}`} id="pane" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        {tab === "texto" ? <Transcript rep={rep} t={t} seek={seek} markers={markers} onMarker={onMarker} /> : !a && tab !== "equidad" ? <NoAnalysis rep={rep} /> : (
          <>
            {tab !== "equidad" && <Banners rep={rep} />}
            {tab === "momento" && (
              <>
                <Momento rep={rep} marker={curMarker} markers={markers} seek={seek} onMarker={onMarker} fairness={false} />
                <div className="section-h" style={{ marginTop: 24 }}><span className="caps">{tt("sec.findings")}</span></div>
                <Hallazgos rep={rep} markers={markers} onMarker={onMarker} seek={seek} />
              </>
            )}
            {tab === "equidad" && (
              <>
                {audio?.fairness && <Fairness rep={rep} audio={audio} />}
                <div className="section-h" style={{ marginTop: 24 }}><span className="caps">{tt("sec.measured")}</span></div>
                <Medido rep={rep} seek={seek} />
              </>
            )}
            {tab === "lecciones" && (
              <>
                <Lecciones rep={rep} seek={seek} />
                <div className="section-h" style={{ marginTop: 24 }}><span className="caps">{tt("sec.summaryPeople")}</span></div>
                <Resumen rep={rep} id={id} seek={seek} reload={reload} />
              </>
            )}
          </>
        )}
      </main>
      <nav className="mbar" aria-label={tt("vv.navMarkers")}>
        <button className="btn icon" aria-label={tt("vv.prevMarker")} onClick={prev} disabled={!markers.length}><Icon name="chev" flip /></button>
        {/* The mockup says "Practice this answer", but Practice doesn't exist yet: the real primary action is play */}
        <button className="btn primary" onClick={toggle}><Icon name={playing ? "pause" : "play"} /> {playing ? tt("vv.pauseBtn") : tt("vv.playBtn")}</button>
        <button className="btn icon" aria-label={tt("vv.nextMarker")} onClick={next} disabled={!markers.length}><Icon name="chev" /></button>
      </nav>
    </div>
  );
}

/** Summary timeline strip (mobile): lanes per speaker + markers; drag with a finger. */
function Strip({ rep, t, dur, markers, seek }: { rep: Report; t: number; dur: number; markers: Marker[]; seek: (s: number) => void }) {
  const sids = Object.keys(rep.meta.speakers ?? {}).sort((x, y) => Number(x.slice(1)) - Number(y.slice(1))).slice(0, 4);
  const lane = Math.max(5, Math.floor(28 / Math.max(1, sids.length)));
  const pct = (s: number) => `${dur ? (s / dur) * 100 : 0}%`;
  const drag = useRef(false);
  const at = (e: React.PointerEvent<HTMLDivElement>) => { const r = e.currentTarget.getBoundingClientRect(); seek(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * dur); };
  const col: Record<string, string> = { arg: "var(--mk-argument)", fal: "var(--mk-fallacy)", evi: "var(--mk-evidence)", tac: "var(--mk-tactic)", qa: "var(--text-3)" };
  return (
    <div className="strip">
      <div className="lanes" role="slider" tabIndex={0} aria-label={tt("vv.strip")}
        aria-valuemin={0} aria-valuemax={Math.round(dur)} aria-valuenow={Math.round(t)} aria-valuetext={tt("vv.of", { a: fmtT(t), b: fmtT(dur) })}
        onPointerDown={(e) => { drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); at(e); }}
        onPointerMove={(e) => { if (drag.current) at(e); }}
        onPointerUp={() => { drag.current = false; }} onPointerCancel={() => { drag.current = false; }}
        onKeyDown={(e) => { if (e.key === "ArrowLeft") { e.preventDefault(); seek(t - 5); } else if (e.key === "ArrowRight") { e.preventDefault(); seek(t + 5); } }}>
        {sids.map((s, k) => (
          <div key={s} className={`ln ${spkClass(spkIndex(rep.meta, s))}`} style={{ top: 3 + k * (lane + 1), height: lane }}>
            {rep.turns.filter((x) => x.speaker === s).map((x, j) => <span key={j} style={{ left: pct(x.start), width: pct(Math.max(0.5, x.end - x.start)) }} />)}
          </div>
        ))}
        {markers.map((m) => <i key={m.id} className="m" style={{ left: pct(m.t), background: col[m.kind] }} />)}
        <span className="ph" style={{ left: pct(t) }} />
      </div>
      <div className="row"><span className="mono tnum" style={{ color: "var(--text)" }}>{fmtT(t)}</span><span>/ {fmtT(dur)}</span><span className="grow" /><span>{tt("vv.drag")}</span></div>
    </div>
  );
}

function TopBar({ rep, id, status, reload }: { rep: Report; id: string; status: Status; reload: () => void }) {
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [prov, setProv] = useState(rep.analysis?.provider ?? "ollama");
  const [model, setModel] = useState("");
  const [aErr, setAErr] = useState<unknown>(null);
  const running = status.state === "procesando" || status.state === "en_cola";
  useEffect(() => { api.providers().then(setProviders).catch(() => {}); }, []);
  const p = providers.find((x) => x.name === prov);
  const an = rep.analysis;
  return (
    <header className="topbar">
      <nav className="crumbs grow" aria-label={tt("vv.breadcrumb")}>
        <a href="#/" className="hide-sm">{tt("nav.library")}</a> <span className="hide-sm">›</span>
        <strong title={rep.meta.title}>{prettyTitle(rep.meta.title)}</strong>
        <span className="hide-sm tnum" style={{ whiteSpace: "nowrap" }}>· {fmtT(rep.meta.duration_s)}</span>
      </nav>
      {an?.is_example && <span className="badge-ex" title={tt("vv.sampleTitle")}>{tt("vv.sample")}</span>}
      {an && <span className="chip hide-sm" title={tt("vv.providerShown")}><span className="dot" style={{ background: an.provider === "ollama" || an.provider === "mock" ? "var(--ok)" : "var(--info)" }} />{an.provider} · {an.model || "—"}</span>}
      {running && status.current === "analysis" ? (
        <span className="chip"><span className="spin" /> {tt("vv.analyzing")}</span>
      ) : (
        <span className="row hide-sm" style={{ gap: 6 }}>
          <label className="sr" htmlFor="prov">{tt("vv.reProvider")}</label>
          <select id="prov" className="input sm" style={{ width: "auto", maxWidth: 170 }} value={prov} onChange={(e) => { setProv(e.target.value); setModel(""); }}>
            {providers.map((x) => <option key={x.name} value={x.name} disabled={!x.available}>{x.label}{x.available ? "" : tt("vv.notSetUp")}</option>)}
          </select>
          {p?.models && (
            <select aria-label={tt("vv.model")} className="input sm" style={{ width: "auto", maxWidth: 200 }} value={model} onChange={(e) => setModel(e.target.value)}>
              <option value="">{tt("vv.defaultModel")}</option>
              {p.models.map((m) => <option key={m}>{m}</option>)}
            </select>
          )}
          <button className="btn" onClick={() => { setAErr(null); api.analyze(id, prov, model || undefined).then(reload).catch(setAErr); }}>{tt("vv.reanalyze")}</button>
        </span>
      )}
      {an && <a className="btn ghost hide-sm" href={api.argdownUrl(id)} download title={tt("vv.argdownTitle")}><Icon name="download" /> Argdown</a>}
      {aErr != null && <div className="toast"><ErrorBox error={aErr} /></div>}
    </header>
  );
}

function Transcript({ rep, t, seek, markers, onMarker }: { rep: Report; t: number; seek: (s: number) => void; markers: Marker[]; onMarker: (m: Marker) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [follow, setFollow] = useState(true);
  const curIdx = rep.turns.findIndex((x) => t >= x.start - 0.05 && t <= x.end + 0.3);
  useEffect(() => {
    if (!follow || curIdx < 0) return;
    const el = box.current?.querySelector<HTMLElement>(`[data-i="${curIdx}"]`);
    if (el && box.current) {
      const top = el.offsetTop - box.current.offsetTop - 40;
      box.current.scrollTo({ top, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
    }
  }, [curIdx, follow]);
  return (
    <div className="tr-wrap">
      <div className="row" style={{ padding: "8px 12px", borderBottom: "1px solid var(--line)" }}>
        <span className="caps grow">{tt("vv.transcript")}</span>
        <label className="row faint follow" style={{ fontSize: "var(--text-xs)", cursor: "pointer" }}>
          <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} /> {tt("vv.follow")}
        </label>
      </div>
      <div className="tr" ref={box} style={{ flex: 1 }}>
        {rep.turns.map((turn, i) => {
          const si = spkIndex(rep.meta, turn.speaker);
          const now = i === curIdx;
          const ms = markers.filter((m) => m.t >= turn.start - 0.5 && m.t <= turn.end + 0.5 && m.kind !== "qa");
          return (
            <div key={i} data-i={i} className={`utt spk${si % 4 ? ` s${(si % 4) + 1}` : ""}${now ? " now" : ""}`} role="button" tabIndex={0}
              onClick={() => seek(turn.start)} onKeyDown={(e) => { if (e.key === "Enter") seek(turn.start); }}
              aria-label={`${spkName(rep.meta, turn.speaker)}, ${fmtT(turn.start)}`}>
              <Avatar i={si} />
              <div>
                <div className="who"><b>{spkName(rep.meta, turn.speaker)}</b> <span className="mono">{fmtT(turn.start)}</span></div>
                <p>
                  {now ? turn.words.map((w, k) => (
                    <span key={k} className={t >= w.start && t <= w.end + 0.15 ? "w-now" : undefined}
                      onClick={(e) => { e.stopPropagation(); seek(w.start); }}>{w.w} </span>
                  )) : turn.text}
                </p>
                {ms.length > 0 && (
                  <div className="marks">
                    {ms.map((m) => (
                      <button key={m.id} className={`mk ${m.kind}`} style={{ border: 0, padding: 0, background: "none", cursor: "pointer" }}
                        onClick={(e) => { e.stopPropagation(); onMarker(m); }}>
                        <span className="tag"><Glyph kind={m.kind as any} /> {m.kind === "fal" ? tt("vv.falTag", { t: tx("fal", m.title) }) : m.title.slice(0, 48)}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function Help({ close }: { close: () => void }) {
  const ref = useRef<HTMLButtonElement>(null);
  useEffect(() => ref.current?.focus(), []);
  const rows: [string, string][] = [
    [`${tt("help.space")} / K`, tt("help.playPause")], ["J / L", tt("help.jl")], ["← / →", tt("help.arrows")],
    ["[ / ]", tt("help.markers")], ["?", tt("help.help")], ["⌘⇧L", tt("help.theme")], ["⌘K", tt("help.palette")],
    ["U", tt("help.upload")], ["⌘↵", tt("help.analyze")], ["Esc", tt("help.esc")],
  ];
  return (
    <div className="help" role="dialog" aria-modal="true" aria-labelledby="help-t" onClick={close}>
      <div onClick={(e) => e.stopPropagation()}>
        <div className="row"><h2 id="help-t" className="serif grow" style={{ margin: 0, fontWeight: 400 }}>{tt("help.title")}</h2><button ref={ref} className="btn ghost" onClick={close}>{tt("common.close")} <kbd>Esc</kbd></button></div>
        <dl>{rows.map(([k, v]) => <Fragment key={k}><dt>{k.split(" / ").map((x, i) => <span key={x}>{i > 0 && " / "}<kbd>{x}</kbd></span>)}</dt><dd>{v}</dd></Fragment>)}</dl>
      </div>
    </div>
  );
}

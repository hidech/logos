import { useCallback, useEffect, useRef, useState } from "react";
import { api, fmtT, prettyTitle, type Estimate, type ProviderInfo, type VideoRow } from "./api";
import { go } from "./App";
import { Avatar, ErrorBox, Glyph, Icon, spkIndex, spkName } from "./ui";
import { pct, t, tx } from "./i18n";

const STAGE_COUNT = 9;

function Progress({ v }: { v: VideoRow & { stages?: Record<string, { state: string }>; error?: string } }) {
  if (v.state === "listo") return <span style={{ color: "var(--ok)" }}>✓ {t("lib.ready")}</span>;
  if (v.state === "error") return <span style={{ color: "var(--danger)", fontWeight: 600 }}>{t("lib.failed", { stage: v.current ? (tx("stage", v.current) || v.current) : "?" })}</span>;
  if (v.state === "en_cola") return <span className="muted">{t("lib.queued")}</span>;
  const done = Object.values(v.stages ?? {}).filter((s) => s.state === "hecho").length;
  return (
    <div style={{ minWidth: 180 }}>
      <div className="row" style={{ justifyContent: "space-between", fontSize: "var(--text-xs)" }}>
        <span>{t("lib.processing")}</span><span className="faint tnum">{t("lib.step", { n: Math.min(done + 1, STAGE_COUNT), total: STAGE_COUNT })}</span>
      </div>
      <div className="steps" style={{ gridTemplateColumns: `repeat(${STAGE_COUNT}, 1fr)`, marginTop: 6 }}>
        {Array.from({ length: STAGE_COUNT }, (_, i) => <i key={i} className={i < done ? "done" : i === done ? "run" : ""} />)}
      </div>
    </div>
  );
}

export default function Library() {
  const [videos, setVideos] = useState<(VideoRow & any)[] | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const load = useCallback(() => api.videos().then((v) => { setVideos(v); setErr(null); }).catch(setErr), []);
  useEffect(() => {
    load();
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [load]);

  const total = (videos ?? []).reduce((a, v) => a + (v.duration_s ?? 0), 0);
  const marks = (videos ?? []).reduce((a, v) => a + (v.counts ? v.counts.arg + v.counts.fal + v.counts.evi + v.counts.tac : 0), 0);

  return (
    <>
      <header className="topbar">
        <span className="serif" style={{ fontSize: "var(--text-lg)" }}>Logos</span>
        <span className="faint hide-sm" style={{ fontSize: "var(--text-sm)" }}>{t("lib.tagline")}</span>
        <span className="grow" />
        <span className="chip hide-sm" title={t("lib.localTitle")}><Icon name="lock" /> {t("lib.localChip")}</span>
      </header>
      <div className="view">
        <div className="lib">
          <section>
            <h1 className="serif" style={{ fontSize: "var(--text-3xl)", fontWeight: 400, margin: 0 }}>
              {t("lib.title")} {videos && <span className="faint" style={{ fontStyle: "italic" }}>· {videos.length} {videos.length === 1 ? t("lib.debate") : t("lib.debates")}</span>}
            </h1>
            {videos && videos.length > 0 && (
              <p className="muted" style={{ marginTop: 8 }}>
                <b style={{ color: "var(--text)" }}>{fmtT(total)}</b> {t("lib.analyzed")} · <b style={{ color: "var(--text)" }}>{marks}</b> {t("lib.marked")}
              </p>
            )}
            {err != null && <div style={{ marginTop: 24 }}><ErrorBox error={err} onRetry={load} /></div>}
            {videos == null && err == null && (
              <div aria-busy="true" aria-label={t("lib.loading")} style={{ marginTop: 24, display: "grid", gap: 1 }}>
                <div className="skel" style={{ height: 14, width: "40%", marginBottom: 16 }} />
                {[0, 1, 2].map((i) => (
                  <div key={i} style={{ display: "grid", gridTemplateColumns: "1fr 80px 90px", gap: 16, padding: "16px 0", borderBottom: "1px solid var(--line)" }}>
                    <div><div className="skel" style={{ height: 18, width: "70%" }} /><div className="skel" style={{ height: 12, width: "45%", marginTop: 8 }} /></div>
                    <div className="skel" style={{ height: 14 }} /><div className="skel" style={{ height: 14 }} />
                  </div>
                ))}
              </div>
            )}
            {videos && videos.length === 0 && (
              <div className="empty">
                <div className="mark">λ</div>
                <h2 className="serif" style={{ fontWeight: 400 }}>{t("lib.emptyTitle")}</h2>
                <p className="muted">{t("lib.emptyBody")}</p>
              </div>
            )}
            {videos && videos.length > 0 && (
              <table style={{ marginTop: 24 }}>
                <thead><tr><th className="caps">{t("lib.colDebate")}</th><th className="caps hide-sm">{t("lib.colDuration")}</th><th className="caps">{t("lib.colStatus")}</th><th className="caps hide-sm">{t("lib.colFindings")}</th></tr></thead>
                <tbody>
                  {videos.map((v) => {
                    const sids = Object.keys(v.speakers ?? {}).sort();
                    return (
                      <tr key={v.id} className="rowlink" onClick={() => go(`/v/${v.id}`)}>
                        <td>
                          <a href={`#/v/${v.id}`} className="serif" style={{ fontSize: "var(--text-lg)", textDecoration: "none" }} onClick={(e) => e.stopPropagation()} title={v.source?.filename ? t("lib.file", { name: v.source.filename }) : undefined}>{prettyTitle(v.title)}</a>
                          <div className="row faint" style={{ fontSize: "var(--text-xs)", marginTop: 4, flexWrap: "wrap" }}>
                            {sids.map((sid, i) => (
                              <span key={sid} className="row" style={{ gap: 4 }}>{i > 0 && <span>{t("lib.vs")}</span>}<Avatar i={spkIndex(v, sid)} /> {spkName(v, sid)}</span>
                            ))}
                            {v.worldviews?.length > 0 && <span>· {v.worldviews.map((w: string) => tx("wv", w)).join(" · ")}</span>}
                            {v.is_example && <span className="badge-ex">{t("lib.example")}</span>}
                          </div>
                        </td>
                        <td className="tnum muted hide-sm">{v.duration_s ? fmtT(v.duration_s) : "—"}</td>
                        <td><Progress v={v} /></td>
                        <td className="hide-sm">
                          {v.counts ? (
                            <span className="row tnum" style={{ gap: 10, fontSize: "var(--text-sm)" }}>
                              <span className="mk" style={{ color: "var(--mk-argument)" }}><Glyph kind="arg" /> {v.counts.arg}</span>
                              <span style={{ color: "var(--mk-fallacy)" }}><Glyph kind="fal" /> {v.counts.fal}</span>
                              <span style={{ color: "var(--mk-evidence)" }}><Glyph kind="evi" /> {v.counts.evi}</span>
                              <span style={{ color: "var(--mk-tactic)" }}><Glyph kind="tac" /> {v.counts.tac}</span>
                            </span>
                          ) : <span className="faint">—</span>}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </section>
          <NewAnalysis onCreated={(id) => { load(); go(`/v/${id}`); }} />
        </div>
      </div>
    </>
  );
}

function NewAnalysis({ onCreated }: { onCreated: (id: string) => void }) {
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [provider, setProvider] = useState<string>("");
  const [file, setFile] = useState<File | null>(null);
  const [dur, setDur] = useState<number | null>(null);
  const [url, setUrl] = useState("");
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState<number | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const [est, setEst] = useState<Record<string, Estimate>>({});
  const [nspk, setNspk] = useState(2);
  const inp = useRef<HTMLInputElement>(null);
  const submitRef = useRef<() => void>(() => {});

  useEffect(() => {
    Promise.all([api.providers(), api.settings()]).then(([p, s]) => {
      setProviders(p);
      setProvider(s.provider ?? "ollama");
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (!file) return setDur(null);
    const v = document.createElement("video");
    v.preload = "metadata";
    v.onloadedmetadata = () => { setDur(v.duration); URL.revokeObjectURL(v.src); };
    v.src = URL.createObjectURL(file);
  }, [file]);

  useEffect(() => {
    const d = dur ?? 3600;
    providers.forEach((p) => {
      fetch(`/api/estimate?provider=${p.name}&duration_s=${d}`).then((r) => r.json()).then((e) => setEst((o) => ({ ...o, [p.name]: e }))).catch(() => {});
    });
  }, [providers, dur]);

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); submitRef.current(); return; }
      if ((e.target as HTMLElement).closest("input,textarea,select")) return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === "u" || e.key === "U") { e.preventDefault(); inp.current?.click(); }
    };
    addEventListener("keydown", k);
    return () => removeEventListener("keydown", k);
  }, []);

  async function submit() {
    setErr(null);
    try {
      if (file) {
        setBusy(0);
        const r = await api.upload(file, file.name.replace(/\.[^.]+$/, ""), (p) => setBusy(p), nspk, provider);
        onCreated(r.id);
      } else if (url) {
        setBusy(0);
        const r = await api.fromUrl(url, provider, nspk);
        onCreated(r.id);
      }
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(null);
    }
  }

  submitRef.current = () => { if ((file || url) && busy == null) submit(); };
  const visible = providers.filter((p) => p.available || ["mock", "ollama"].includes(p.name) || p.name === provider);
  const hidden = providers.filter((p) => !visible.includes(p));

  return (
    <aside aria-label={t("new.title")}>
      <h2 className="serif" style={{ fontWeight: 400, fontSize: "var(--text-xl)", margin: "0 0 12px" }}>{t("new.title")}</h2>
      <div
        className={`drop${over ? " over" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f) { setFile(f); setUrl(""); } }}
      >
        <div style={{ display: "inline-grid", placeItems: "center", width: 44, height: 44, border: "1px solid var(--line-strong)", borderRadius: 8 }}><Icon name="upload" /></div>
        {file ? (
          <>
            <p style={{ fontWeight: 600, margin: "12px 0 4px", wordBreak: "break-all" }}>{file.name}</p>
            <p className="faint" style={{ margin: 0, fontSize: "var(--text-xs)" }}>{(file.size / 1e6).toFixed(1)} MB{dur ? ` · ${fmtT(dur)}` : ""}</p>
          </>
        ) : (
          <>
            <p style={{ fontWeight: 600, margin: "12px 0 4px" }}>{t("new.drop")}</p>
            <p className="faint" style={{ margin: 0, fontSize: "var(--text-xs)" }}>{t("new.formats")} <kbd>U</kbd></p>
          </>
        )}
        <button className="btn" style={{ marginTop: 14 }} onClick={() => inp.current?.click()}>{t("new.choose")}</button>
        <input ref={inp} type="file" accept="video/*,audio/*" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) { setFile(f); setUrl(""); } }} />
      </div>
      <div className="row faint" style={{ margin: "16px 0 8px", fontSize: "var(--text-xs)" }}><span className="grow" style={{ borderTop: "1px solid var(--line)" }} /> {t("new.orLink")} <span className="grow" style={{ borderTop: "1px solid var(--line)" }} /></div>
      <label className="sr" htmlFor="url">{t("new.linkLabel")}</label>
      <input id="url" className="input" placeholder="https://…" value={url} onChange={(e) => { setUrl(e.target.value); if (e.target.value) setFile(null); }} />

      <div className="row" style={{ justifyContent: "space-between", margin: "20px 0 0" }}>
        <span className="caps">{t("new.participants")}</span>
        <div className="seg" role="group" aria-label={t("new.participantsAria")}>
          {[2, 3, 4, 0].map((n) => <button key={n} aria-pressed={nspk === n} onClick={() => setNspk(n)}>{n || t("new.detect")}</button>)}
        </div>
      </div>
      <div className="row" style={{ justifyContent: "space-between", margin: "24px 0 8px" }}>
        <span className="caps">{t("new.who")}</span><a href="#/settings" style={{ fontSize: "var(--text-xs)" }} className="muted">{t("nav.settings")}</a>
      </div>
      <div role="radiogroup" aria-label={t("new.providerAria")}>
        {visible.map((p) => {
          const e = est[p.name];
          const local = !p.sends_data_out;
          return (
            <button key={p.name} role="radio" aria-checked={provider === p.name} className="opt" disabled={!p.available} onClick={() => setProvider(p.name)}>
              <span className="radio" />
              <span className="grow">
                <span className="row" style={{ justifyContent: "space-between" }}>
                  <b style={{ fontWeight: 600 }}>{p.label}</b>
                  <span className="tnum" style={{ fontSize: "var(--text-sm)" }}>{local ? "US$0" : e?.usd != null ? `≈ US$${e.usd.toFixed(2)}` : "—"}</span>
                </span>
                <span className="faint" style={{ display: "block", fontSize: "var(--text-xs)", marginTop: 2 }}>
                  {!p.available ? p.reason : p.name === "mock" ? t("new.mockHint") : local ? t("new.localHint") : t("new.cloudHint")}
                </span>
              </span>
            </button>
          );
        })}
        {hidden.length > 0 && <p className="faint" style={{ fontSize: "var(--text-xs)", marginTop: 8 }}>{hidden.length === 1 ? t("new.hiddenOne") : t("new.hidden", { n: hidden.length })} <a href="#/settings">{t("new.configure")}</a>.</p>}
      </div>
      <p className="disclaimer" style={{ marginTop: 8 }}>{dur ? t("new.costFor", { d: fmtT(dur) }) : t("new.costPerHour")}</p>
      {err != null && <div style={{ marginTop: 12 }}><ErrorBox error={err} onRetry={submit} /></div>}
      {/* Fitts: the primary action stays pinned to the bottom of the panel, always visible */}
      <div className="cta-dock">
        <button className="btn primary lg" style={{ width: "100%", height: 48, justifyContent: "center" }} disabled={(!file && !url) || busy != null} onClick={submit}
          title={!file && !url ? t("new.pickFirst") : undefined}>
          {busy != null ? t("new.uploading", { p: pct(Math.round(busy * 100)) }) : <>{t("new.analyze")} <kbd>⌘↵</kbd></>}
        </button>
      </div>
    </aside>
  );
}

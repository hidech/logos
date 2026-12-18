import { useEffect, useState } from "react";
import { api, type ProviderInfo, type Settings } from "./api";
import { ErrorBox } from "./ui";
import { getLang, LANGS, rich, setLang, t, type Key, type Lang } from "./i18n";

const KEYS: [string, Key][] = [["anthropic_api_key", "set.key.anthropic"], ["openai_api_key", "set.key.openai"], ["gemini_api_key", "set.key.gemini"]];

export default function SettingsView() {
  const [s, setS] = useState<Settings | null>(null);
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [patch, setPatch] = useState<Settings>({});
  const [saved, setSaved] = useState("");
  const [err, setErr] = useState<unknown>(null);
  const [saveErr, setSaveErr] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const load = () => {
    setErr(null);
    api.settings().then(setS).catch(setErr);
    api.providers().then(setProviders).catch(() => {});
  };
  useEffect(load, []);
  if (err) return <><header className="topbar"><span className="serif" style={{ fontSize: "var(--text-lg)" }}>{t("set.title")}</span></header><div className="view" style={{ padding: "32px clamp(16px, 4vw, 48px)" }}><ErrorBox error={err} onRetry={load} /></div></>;
  if (!s) return (
    <>
      <header className="topbar"><span className="serif" style={{ fontSize: "var(--text-lg)" }}>{t("set.title")}</span></header>
      <div className="view" style={{ padding: "32px clamp(16px, 4vw, 48px)" }} aria-busy="true" aria-label={t("set.loading")}>
        <div style={{ maxWidth: 900, display: "grid", gap: 12 }}>
          <div className="skel" style={{ height: 28, width: 220 }} /><div className="skel" style={{ height: 16, width: "70%" }} />
          {[0, 1, 2, 3, 4].map((i) => <div key={i} className="skel" style={{ height: 40 }} />)}
        </div>
      </div>
    </>
  );
  const val = (k: string) => (k in patch ? patch[k] : s[k]);
  const set = (k: string, v: unknown) => setPatch((p) => ({ ...p, [k]: v }));
  const setModel = (prov: string, v: string) => setPatch((p) => ({ ...p, models: { ...(p.models ?? {}), [prov]: v } }));
  const setPrice = (prov: string, f: string, v: string) => setPatch((p) => ({ ...p, pricing: { ...(p.pricing ?? {}), [prov]: { ...((p.pricing ?? {})[prov] ?? {}), [f]: v === "" ? null : Number(v) } } }));

  async function save() {
    setSaveErr(null); setSaving(true);
    try {
      const r = await api.saveSettings(patch);
      setS(r); setPatch({}); setSaved(t("set.saved")); setTimeout(() => setSaved(""), 2000);
      const ui = r.ui_language as Lang;
      if (LANGS.includes(ui) && ui !== getLang()) setLang(ui);  // remounts the app in the new language
      api.providers().then(setProviders).catch(() => {});
    } catch (e) {
      setSaveErr(e);
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <header className="topbar"><span className="serif" style={{ fontSize: "var(--text-lg)" }}>{t("set.title")}</span><span className="grow" />{saved && <span role="status" style={{ color: "var(--ok)" }}>{saved}</span>}<button className="btn primary" onClick={save} disabled={!Object.keys(patch).length || saving}>{saving ? t("set.saving") : t("set.save")}</button></header>
      <div className="view" style={{ padding: "32px clamp(16px, 4vw, 48px)" }}>
        <div style={{ maxWidth: 900 }}>
          {saveErr != null && <div style={{ marginBottom: 16 }}><ErrorBox error={saveErr} onRetry={save} /></div>}
          <h2 className="serif" style={{ fontSize: "var(--text-xl)", fontWeight: 400 }}>{t("set.language")}</h2>
          <div className="settings-grid">
            <label htmlFor="ui-lang">{t("set.uiLang")}</label>
            <select id="ui-lang" className="input" value={val("ui_language") ?? "en"} onChange={(e) => set("ui_language", e.target.value)}>
              {/* each language in its own name, so it's findable whatever the current language is */}
              <option value="en">English</option><option value="es">Español</option>
            </select>
            <label htmlFor="ai-lang">{t("set.aiLang")}</label>
            <select id="ai-lang" className="input" value={val("analysis_language") ?? "ui"} onChange={(e) => set("analysis_language", e.target.value)}>
              <option value="ui">{t("set.aiLang.ui")}</option>
              <option value="auto">{t("set.aiLang.auto")}</option>
              <option value="en">{t("lang.en")}</option>
              <option value="es">{t("lang.es")}</option>
            </select>
          </div>
          <p className="disclaimer">{t("set.langNote")}</p>

          <h2 className="serif" style={{ fontSize: "var(--text-xl)", fontWeight: 400, marginTop: 32 }}>{t("set.providers")}</h2>
          <p className="muted">{rich(t("set.providersIntro"))}</p>
          <div className="stbl-wrap"><table className="stbl" style={{ marginTop: 12 }}>
            <thead><tr><th>{t("set.colProvider")}</th><th style={{ textAlign: "left" }}>{t("set.colCanSee")}</th><th style={{ textAlign: "left" }}>{t("set.colStatus")}</th><th style={{ textAlign: "left" }}>{t("set.colModel")}</th></tr></thead>
            <tbody>
              {providers.map((p) => (
                <tr key={p.name}>
                  <td>{p.label}</td>
                  <td style={{ textAlign: "left" }}>{p.capabilities.map((c) => ({ text: t("cap.text"), image: t("cap.image"), video: t("cap.video") } as Record<string, string>)[c] ?? c).join(", ") || "—"}</td>
                  <td style={{ textAlign: "left", whiteSpace: "normal", color: p.available ? "var(--ok)" : "var(--warn)" }}>{p.available ? t("set.ready") : p.reason}</td>
                  <td style={{ textAlign: "left" }}>
                    {p.name === "mock" ? "—" : p.models ? (
                      <select className="input sm" aria-label={t("set.modelOf", { p: p.label })} value={(patch.models?.[p.name] ?? s.models?.[p.name]) || ""} onChange={(e) => setModel(p.name, e.target.value)}>
                        {p.models.map((m) => <option key={m}>{m}</option>)}
                      </select>
                    ) : (
                      <input className="input sm" aria-label={t("set.modelOf", { p: p.label })} placeholder={t("set.default")} value={(patch.models?.[p.name] ?? s.models?.[p.name]) || ""} onChange={(e) => setModel(p.name, e.target.value)} />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
          <p className="disclaimer">{t("set.claudeCli")}</p>

          <h2 className="serif" style={{ fontSize: "var(--text-xl)", fontWeight: 400, marginTop: 32 }}>{t("set.keys")}</h2>
          <p className="muted">{rich(t("set.keysIntro"))}</p>
          <div className="settings-grid">
            {KEYS.map(([k, l]) => (
              <label key={k} style={{ display: "contents" }}>
                <span>{t(l)}</span>
                <input className="input" type="password" autoComplete="off" placeholder={s[k + "_set"] ? s[k] : t("set.notSet")} value={patch[k] ?? ""} onChange={(e) => set(k, e.target.value)} />
              </label>
            ))}
          </div>

          <h2 className="serif" style={{ fontSize: "var(--text-xl)", fontWeight: 400, marginTop: 32 }}>{t("set.processing")}</h2>
          <div className="settings-grid">
            <span>{t("set.whisper")}</span>
            <select className="input" value={val("whisper_model")} onChange={(e) => set("whisper_model", e.target.value)}>
              {["large-v3", "medium", "small", "base"].map((m) => <option key={m}>{m}</option>)}
            </select>
            <span>{t("set.transcriptLang")}</span>
            <select className="input" value={val("language")} onChange={(e) => set("language", e.target.value)}>
              <option value="auto">{t("set.detect")}</option><option value="en">{t("lang.en")}</option><option value="es">{t("lang.es")}</option>
            </select>
            <span>{t("set.speakers")}</span>
            <input className="input" type="number" min={0} max={6} value={val("num_speakers")} onChange={(e) => set("num_speakers", Number(e.target.value))} />
            <span>{t("set.frameEvery")}</span>
            <input className="input" type="number" min={0.5} step={0.5} value={val("frame_interval_s")} onChange={(e) => set("frame_interval_s", Number(e.target.value))} />
            <span>{t("set.maxFrames")}</span>
            <input className="input" type="number" min={0} max={60} value={val("max_frames_to_ai")} onChange={(e) => set("max_frames_to_ai", Number(e.target.value))} />
            <span>{t("set.mode")}</span>
            <select className="input" value={val("mode")} onChange={(e) => set("mode", e.target.value)}>
              <option value="transcript+frames">{t("set.mode.frames")}</option>
              <option value="video">{t("set.mode.video")}</option>
            </select>
          </div>
          <p className="disclaimer">{t("set.procNote")}</p>

          <h2 className="serif" style={{ fontSize: "var(--text-xl)", fontWeight: 400, marginTop: 32 }}>{t("set.prices")}</h2>
          <p className="muted">{rich(t("set.pricesIntro"))}</p>
          <div className="stbl-wrap"><table className="stbl">
            <thead><tr><th>{t("set.colProvider")}</th><th>{t("set.colIn")}</th><th>{t("set.colOut")}</th><th>{t("set.colImg")}</th><th>{t("set.colVid")}</th></tr></thead>
            <tbody>
              {["anthropic", "openai", "gemini"].map((p) => (
                <tr key={p}>
                  <td>{p}</td>
                  {["in", "out", "tokens_per_image", "tokens_per_video_s"].map((f) => {
                    const cur = patch.pricing?.[p]?.[f] ?? s.pricing?.[p]?.[f];
                    return <td key={f}><input className="input sm" style={{ width: 96 }} aria-label={`${p} ${f}`} inputMode="decimal" placeholder="yaml" value={cur ?? ""} onChange={(e) => setPrice(p, f, e.target.value)} /></td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table></div>
        </div>
      </div>
    </>
  );
}

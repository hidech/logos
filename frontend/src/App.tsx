import { Component, useEffect, useState, type ReactNode } from "react";
import Library from "./Library";
import VideoView from "./VideoView";
import SettingsView from "./Settings";
import { Icon, useTheme } from "./ui";
import Palette from "./Palette";
import { getLang, setLang, t, type Lang } from "./i18n";
import { api } from "./api";

type Route = { name: "lib" } | { name: "video"; id: string } | { name: "settings" };

function parse(): Route {
  const h = location.hash.replace(/^#\/?/, "");
  if (h.startsWith("v/")) return { name: "video", id: h.slice(2) };
  if (h === "settings" || h === "ajustes") return { name: "settings" };
  return { name: "lib" };
}

class Boundary extends Component<{ children: ReactNode }, { err: Error | null }> {
  state = { err: null as Error | null };
  static getDerivedStateFromError(err: Error) { return { err }; }
  render() {
    if (!this.state.err) return this.props.children;
    return (
      <div className="view" style={{ padding: "32px clamp(16px, 4vw, 48px)" }}>
        <div className="alert" role="alert" style={{ maxWidth: 720 }}>
          <div className="grow"><b>{t("boundary.title")}</b><div className="muted" style={{ marginTop: 4 }}>{t("boundary.hint", { msg: this.state.err.message })}</div></div>
          <a className="btn" href="#/" onClick={() => this.setState({ err: null })}>{t("nav.backToLibrary")}</a>
        </div>
      </div>
    );
  }
}

export function go(path: string) {
  location.hash = path;
}

export default function App() {
  const [route, setRoute] = useState<Route>(parse);
  const [lastVideo, setLastVideo] = useState<string | null>(() => localStorage.getItem("logos:last"));
  const [theme, toggleTheme] = useTheme();
  const [palette, setPalette] = useState(false);
  const [lang, setLangState] = useState<Lang>(getLang);
  // language: follow "logos:lang" events; the backend setting wins on first load (shared across browsers)
  useEffect(() => {
    const f = () => setLangState(getLang());
    addEventListener("logos:lang", f);
    api.settings().then((s) => { if (s.ui_language === "en" || s.ui_language === "es") setLang(s.ui_language); }).catch(() => {});
    return () => removeEventListener("logos:lang", f);
  }, []);
  useEffect(() => {
    const f = () => setRoute(parse());
    addEventListener("hashchange", f);
    return () => removeEventListener("hashchange", f);
  }, []);
  useEffect(() => {
    if (route.name === "video") {
      localStorage.setItem("logos:last", route.id);
      setLastVideo(route.id);
    }
  }, [route]);
  // ⌘⇧L / Ctrl+Shift+L: light / dark theme (global, in any view)
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.code === "KeyL") { e.preventDefault(); toggleTheme(); }
      else if ((e.metaKey || e.ctrlKey) && !e.shiftKey && e.code === "KeyK") { e.preventDefault(); setPalette((p) => !p); }
    };
    addEventListener("keydown", k);
    return () => removeEventListener("keydown", k);
  }, [toggleTheme]);

  const themeLabel = theme === "dark" ? t("theme.toLight") : t("theme.toDark");
  return (
    <div key={lang} className={`app${route.name === "video" ? " in-video" : ""}`}>
      <nav className="rail" aria-label={t("nav.main")}>
        <div className="logo" aria-hidden>λ</div>
        <a href="#/" aria-current={route.name === "lib" ? "page" : undefined} title={t("nav.library")} aria-label={t("nav.library")}><Icon name="library" /></a>
        <a href={lastVideo ? `#/v/${lastVideo}` : "#/"} aria-current={route.name === "video" ? "page" : undefined} title={t("nav.lastAnalysis")} aria-label={t("nav.lastAnalysis")}><Icon name="analysis" /></a>
        {/* Practice doesn't exist yet: without href it gets no focus or click */}
        <a role="link" aria-disabled="true" title={t("nav.practiceSoon")} aria-label={t("nav.practiceSoon")} className="disabled"><Icon name="mic" /></a>
        <div className="spacer" />
        <button type="button" className="rail-btn" onClick={toggleTheme} title={themeLabel} aria-label={themeLabel}><Icon name="contrast" /></button>
        <a href="#/settings" aria-current={route.name === "settings" ? "page" : undefined} title={t("nav.settings")} aria-label={t("nav.settings")}><Icon name="settings" /></a>
      </nav>
      <div className="main">
        <Boundary key={route.name === "video" ? route.id : route.name}>
          {route.name === "lib" && <Library />}
          {route.name === "video" && <VideoView key={route.id} id={route.id} />}
          {route.name === "settings" && <SettingsView />}
        </Boundary>
      </div>
      {palette && <Palette close={() => setPalette(false)} toggleTheme={toggleTheme} />}
    </div>
  );
}

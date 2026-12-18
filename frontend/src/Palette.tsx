// ⌘K palette (Linear / Raycast pattern): search debates and actions from the keyboard.
import { useEffect, useMemo, useRef, useState } from "react";
import { api, fmtT, prettyTitle, type VideoRow } from "./api";
import { ErrorBox } from "./ui";
import { quote, t } from "./i18n";

type Item = { id: string; label: string; hint?: string; run: () => void };

export default function Palette({ close, toggleTheme }: { close: () => void; toggleTheme: () => void }) {
  const [q, setQ] = useState("");
  const [i, setI] = useState(0);
  const [videos, setVideos] = useState<VideoRow[] | null>(null);
  const [err, setErr] = useState<unknown>(null);
  const inp = useRef<HTMLInputElement>(null);
  const back = useRef<Element | null>(document.activeElement);
  useEffect(() => {
    inp.current?.focus();
    api.videos().then(setVideos).catch(setErr);
    return () => { (back.current as HTMLElement | null)?.focus?.(); };
  }, []);

  const items = useMemo<Item[]>(() => {
    const go = (h: string) => () => { location.hash = h; };
    const acts: Item[] = [
      { id: "lib", label: t("pal.goLibrary"), hint: t("pal.action"), run: go("/") },
      { id: "new", label: t("pal.new"), hint: t("pal.action"), run: go("/") },
      { id: "set", label: t("pal.openSettings"), hint: t("pal.action"), run: go("/settings") },
      { id: "theme", label: t("pal.theme"), hint: "⌘⇧L", run: toggleTheme },
    ];
    const vids: Item[] = (videos ?? []).map((v) => ({ id: v.id, label: prettyTitle(v.title), hint: v.duration_s ? fmtT(v.duration_s) : t("pal.debate"), run: go(`/v/${v.id}`) }));
    const norm = (x: string) => x.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
    const n = norm(q.trim());
    return [...vids, ...acts].filter((x) => !n || norm(x.label).includes(n));
  }, [videos, q, toggleTheme]);

  const pick = (k: number) => { const it = items[k]; if (!it) return; close(); it.run(); };
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setI((x) => Math.min(items.length - 1, x + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setI((x) => Math.max(0, x - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); pick(i); }
    else if (e.key === "Escape") { e.preventDefault(); close(); }
    e.stopPropagation();
  };
  return (
    <div className="help palette" role="dialog" aria-modal="true" aria-label={t("pal.title")} onClick={close}>
      <div onClick={(e) => e.stopPropagation()} onKeyDown={onKey}>
        <label className="sr" htmlFor="pal-q">{t("pal.search")}</label>
        <input id="pal-q" ref={inp} className="input" placeholder={t("pal.placeholder")} value={q} autoComplete="off"
          role="combobox" aria-expanded="true" aria-controls="pal-list" aria-activedescendant={items[i] ? `pal-${items[i].id}` : undefined}
          onChange={(e) => { setQ(e.target.value); setI(0); }} />
        {err != null && <div style={{ marginTop: 12 }}><ErrorBox error={err} /></div>}
        <ul id="pal-list" role="listbox" aria-label={t("pal.results")}>
          {items.map((it, k) => (
            <li key={it.id} id={`pal-${it.id}`} role="option" aria-selected={k === i} onMouseEnter={() => setI(k)} onClick={() => pick(k)}>
              <span className="grow ellipsis">{it.label}</span>{it.hint && <span className="faint mono">{it.hint}</span>}
            </li>
          ))}
          {items.length === 0 && <li className="faint" aria-disabled="true">{t("pal.none", { q: quote(q) })}</li>}
        </ul>
        <p className="disclaimer" style={{ margin: "8px 0 0" }}><kbd>↑</kbd> <kbd>↓</kbd> {t("pal.move")} · <kbd>↵</kbd> {t("pal.open")} · <kbd>Esc</kbd> {t("pal.close")}</p>
      </div>
    </div>
  );
}

// Client for the local API (FastAPI on 127.0.0.1). Types mirror backend/logos/schema.py.
import { t } from "./i18n";

export type StageState = "pendiente" | "en_curso" | "hecho" | "error";
export interface StageStatus { state: StageState; seconds?: number; detail?: Record<string, unknown> | null; error?: string }
export interface Status {
  state?: "en_cola" | "procesando" | "listo" | "error";
  current?: string | null;
  error?: string | null;
  stages: Record<string, StageStatus>;
}
export interface SpeakerMeta { label: string; name: string; worldview: string; color: number; worldview_suggested?: string; name_source?: string }
export interface Meta {
  person_map?: Record<string, string>;
  analysis_outdated?: boolean;
  id: string; title: string; created: number; duration_s?: number; has_video?: boolean; language?: string;
  source: { type: string; filename?: string; url?: string };
  speakers: Record<string, SpeakerMeta>;
}
export interface VideoRow extends Meta { state?: Status["state"]; current?: string; has_analysis: boolean }
export interface Word { w: string; start: number; end: number; speaker: string }
export interface Turn { speaker: string; start: number; end: number; text: string; words: Word[] }
export interface SpeakerSignals {
  speaking_time_s: number; speaking_share: number; turns: number; words: number; wpm: number;
  interruptions_made: number; interrupted_by_others: number; longest_turn_s: number;
  pauses: { count: number; long_count: number; total_s: number; mean_s: number };
  fillers: { count: number; by_word: Record<string, number>; items: { t: number; w: string }[] };
  fillers_per_min: number; response_latency_s: number | null;
}
export interface AudioSignals {
  kind: "medido"; duration_s: number; speakers: Record<string, SpeakerSignals>;
  interruptions: { t: number; by: string; of: string; overlap_s: number }[];
  overlap_total_s: number; notes: string[];
  fairness: { balance: number | null; per_speaker: Record<string, { share: number; interruptions_made: number; interruptions_received: number; longest_turn_s: number }> };
}
export interface NvSummary { [k: string]: number | null | undefined }
export interface NvPerson {
  frames: number; presencia_pct: number; posicion_media: number[]; resumen: NvSummary; hablante?: string;
  al_hablar?: NvSummary; al_escuchar?: NvSummary;
  serie?: { t: number[]; energia_movimiento: (number | null)[]; movimiento_cabeza: (number | null)[]; contacto_visual_aprox?: (number | null)[] };
}
export interface NonverbalSignals {
  status: string; reason?: string; fps?: number; personas?: Record<string, NvPerson>;
  hablantes?: Record<string, { persona: string; metodo: string; [k: string]: unknown }>;
  senales_no_disponibles?: Record<string, string> | string[]; advertencias?: string[]; aviso?: string;
  definiciones?: Record<string, string>;
}

export interface Argument { claim: string; support: string; quote: string; t_start: number; t_end?: number | null; quote_found?: boolean }
export interface Fallacy { name: string; explanation: string; quote: string; t: number; confidence: number; quote_found?: boolean }
export interface Tactic { name: string; description: string; quote: string; t?: number | null }
export interface Evidence { type: string; description: string; t?: number | null }
export interface Moment { t: number; description: string }
export interface Steelman { thesis: string; premises: string[]; moments: Moment[] }
export interface Chapter { title: string; t_start: number; t_end: number }
export interface SpeakerAnalysis {
  speaker_id: string; display_name: string; role?: "debater" | "moderator" | "other"; worldview_tags: string[]; thesis: string;
  key_arguments: Argument[]; evidence: Evidence[]; tactics: Tactic[]; fallacies: Fallacy[];
  strongest_moment?: Moment | null; weakest_moment?: Moment | null; steelman: Steelman | null;
  counter_arguments: { target_claim: string; response: string; sources_hint: string }[];
  nonverbal_observations: { observation: string; related_signal: string; t?: number | null; label: string }[];
}
export interface QA {
  question_speaker: string; question_quote: string; question_t: number;
  answer_speaker: string; answer_quote: string; answer_t?: number | null;
  verdict: "answers" | "evades" | "answers something else"; tactic: string; confidence: number; label: string;
  question_found?: boolean; answer_found?: boolean;
}
export interface Analysis {
  topic: string; summary: string; chapters: Chapter[]; speakers: SpeakerAnalysis[]; questions: QA[];
  lessons: { title: string; why: string; drill: string; t?: number | null }[];
}
export interface AnalysisReport {
  provider: string; model: string; mode: string; is_example: boolean; created: number; seconds: number;
  provider_meta: Record<string, unknown>; analysis: Analysis;
}
export interface Report {
  meta: Meta; status: Status; turns: Turn[];
  signals: { audio: AudioSignals | Record<string, never>; nonverbal: NonverbalSignals | Record<string, never> };
  frames: { t: number; file: string }[];
  analyses: { file: string; provider: string; model: string; created: number; is_example: boolean }[];
  analysis: AnalysisReport | null;
}
export interface ProviderInfo {
  name: string; label: string; capabilities: string[]; available: boolean; reason: string;
  sends_data_out: boolean; models?: string[];
}
export interface Estimate { input_tokens: number; output_tokens: number; usd: number | null; prices_known: boolean; formula: string; note: string }
export type Settings = Record<string, any>;

/** API error with its kind: "red" (no server), "no_existe" (404) or "http" (any other status). */
export class ApiError extends Error {
  constructor(message: string, public kind: "red" | "no_existe" | "http", public status = 0) { super(message); }
}

async function j<T>(r: Promise<Response>): Promise<T> {
  let res: Response;
  try {
    res = await r;
  } catch {
    throw new ApiError(t("err.noServer"), "red");
  }
  if (!res.ok) {
    let msg = t("err.status", { status: res.status });
    try { const d = (await res.json()).detail; if (typeof d === "string") msg = d; } catch { /* sin cuerpo */ }
    throw new ApiError(msg, res.status === 404 ? "no_existe" : "http", res.status);
  }
  return res.json();
}

/** Readable text for an error, never the raw browser message ("Failed to fetch"). */
export function humanError(e: unknown): { title: string; hint: string; kind: ApiError["kind"] } {
  if (e instanceof ApiError) {
    if (e.kind === "red") return { kind: "red", title: t("err.noServer"), hint: t("err.noServerHint") };
    if (e.kind === "no_existe") return { kind: "no_existe", title: t("err.notFound"), hint: t("err.notFoundHint") };
    return { kind: "http", title: t("err.server"), hint: e.message };
  }
  const msg = e instanceof Error ? e.message : String(e);
  if (/failed to fetch|networkerror|load failed/i.test(msg)) return { kind: "red", title: t("err.noServer"), hint: t("err.noServerHint") };
  return { kind: "http", title: t("err.generic"), hint: msg };
}

/** Readable title: if the title is a raw file name ("synthetic_debate"), clean it up. */
export function prettyTitle(title: string | undefined | null): string {
  const t = (title ?? "").trim();
  if (!t || /\s/.test(t) || !/[_\-.]/.test(t)) return t;
  const clean = t.replace(/\.[a-z0-9]{2,4}$/i, "").replace(/[_\-.]+/g, " ").trim();
  return clean.charAt(0).toUpperCase() + clean.slice(1);
}

export const api = {
  stages: () => j<{ id: string; label: string }[]>(fetch("/api/stages")),
  videos: () => j<VideoRow[]>(fetch("/api/videos")),
  report: (id: string, file?: string) => j<Report>(fetch(`/api/videos/${id}/report${file ? `?file=${encodeURIComponent(file)}` : ""}`)),
  upload: (file: File, title = "", onProgress?: (p: number) => void, numSpeakers?: number, provider?: string) =>
    new Promise<{ id: string }>((resolve, reject) => {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", title);
      if (numSpeakers != null) fd.append("num_speakers", String(numSpeakers));
      if (provider) fd.append("provider", provider);
      const x = new XMLHttpRequest();
      x.open("POST", "/api/videos");
      x.upload.onprogress = (e) => e.lengthComputable && onProgress?.(e.loaded / e.total);
      x.onload = () => (x.status < 300 ? resolve(JSON.parse(x.responseText)) : reject(new Error(safeDetail(x.responseText))));
      x.onerror = () => reject(new ApiError(t("err.noServer"), "red"));
      x.send(fd);
    }),
  fromUrl: (url: string, provider?: string, num_speakers?: number) => j<{ id: string }>(fetch("/api/videos/url", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url, provider, num_speakers }) })),
  remove: (id: string) => j(fetch(`/api/videos/${id}`, { method: "DELETE" })),
  retry: (id: string) => j(fetch(`/api/videos/${id}/retry`, { method: "POST" })),
  analyze: (id: string, provider: string, model?: string, mode?: string) =>
    j(fetch(`/api/videos/${id}/analyze`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ provider, model, mode }) })),
  patchSpeaker: (id: string, sid: string, body: Partial<SpeakerMeta>) =>
    j<Record<string, SpeakerMeta>>(fetch(`/api/videos/${id}/speakers/${sid}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })),
  estimate: (id: string, provider: string, mode = "transcript+frames") =>
    j<Estimate>(fetch(`/api/videos/${id}/estimate?provider=${encodeURIComponent(provider)}&mode=${encodeURIComponent(mode)}`)),
  providers: () => j<ProviderInfo[]>(fetch("/api/providers")),
  settings: () => j<Settings>(fetch("/api/settings")),
  saveSettings: (patch: Settings) => j<Settings>(fetch("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(patch) })),
  personMap: (id: string, map: Record<string, string>) =>
    j(fetch(`/api/videos/${id}/person_map`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(map) })),
  mediaUrl: (id: string) => `/api/videos/${id}/media`,
  frameUrl: (id: string, file: string) => `/api/videos/${id}/frames/${file}`,
  argdownUrl: (id: string) => `/api/videos/${id}/export.argdown`,
};

function safeDetail(t: string) {
  try { return JSON.parse(t).detail ?? t; } catch { return t || "Error"; }
}

export function fmtT(t: number | null | undefined): string {
  if (t == null || isNaN(t)) return "--:--";
  const s = Math.max(0, Math.floor(t));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), ss = s % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(ss).padStart(2, "0")}` : `${String(m).padStart(2, "0")}:${String(ss).padStart(2, "0")}`;
}

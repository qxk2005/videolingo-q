export interface Env {
  RELAY_ROOM: DurableObjectNamespace;
  RELAY_TOKEN?: string;
}

export type ClientRole = "mac" | "ios";

export const ALLOWED_COMMAND_ACTIONS = new Set<string>([
  "refresh_state",
  "download_video",
  "delete_video",
  "start_subtitle",
  "reapply_terms",
  "reset_subtitles",
  "archive_history",
  "start_dubbing",
  "save_speakers",
  "delete_dubbing",
  "start_one_shot",
  "stop_task",
  "clear_error",
  "fetch_asset",
]);

export const ALLOWED_ASSET_MIME_TYPES = new Set<string>([
  "image/jpeg",
  "image/png",
  "image/webp",
  "audio/mpeg",
  "audio/wav",
  "audio/mp4",
  "audio/x-m4a",
]);

export const MAX_ASSET_BYTES = Math.floor(1.5 * 1024 * 1024); // 1.5 MB
export const MAX_COMMANDS_KEPT = 50;

export interface RelayAttachment {
  role: ClientRole;
  connectedAt: number;
}

export interface WireMessage {
  type: string;
  id?: string;
  action?: string;
  payload?: Record<string, unknown>;
  snapshot?: Record<string, unknown>;
  lines?: string[];
  ok?: boolean;
  status?: number | string;
  data?: unknown;
  error?: string;
  mac_online?: boolean;
  last_seen_at?: number | null;
  key?: string;
  updated_at?: number;
  ts?: number;
  [k: string]: unknown;
}

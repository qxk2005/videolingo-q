import { DurableObject } from "cloudflare:workers";
import {
  ALLOWED_ASSET_MIME_TYPES,
  ALLOWED_COMMAND_ACTIONS,
  type ClientRole,
  type Env,
  MAX_ASSET_BYTES,
  MAX_COMMANDS_KEPT,
  type RelayAttachment,
  type WireMessage,
} from "./types";

const SAFE_ASSET_KEY_RE = /^[a-zA-Z0-9._-]{1,128}$/;

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}

function getAttachment(ws: WebSocket): RelayAttachment | null {
  try {
    const raw = ws.deserializeAttachment() as Partial<RelayAttachment> | null;
    if (raw && (raw.role === "mac" || raw.role === "ios")) {
      return {
        role: raw.role,
        connectedAt: typeof raw.connectedAt === "number" ? raw.connectedAt : 0,
      };
    }
  } catch {
    // 忽略异常 attachment
  }
  return null;
}

function safeSend(ws: WebSocket, msg: WireMessage): boolean {
  try {
    ws.send(JSON.stringify(msg));
    return true;
  } catch {
    return false;
  }
}

export class RelayRoom extends DurableObject<Env> {
  private sql: SqlStorage;

  constructor(ctx: DurableObjectState, env: Env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;

    ctx.blockConcurrencyWhile(async () => {
      this.sql.exec(`
        CREATE TABLE IF NOT EXISTS kv_store (
          key TEXT PRIMARY KEY,
          value TEXT NOT NULL,
          updated_at INTEGER NOT NULL
        );
      `);
      this.sql.exec(`
        CREATE TABLE IF NOT EXISTS commands (
          id TEXT PRIMARY KEY,
          action TEXT NOT NULL,
          payload TEXT NOT NULL,
          status TEXT NOT NULL,
          result TEXT,
          created_at INTEGER NOT NULL,
          updated_at INTEGER NOT NULL
        );
      `);
      this.sql.exec(`
        CREATE TABLE IF NOT EXISTS assets (
          key TEXT PRIMARY KEY,
          content_type TEXT NOT NULL,
          data BLOB NOT NULL,
          updated_at INTEGER NOT NULL
        );
      `);
    });
  }

  private getKV(key: string): string | null {
    const rows = this.sql.exec<{ value: string }>(
      "SELECT value FROM kv_store WHERE key = ? LIMIT 1",
      key
    ).toArray();
    return rows.length > 0 ? rows[0].value : null;
  }

  private setKV(key: string, value: string, now = Date.now()): void {
    this.sql.exec(
      `INSERT INTO kv_store (key, value, updated_at)
       VALUES (?, ?, ?)
       ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at`,
      key,
      value,
      now
    );
  }

  private getLastSeenAt(): number | null {
    const raw = this.getKV("last_seen_at");
    if (!raw) return null;
    const n = Number(raw);
    return Number.isFinite(n) && n > 0 ? n : null;
  }

  private setLastSeenAt(ts = Date.now()): void {
    this.setKV("last_seen_at", String(ts), ts);
  }

  private getCachedSnapshot(): Record<string, unknown> | null {
    const raw = this.getKV("state_snapshot");
    if (!raw) return null;
    try {
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : null;
    } catch {
      return null;
    }
  }

  private getSocketsByRole(role: ClientRole): WebSocket[] {
    return this.ctx.getWebSockets(role).filter((ws) => ws.readyState === WebSocket.READY_STATE_OPEN);
  }

  private isMacOnline(): boolean {
    return this.getSocketsByRole("mac").length > 0;
  }

  private broadcastToRole(role: ClientRole, msg: WireMessage): void {
    const sockets = this.getSocketsByRole(role);
    for (const ws of sockets) {
      safeSend(ws, msg);
    }
  }

  private broadcastPresence(macOnline: boolean): void {
    this.broadcastToRole("ios", {
      type: "presence",
      mac_online: macOnline,
      last_seen_at: this.getLastSeenAt(),
      ts: Date.now(),
    });
  }

  private pruneCommands(): void {
    this.sql.exec(
      `DELETE FROM commands WHERE id NOT IN (
         SELECT id FROM commands ORDER BY created_at DESC LIMIT ?
       )`,
      MAX_COMMANDS_KEPT
    );
  }

  private upsertCommand(
    id: string,
    action: string,
    payload: Record<string, unknown>,
    status: string,
    result: Record<string, unknown> | null = null
  ): void {
    const now = Date.now();
    this.sql.exec(
      `INSERT INTO commands (id, action, payload, status, result, created_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)
       ON CONFLICT(id) DO UPDATE SET
         status = excluded.status,
         result = COALESCE(excluded.result, commands.result),
         updated_at = excluded.updated_at`,
      id,
      action,
      JSON.stringify(payload),
      status,
      result ? JSON.stringify(result) : null,
      now,
      now
    );
    this.pruneCommands();
  }

  private dispatchCommandToMac(
    id: string,
    action: string,
    payload: Record<string, unknown>
  ): { forwarded: boolean; macOnline: boolean; error?: string } {
    if (!ALLOWED_COMMAND_ACTIONS.has(action)) {
      return { forwarded: false, macOnline: this.isMacOnline(), error: `不支持的指令: ${action}` };
    }

    const macSockets = this.getSocketsByRole("mac");
    if (macSockets.length === 0) {
      const offlineResult: Record<string, unknown> = {
        type: "command_result",
        id,
        action,
        ok: false,
        status: 503,
        error: "Mac 端当前离线",
        ts: Date.now(),
      };
      this.upsertCommand(id, action, payload, "failed", offlineResult);
      return { forwarded: false, macOnline: false, error: "Mac 端当前离线" };
    }

    this.upsertCommand(id, action, payload, "dispatched");
    const wire: WireMessage = {
      type: "command",
      id,
      action,
      payload,
      ts: Date.now(),
    };
    let sent = false;
    for (const ws of macSockets) {
      if (safeSend(ws, wire)) {
        sent = true;
      }
    }
    if (!sent) {
      const failResult: Record<string, unknown> = {
        type: "command_result",
        id,
        action,
        ok: false,
        status: 503,
        error: "向 Mac 端转发指令失败",
        ts: Date.now(),
      };
      this.upsertCommand(id, action, payload, "failed", failResult);
      return { forwarded: false, macOnline: false, error: "向 Mac 端转发指令失败" };
    }
    return { forwarded: true, macOnline: true };
  }

  async fetch(request: Request): Promise<Response> {
    const url = new URL(request.url);
    const path = url.pathname;

    // WebSocket 连接入口
    if (path === "/ws") {
      if (request.headers.get("Upgrade")?.toLowerCase() !== "websocket") {
        return jsonResponse({ ok: false, error: "需要 WebSocket Upgrade 请求" }, 426);
      }
      const rawRole = (url.searchParams.get("role") || "").toLowerCase();
      if (rawRole !== "mac" && rawRole !== "ios") {
        return jsonResponse({ ok: false, error: "无效的 role 参数，仅支持 mac 或 ios" }, 400);
      }
      const role: ClientRole = rawRole;

      // 若是新的 Mac 连接，先关闭旧的 Mac 连接，保留最新单一在线会话
      if (role === "mac") {
        const oldMacSockets = this.ctx.getWebSockets("mac");
        for (const oldWs of oldMacSockets) {
          try {
            oldWs.close(4001, "被新的 Mac 端连接替换");
          } catch {
            // 忽略
          }
        }
      }

      const pair = new WebSocketPair();
      const client = pair[0];
      const server = pair[1];
      const now = Date.now();

      this.ctx.acceptWebSocket(server, [role]);
      const attachment: RelayAttachment = { role, connectedAt: now };
      server.serializeAttachment(attachment);

      if (role === "mac") {
        this.setLastSeenAt(now);
        safeSend(server, {
          type: "hello",
          role: "mac",
          mac_online: true,
          last_seen_at: now,
          ts: now,
        });
        this.broadcastPresence(true);
      } else {
        const macOnline = this.isMacOnline();
        const lastSeenAt = this.getLastSeenAt();
        safeSend(server, {
          type: "hello",
          role: "ios",
          mac_online: macOnline,
          last_seen_at: lastSeenAt,
          ts: now,
        });
        safeSend(server, {
          type: "presence",
          mac_online: macOnline,
          last_seen_at: lastSeenAt,
          ts: now,
        });
        const cachedSnapshot = this.getCachedSnapshot();
        if (cachedSnapshot) {
          safeSend(server, {
            type: "state_snapshot",
            snapshot: cachedSnapshot,
            cached: true,
            ts: now,
          });
        }
      }

      return new Response(null, { status: 101, webSocket: client });
    }

    // REST 兜底：读取当前状态快照
    if (path === "/state" && request.method === "GET") {
      return jsonResponse({
        ok: true,
        mac_online: this.isMacOnline(),
        last_seen_at: this.getLastSeenAt(),
        snapshot: this.getCachedSnapshot(),
      });
    }

    // REST 兜底：下发指令
    if (path === "/command" && request.method === "POST") {
      let body: Record<string, unknown>;
      try {
        body = (await request.json()) as Record<string, unknown>;
      } catch {
        return jsonResponse({ ok: false, error: "请求体不是合法 JSON" }, 400);
      }
      const action = typeof body.action === "string" ? body.action.trim() : "";
      if (!ALLOWED_COMMAND_ACTIONS.has(action)) {
        return jsonResponse({ ok: false, error: `不支持的指令: ${action}` }, 400);
      }
      const id =
        typeof body.id === "string" && body.id.trim().length > 0
          ? body.id.trim()
          : crypto.randomUUID();
      const payload =
        body.payload && typeof body.payload === "object" && !Array.isArray(body.payload)
          ? (body.payload as Record<string, unknown>)
          : {};

      const dispatched = this.dispatchCommandToMac(id, action, payload);
      if (!dispatched.forwarded) {
        return jsonResponse(
          {
            ok: false,
            id,
            action,
            status: "failed",
            mac_online: dispatched.macOnline,
            error: dispatched.error || "指令转发失败",
          },
          503
        );
      }
      return jsonResponse({
        ok: true,
        id,
        action,
        status: "dispatched",
        mac_online: true,
      });
    }

    // REST 兜底：查询单条指令结果
    if (path.startsWith("/command/") && request.method === "GET") {
      const id = decodeURIComponent(path.slice("/command/".length)).trim();
      if (!id) {
        return jsonResponse({ ok: false, error: "缺少指令 ID" }, 400);
      }
      const rows = this.sql.exec<{
        id: string;
        action: string;
        status: string;
        result: string | null;
        created_at: number;
        updated_at: number;
      }>(
        "SELECT id, action, status, result, created_at, updated_at FROM commands WHERE id = ? LIMIT 1",
        id
      ).toArray();
      if (rows.length === 0) {
        return jsonResponse({ ok: false, error: "未找到该指令" }, 404);
      }
      const row = rows[0];
      let parsedResult: unknown = null;
      if (row.result) {
        try {
          parsedResult = JSON.parse(row.result);
        } catch {
          parsedResult = row.result;
        }
      }
      return jsonResponse({
        ok: true,
        id: row.id,
        action: row.action,
        status: row.status,
        result: parsedResult,
        created_at: row.created_at,
        updated_at: row.updated_at,
      });
    }

    // 上传小型二进制资源（封面图 / 说话人原声切片）
    if (path === "/asset" && request.method === "PUT") {
      const key = (url.searchParams.get("key") || "").trim();
      if (!SAFE_ASSET_KEY_RE.test(key)) {
        return jsonResponse({ ok: false, error: "非法资源 key" }, 400);
      }
      const rawContentType = (request.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
      if (!ALLOWED_ASSET_MIME_TYPES.has(rawContentType)) {
        return jsonResponse({ ok: false, error: `不支持的资源类型: ${rawContentType}` }, 415);
      }
      const contentLenHeader = Number(request.headers.get("Content-Length") || "0");
      if (contentLenHeader > MAX_ASSET_BYTES) {
        return jsonResponse({ ok: false, error: "资源大小超过 1.5 MB 上限" }, 413);
      }
      const data = await request.arrayBuffer();
      if (data.byteLength === 0) {
        return jsonResponse({ ok: false, error: "资源内容为空" }, 400);
      }
      if (data.byteLength > MAX_ASSET_BYTES) {
        return jsonResponse({ ok: false, error: "资源大小超过 1.5 MB 上限" }, 413);
      }
      const now = Date.now();
      this.sql.exec(
        `INSERT INTO assets (key, content_type, data, updated_at)
         VALUES (?, ?, ?, ?)
         ON CONFLICT(key) DO UPDATE SET
           content_type = excluded.content_type,
           data = excluded.data,
           updated_at = excluded.updated_at`,
        key,
        rawContentType,
        data,
        now
      );
      this.broadcastToRole("ios", {
        type: "asset_ready",
        key,
        content_type: rawContentType,
        size: data.byteLength,
        updated_at: now,
      });
      return jsonResponse({ ok: true, key, size: data.byteLength, updated_at: now });
    }

    // 读取缓存二进制资源
    if (path === "/asset" && request.method === "GET") {
      const key = (url.searchParams.get("key") || "").trim();
      if (!SAFE_ASSET_KEY_RE.test(key)) {
        return jsonResponse({ ok: false, error: "非法资源 key" }, 400);
      }
      const rows = this.sql.exec<{
        content_type: string;
        data: ArrayBuffer;
        updated_at: number;
      }>("SELECT content_type, data, updated_at FROM assets WHERE key = ? LIMIT 1", key).toArray();
      if (rows.length === 0) {
        return jsonResponse({ ok: false, error: "资源不存在" }, 404);
      }
      const row = rows[0];
      return new Response(row.data, {
        status: 200,
        headers: {
          "Content-Type": row.content_type,
          "Cache-Control": "no-store",
          "X-Asset-Updated-At": String(row.updated_at),
        },
      });
    }

    return jsonResponse({ ok: false, error: "Not Found" }, 404);
  }

  async webSocketMessage(ws: WebSocket, message: string | ArrayBuffer): Promise<void> {
    if (typeof message !== "string") {
      safeSend(ws, { type: "error", error: "仅支持 JSON 文本帧" });
      return;
    }

    let msg: WireMessage;
    try {
      const parsed = JSON.parse(message);
      if (!parsed || typeof parsed !== "object") {
        throw new Error("invalid");
      }
      msg = parsed as WireMessage;
    } catch {
      safeSend(ws, { type: "error", error: "JSON 解析失败" });
      return;
    }

    const attachment = getAttachment(ws);
    if (!attachment) {
      safeSend(ws, { type: "error", error: "连接角色丢失" });
      return;
    }

    const now = Date.now();
    const role = attachment.role;

    if (msg.type === "ping") {
      if (role === "mac") {
        this.setLastSeenAt(now);
      }
      safeSend(ws, { type: "pong", ts: now });
      return;
    }

    if (role === "mac") {
      this.setLastSeenAt(now);

      if (msg.type === "state_snapshot") {
        const snapshot = msg.snapshot && typeof msg.snapshot === "object" ? msg.snapshot : null;
        if (!snapshot) {
          safeSend(ws, { type: "error", error: "state_snapshot 缺少 snapshot 字段" });
          return;
        }
        this.setKV("state_snapshot", JSON.stringify(snapshot), now);
        this.broadcastToRole("ios", {
          type: "state_snapshot",
          snapshot,
          cached: false,
          ts: now,
        });
        return;
      }

      if (msg.type === "log_batch") {
        const lines = Array.isArray(msg.lines)
          ? msg.lines.filter((l): l is string => typeof l === "string").slice(-100)
          : [];
        if (lines.length > 0) {
          this.broadcastToRole("ios", {
            type: "log_batch",
            lines,
            ts: now,
          });
        }
        return;
      }

      if (msg.type === "command_result") {
        const id = typeof msg.id === "string" ? msg.id.trim() : "";
        const action = typeof msg.action === "string" ? msg.action.trim() : "";
        if (id) {
          const status = msg.ok ? "completed" : "failed";
          this.upsertCommand(id, action, {}, status, msg);
        }
        this.broadcastToRole("ios", { ...msg, ts: now });
        return;
      }

      return;
    }

    // role === "ios"
    if (msg.type === "request_state") {
      const macSockets = this.getSocketsByRole("mac");
      for (const macWs of macSockets) {
        safeSend(macWs, { type: "request_state", ts: now });
      }
      const cached = this.getCachedSnapshot();
      if (cached) {
        safeSend(ws, {
          type: "state_snapshot",
          snapshot: cached,
          cached: macSockets.length === 0,
          ts: now,
        });
      }
      return;
    }

    if (msg.type === "command") {
      const action = typeof msg.action === "string" ? msg.action.trim() : "";
      const id =
        typeof msg.id === "string" && msg.id.trim().length > 0
          ? msg.id.trim()
          : crypto.randomUUID();
      const payload =
        msg.payload && typeof msg.payload === "object" && !Array.isArray(msg.payload)
          ? (msg.payload as Record<string, unknown>)
          : {};

      const dispatched = this.dispatchCommandToMac(id, action, payload);
      if (!dispatched.forwarded) {
        safeSend(ws, {
          type: "command_result",
          id,
          action,
          ok: false,
          status: dispatched.macOnline ? 400 : 503,
          error: dispatched.error || "指令发送失败",
          ts: now,
        });
        return;
      }

      safeSend(ws, {
        type: "command_ack",
        id,
        action,
        status: "dispatched",
        ts: now,
      });
      return;
    }
  }

  async webSocketClose(ws: WebSocket, code: number, _reason: string, _wasClean: boolean): Promise<void> {
    const attachment = getAttachment(ws);
    try {
      ws.close(code === 1005 || code === 1006 ? 1000 : code, "Closed");
    } catch {
      // 已关闭
    }
    if (attachment?.role === "mac") {
      const stillOpen = this.ctx
        .getWebSockets("mac")
        .some((s) => s !== ws && s.readyState === WebSocket.READY_STATE_OPEN);
      if (!stillOpen) {
        this.broadcastPresence(false);
      }
    }
  }

  async webSocketError(ws: WebSocket, _error: unknown): Promise<void> {
    const attachment = getAttachment(ws);
    try {
      ws.close(1011, "WebSocket error");
    } catch {
      // 忽略
    }
    if (attachment?.role === "mac") {
      const stillOpen = this.ctx
        .getWebSockets("mac")
        .some((s) => s !== ws && s.readyState === WebSocket.READY_STATE_OPEN);
      if (!stillOpen) {
        this.broadcastPresence(false);
      }
    }
  }
}

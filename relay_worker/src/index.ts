import { RelayRoom } from "./relay_room";
import type { Env } from "./types";

export { RelayRoom };

const ROOM_ID_RE = /^[a-zA-Z0-9_-]{1,64}$/;

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}

function timingSafeEqual(a: string, b: string): boolean {
  const enc = new TextEncoder();
  const ab = enc.encode(a);
  const bb = enc.encode(b);
  const maxLen = Math.max(ab.length, bb.length);
  let diff = ab.length ^ bb.length;
  for (let i = 0; i < maxLen; i++) {
    diff |= (ab[i] ?? 0) ^ (bb[i] ?? 0);
  }
  return diff === 0;
}

function extractToken(request: Request, url: URL): string {
  const auth = request.headers.get("Authorization") || "";
  if (auth.toLowerCase().startsWith("bearer ")) {
    return auth.slice(7).trim();
  }
  return (url.searchParams.get("token") || "").trim();
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    // 公开健康检查接口
    if (url.pathname === "/health" && request.method === "GET") {
      return json({
        ok: true,
        service: "videolingo-remote-relay",
        version: "1.0.0",
      });
    }

    if (!url.pathname.startsWith("/api/")) {
      return json({ ok: false, error: "Not Found" }, 404);
    }

    // 强校验 RELAY_TOKEN
    const expectedToken = (env.RELAY_TOKEN || "").trim();
    if (!expectedToken) {
      return json(
        { ok: false, error: "服务端尚未配置 RELAY_TOKEN Secret，请先运行 wrangler secret put RELAY_TOKEN" },
        503
      );
    }

    const providedToken = extractToken(request, url);
    if (!providedToken || !timingSafeEqual(providedToken, expectedToken)) {
      return json({ ok: false, error: "未授权：访问令牌无效" }, 401);
    }

    const rawRoom = (url.searchParams.get("room") || "default").trim();
    const room = rawRoom || "default";
    if (!ROOM_ID_RE.test(room)) {
      return json({ ok: false, error: "无效的 room 参数" }, 400);
    }

    const subPath = url.pathname.slice("/api".length) || "/";
    const forwardUrl = new URL(url.toString());
    forwardUrl.pathname = subPath;
    forwardUrl.searchParams.delete("token");

    const id = env.RELAY_ROOM.idFromName(room);
    const stub = env.RELAY_ROOM.get(id);
    const forwardReq = new Request(forwardUrl.toString(), request);
    return stub.fetch(forwardReq);
  },
};

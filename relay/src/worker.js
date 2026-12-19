// Cloudflare Worker relay for 1xbet.com
// Modes:
//  a. PREFIX:  /r/<urlencoded absolute url>  -> fetch target
//  b. PROXY:   absolute-form request.url (Chrome --proxy-server) -> fetch target
//  c. WEBSOCKET: Upgrade:websocket -> pipe to target ws/wss via WebSocketPair
//  d. Host allowlist: (^|\.)1xbet\.com$ only, else 403 JSON
//  e. REWRITE: ?rewrite=1 rewrites mm.1xbet.com / https://1xbet.com strings in html/js/css

const ALLOW_RE = /(^|\.)1xbet\.com$/;

const HOP_BY_HOP = new Set([
  "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
  "te", "trailer", "transfer-encoding", "upgrade", "host",
]);

function cleanHeaders(headers, drop = []) {
  const out = new Headers();
  for (const [k, v] of headers) {
    const lk = k.toLowerCase();
    if (HOP_BY_HOP.has(lk) || drop.includes(lk)) continue;
    out.append(k, v);
  }
  return out;
}

function jsonError(msg, status) {
  return new Response(JSON.stringify({ error: msg }), {
    status,
    headers: { "content-type": "application/json" },
  });
}

function allowedHost(host) {
  if (!host) return false;
  // strip port
  const h = host.split(":")[0].toLowerCase();
  return ALLOW_RE.test(h);
}

function rewriteBody(text, workerOrigin) {
  // Replace absolute 1xbet URLs with worker-relative forms so the SPA
  // reconnects through the worker.
  let out = text;
  out = out.split("https://mm.1xbet.com").join(workerOrigin + "/r/https%3A%2F%2Fmm.1xbet.com");
  out = out.split("http://mm.1xbet.com").join(workerOrigin + "/r/http%3A%2F%2Fmm.1xbet.com");
  out = out.split("mm.1xbet.com").join(workerOrigin + "/r/https%3A%2F%2Fmm.1xbet.com");
  out = out.split("https://1xbet.com").join(workerOrigin + "/r/https%3A%2F%2F1xbet.com");
  out = out.split("http://1xbet.com").join(workerOrigin + "/r/http%3A%2F%2F1xbet.com");
  return out;
}

async function rewriteResponse(resp, workerOrigin) {
  const ct = (resp.headers.get("content-type") || "").toLowerCase();
  const isTexty =
    ct.includes("text/html") ||
    ct.includes("javascript") ||
    ct.includes("ecmascript") ||
    ct.includes("css");
  if (!isTexty) return resp;
  const text = await resp.text();
  const rewritten = rewriteBody(text, workerOrigin);
  const headers = new Headers(resp.headers);
  headers.set("content-length", String(new TextEncoder().encode(rewritten).length));
  // strip set-cookie? keep; cookies domain may mismatch but harmless here
  return new Response(rewritten, { status: resp.status, statusText: resp.statusText, headers });
}

async function handleWebSocket(request, targetUrl) {
  const pair = new WebSocketPair();
  const [client, server] = Object.values(pair);
  server.accept();

  const u = new URL(targetUrl);
  if (u.protocol === "http:") u.protocol = "ws:";
  if (u.protocol === "https:") u.protocol = "wss:";

  // forward cookies/origin from the client request to the target
  const h = {};
  const cookie = request.headers.get("cookie");
  if (cookie) h.cookie = cookie;
  const origin = request.headers.get("origin");
  if (origin) h.origin = origin;
  const proto = request.headers.get("sec-websocket-protocol");
  const urlStr = u.toString();
  if (!h.origin) h.origin = u.origin; // URL normalizes wss->https for Origin
  const variants = [
    () => new WebSocket(urlStr, proto ? { headers: h, protocol: proto } : { headers: h }),
    () => new WebSocket(urlStr),
  ];
  let target = null;
  const errs = [];
  for (const v of variants) {
    try { target = v(); break; } catch (e) { errs.push((e && e.message ? e.message : String(e)).slice(0, 35)); }
  }
  if (!target) {
    server.close(1011, ("allfail:" + errs.join(" | ")).slice(0, 120));
    return new Response(null, { status: 101, webSocket: client });
  }
  // NOTE: no target.accept() — outbound sockets from new WebSocket() auto-connect;
  // accept() is only for WebSocketPair server sockets and throws 1101 otherwise.

  target.addEventListener("message", (ev) => {
    try { server.send(ev.data); } catch (_) {}
  });
  target.addEventListener("close", (ev) => {
    try { server.close(ev.code, ev.reason); } catch (_) {}
  });
  target.addEventListener("error", () => {
    try { server.close(1011, "target ws error"); } catch (_) {}
  });

  server.addEventListener("message", (ev) => {
    try { target.send(ev.data); } catch (_) {}
  });
  server.addEventListener("close", (ev) => {
    try { target.close(ev.code, ev.reason); } catch (_) {}
  });
  server.addEventListener("error", () => {
    try { target.close(1011, "client ws error"); } catch (_) {}
  });

  return new Response(null, { status: 101, webSocket: client });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const workerOrigin = url.origin;
    const rewrite = url.searchParams.get("rewrite") === "1";

    let targetUrl = null;
    let targetHost = null;

    if (url.pathname.startsWith("/r/")) {
      // PREFIX mode
      const encoded = url.pathname.slice(3);
      try {
        targetUrl = decodeURIComponent(encoded);
      } catch (e) {
        return jsonError("bad url encoding", 400);
      }
      // strip our own query params from target
      const tu = new URL(targetUrl);
      tu.searchParams.delete("rewrite");
      targetUrl = tu.toString();
      targetHost = tu.hostname;
    } else {
      // PROXY mode: request.url is absolute-form (Chrome --proxy-server)
      targetUrl = request.url;
      targetHost = url.hostname;
    }

    let parsed;
    try {
      parsed = new URL(targetUrl);
    } catch (e) {
      return jsonError("invalid target url: " + targetUrl, 400);
    }

    if (!allowedHost(targetHost)) {
      return jsonError("host not allowed: " + targetHost + " (only *.1xbet.com)", 403);
    }

    // WebSocket upgrade
    const upgrade = (request.headers.get("upgrade") || "").toLowerCase();
    if (upgrade === "websocket") {
      try {
        return await handleWebSocket(request, targetUrl);
      } catch (e) {
        const msg = (e && e.message) ? e.message : String(e);
        const stack = String((e && e.stack) || "").split("\n").slice(0, 4).join(" ~ ");
        return new Response("ERR1101: " + msg.slice(0, 150) + " || " + stack.slice(0, 300), { status: 500 });
      }
    }

    // Forward request
    const fwdHeaders = cleanHeaders(request.headers, ["accept-encoding"]);
    // keep accept-encoding off so we can rewrite text bodies; but for
    // non-rewrite path keep original encoding:
    if (!rewrite) {
      const ae = request.headers.get("accept-encoding");
      if (ae) fwdHeaders.set("accept-encoding", ae);
    }

    let resp;
    try {
      resp = await fetch(targetUrl, {
        method: request.method,
        headers: fwdHeaders,
        body: ["GET", "HEAD"].includes(request.method) ? undefined : request.body,
        redirect: "follow",
      });
    } catch (e) {
      return jsonError("fetch failed: " + e.message, 502);
    }

    if (rewrite) {
      resp = await rewriteResponse(resp, workerOrigin);
    }

    const outHeaders = cleanHeaders(resp.headers, ["content-encoding"]);
    if (rewrite) {
      outHeaders.delete("content-length");
    }
    return new Response(resp.body, {
      status: resp.status,
      statusText: resp.statusText,
      headers: outHeaders,
    });
  },
};
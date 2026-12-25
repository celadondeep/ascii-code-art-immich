const MAX_WISHES = 60;
const MAX_BODY_BYTES = 4096;
const EDIT_WINDOW_SECONDS = 3600; // 1 hour edit window for creator's own bubble
const MP3_KEY = "last-christmas.mp3";
const ALLOWED_COLORS = new Set([
  "gold", "ruby", "ice", "emerald", "magenta", "pearl",
  "amber", "sapphire", "violet", "mint", "rose", "coral", "turquoise", "silver",
]);

const PREVIEW_BOT_RE = /facebookexternalhit|facebot|meta-externalagent|meta-externalfetcher|messenger|whatsapp|viber|telegrambot|twitterbot|discordbot|linkedinbot|slackbot|skypeuripreview|applebot|cfnetwork/i;

function escapeHtmlAttr(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function buildPreviewHtml(pageUrl) {
  const safeUrl = escapeHtmlAttr(pageUrl);
  const imgUrl = "https://kaledos.pcblit.lt/og-sventem.jpg";
  return `<!doctype html>
<html lang="lt" prefix="og: https://ogp.me/ns#">
<head>
  <meta charset="utf-8" />
  <title>Su šventėm! 🎁</title>
  <meta name="description" content="Nuoširdūs linkėjimai gražiausių švenčių proga ✨" />
  <meta property="og:type" content="website" />
  <meta property="og:locale" content="lt_LT" />
  <meta property="og:url" content="${safeUrl}" />
  <meta property="og:site_name" content="Su šventėm!" />
  <meta property="og:title" content="Su šventėm! 🎁" />
  <meta property="og:description" content="Nuoširdūs linkėjimai gražiausių švenčių proga ✨" />
  <meta property="og:image" content="${imgUrl}" />
  <meta property="og:image:url" content="${imgUrl}" />
  <meta property="og:image:secure_url" content="${imgUrl}" />
  <meta property="og:image:type" content="image/jpeg" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:image:alt" content="Su šventėm!" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="Su šventėm! 🎁" />
  <meta name="twitter:description" content="Nuoširdūs linkėjimai gražiausių švenčių proga ✨" />
  <meta name="twitter:image" content="${imgUrl}" />
</head>
<body><h1>Su šventėm!</h1><p>Nuoširdūs linkėjimai gražiausių švenčių proga.</p></body>
</html>`;
}

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
    },
  });
}

function getClientIp(request) {
  const cfIp = (request.headers.get("CF-Connecting-IP") || "").trim();
  if (cfIp) return cfIp;
  const xff = (request.headers.get("X-Forwarded-For") || "").trim();
  if (xff) return xff.split(",")[0].trim();
  return (request.headers.get("X-Real-IP") || "").trim();
}

async function constantTimeEqual(a, b) {
  if (!a || !b) return false;
  const enc = new TextEncoder();
  const [ha, hb] = await Promise.all([
    crypto.subtle.digest("SHA-256", enc.encode(a)),
    crypto.subtle.digest("SHA-256", enc.encode(b)),
  ]);
  return crypto.subtle.timingSafeEqual(new Uint8Array(ha), new Uint8Array(hb));
}

function publicEntry(row, clientIp, nowEpoch) {
  const createdEpoch = Number(row.created_epoch || 0);
  const withinWindow = createdEpoch > 0 && (nowEpoch - createdEpoch) <= EDIT_WINDOW_SECONDS;
  const ownerIp = String(row.owner_ip || "").trim();
  return {
    id: String(row.id || ""),
    name: String(row.name || ""),
    wish: String(row.wish || ""),
    color: String(row.color || "gold"),
    createdEpoch,
    createdAt: String(row.created_at || ""),
    canEdit: Boolean(clientIp && ownerIp && ownerIp === clientIp && withinWindow),
  };
}

async function readBoundedJson(request) {
  const contentLength = Number(request.headers.get("Content-Length") || "0");
  if (contentLength > MAX_BODY_BYTES) {
    return { error: "payload_too_large", status: 413 };
  }
  const buf = await request.arrayBuffer();
  if (buf.byteLength === 0 || buf.byteLength > MAX_BODY_BYTES) {
    return { error: "invalid_length", status: 400 };
  }
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(buf);
    const data = JSON.parse(text);
    if (!data || typeof data !== "object" || Array.isArray(data)) {
      return { error: "invalid_json", status: 400 };
    }
    return { data };
  } catch {
    return { error: "invalid_json", status: 400 };
  }
}

async function handleWishesApi(request, env) {
  const clientIp = getClientIp(request);
  const nowEpoch = Date.now() / 1000;

  if (request.method === "GET") {
    const { results } = await env.DB.prepare(
      "SELECT id, name, wish, color, owner_ip, created_epoch, created_at FROM wishes ORDER BY created_epoch ASC LIMIT ?"
    )
      .bind(MAX_WISHES)
      .all();
    const wishes = (results || []).map((row) => publicEntry(row, clientIp, nowEpoch));
    return jsonResponse({ wishes }, 200);
  }

  if (request.method === "POST") {
    const parsed = await readBoundedJson(request);
    if (parsed.error) return jsonResponse({ error: parsed.error }, parsed.status);
    const data = parsed.data;

    const name = String(data.name || "").trim().slice(0, 32);
    const wish = String(data.wish || "").trim().slice(0, 180);
    let color = String(data.color || "gold").trim().toLowerCase();
    if (!ALLOWED_COLORS.has(color)) color = "gold";
    if (!name || !wish) {
      return jsonResponse({ error: "name_and_wish_required" }, 400);
    }

    const id = String(data.id || "").trim().slice(0, 64) || `w_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
    const editToken = String(data.editToken || "").trim().slice(0, 64);
    const createdAt = new Date(nowEpoch * 1000).toISOString();

    await env.DB.prepare(
      "INSERT OR REPLACE INTO wishes (id, name, wish, color, owner_ip, edit_token, created_epoch, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    )
      .bind(id, name, wish, color, clientIp, editToken, nowEpoch, createdAt)
      .run();

    await env.DB.prepare(
      "DELETE FROM wishes WHERE id NOT IN (SELECT id FROM wishes ORDER BY created_epoch DESC LIMIT ?)"
    )
      .bind(MAX_WISHES)
      .run();

    const row = {
      id,
      name,
      wish,
      color,
      owner_ip: clientIp,
      created_epoch: nowEpoch,
      created_at: createdAt,
    };
    return jsonResponse({ ok: true, entry: publicEntry(row, clientIp, nowEpoch) }, 201);
  }

  if (request.method === "PUT") {
    const parsed = await readBoundedJson(request);
    if (parsed.error) return jsonResponse({ error: parsed.error }, parsed.status);
    const data = parsed.data;

    const id = String(data.id || "").trim().slice(0, 64);
    const editToken = String(data.editToken || "").trim().slice(0, 64);
    const name = String(data.name || "").trim().slice(0, 32);
    const wish = String(data.wish || "").trim().slice(0, 180);
    if (!id || !name || !wish) {
      return jsonResponse({ error: "missing_fields" }, 400);
    }

    const existing = await env.DB.prepare(
      "SELECT id, name, wish, color, owner_ip, edit_token, created_epoch, created_at FROM wishes WHERE id = ?"
    )
      .bind(id)
      .first();

    if (!existing) {
      return jsonResponse({ error: "not_found" }, 404);
    }

    const ownerIp = String(existing.owner_ip || "").trim();
    const storedToken = String(existing.edit_token || "").trim();
    const ipMatch = Boolean(clientIp && ownerIp && ownerIp === clientIp);
    const tokMatch = await constantTimeEqual(storedToken, editToken);
    if (!ipMatch && !tokMatch) {
      return jsonResponse({ error: "forbidden" }, 403);
    }

    const createdEpoch = Number(existing.created_epoch || 0);
    if (createdEpoch <= 0 || (nowEpoch - createdEpoch) > EDIT_WINDOW_SECONDS) {
      return jsonResponse({ error: "edit_window_expired" }, 403);
    }

    await env.DB.prepare("UPDATE wishes SET name = ?, wish = ? WHERE id = ?")
      .bind(name, wish, id)
      .run();

    const updated = { ...existing, name, wish };
    return jsonResponse({ ok: true, entry: publicEntry(updated, clientIp, nowEpoch) }, 200);
  }

  return jsonResponse({ error: "method_not_allowed" }, 405);
}

async function handleAudio(request, env) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new Response("Method Not Allowed", { status: 405 });
  }

  const { value, metadata } = await env.MEDIA.getWithMetadata(MP3_KEY, "arrayBuffer");
  if (!value) {
    return new Response("Audio Not Found", { status: 404 });
  }

  const total = value.byteLength;
  const baseHeaders = {
    "Content-Type": (metadata && metadata.contentType) || "audio/mpeg",
    "Accept-Ranges": "bytes",
    "Cache-Control": "public, max-age=86400",
  };

  if (request.method === "HEAD") {
    return new Response(null, {
      status: 200,
      headers: { ...baseHeaders, "Content-Length": String(total) },
    });
  }

  const rangeHeader = request.headers.get("Range");
  if (rangeHeader) {
    const m = /^bytes=(\d*)-(\d*)$/.exec(rangeHeader.trim());
    if (m) {
      let start = m[1] ? Number(m[1]) : 0;
      let end = m[2] ? Number(m[2]) : total - 1;
      if (!m[1] && m[2]) {
        const suffix = Number(m[2]);
        start = Math.max(0, total - suffix);
        end = total - 1;
      }
      if (Number.isFinite(start) && Number.isFinite(end) && start >= 0 && start <= end && start < total) {
        end = Math.min(end, total - 1);
        const slice = value.slice(start, end + 1);
        return new Response(slice, {
          status: 206,
          headers: {
            ...baseHeaders,
            "Content-Range": `bytes ${start}-${end}/${total}`,
            "Content-Length": String(slice.byteLength),
          },
        });
      }
      return new Response("Range Not Satisfiable", {
        status: 416,
        headers: { "Content-Range": `bytes */${total}` },
      });
    }
  }

  return new Response(value, {
    status: 200,
    headers: { ...baseHeaders, "Content-Length": String(total) },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/xmas-api/wishes") {
      try {
        return await handleWishesApi(request, env);
      } catch (err) {
        console.error(JSON.stringify({ event: "wishes_api_error", message: String(err?.message || err) }));
        return jsonResponse({ error: "internal_error" }, 500);
      }
    }

    if (url.pathname === "/last-christmas.mp3" || url.pathname === "/xmas-splash/last-christmas.mp3") {
      try {
        return await handleAudio(request, env);
      } catch (err) {
        console.error(JSON.stringify({ event: "audio_error", message: String(err?.message || err) }));
        return new Response("Audio Error", { status: 500 });
      }
    }

    if (url.pathname === "/og-sventem.jpg" || url.pathname === "/og-card.jpg") {
      const assetRes = await env.ASSETS.fetch(request);
      if (!assetRes.ok) return assetRes;
      const headers = new Headers(assetRes.headers);
      headers.set("Content-Type", "image/jpeg");
      headers.set("Cache-Control", "public, max-age=3600");
      headers.set("Access-Control-Allow-Origin", "*");
      return new Response(assetRes.body, { status: assetRes.status, headers });
    }

    if (url.pathname === "/" || url.pathname === "/index.html" || url.pathname === "/su-sventem" || url.pathname === "/su-sventem/") {
      const ua = request.headers.get("User-Agent") || "";
      if (PREVIEW_BOT_RE.test(ua)) {
        const html = buildPreviewHtml(url.href);
        return new Response(request.method === "HEAD" ? null : html, {
          status: 200,
          headers: {
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-cache",
          },
        });
      }
      const assetReq = new Request(new URL("/", url.origin), { method: "GET", headers: request.headers });
      const assetRes = await env.ASSETS.fetch(assetReq);
      if (!assetRes.ok) return assetRes;
      let html = await assetRes.text();
      if (url.pathname !== "/" || url.search) {
        const safeUrl = escapeHtmlAttr(url.href);
        html = html
          .replace('<link rel="canonical" href="https://kaledos.pcblit.lt/" />', `<link rel="canonical" href="${safeUrl}" />`)
          .replace('<meta property="og:url" content="https://kaledos.pcblit.lt/" />', `<meta property="og:url" content="${safeUrl}" />`);
      }
      const headers = new Headers(assetRes.headers);
      headers.delete("Content-Length");
      headers.set("Content-Type", "text/html; charset=utf-8");
      headers.set("Cache-Control", "no-cache");
      return new Response(request.method === "HEAD" ? null : html, { status: assetRes.status, headers });
    }

    return env.ASSETS.fetch(request);
  },
};

"use strict";
// Public app shell only. Never cache API responses, credentials, or workspace records.
// The cache schema is independent of release versions so a new server shell (including
// a rollback) can be discovered even if the worker script itself has not changed.
const CACHE = "forge-public-shell-v1";
const SHELL = self.location.origin + "/index.html";
const ICONS = new Set(["/forge-icon.svg","/forge-icon-180.png","/forge-icon-192.png","/forge-icon-512.png"]);
const WALNUT = self.location.origin + "/forge-walnut-hd-v1.webp";
let shellFlight = null;
function companionRoute(url) {
  if (url.origin !== self.location.origin) return false;
  const p = url.searchParams;
  for (const key of p.keys()) {
    if (!["view","_forge_fresh"].includes(key) || p.getAll(key).length !== 1) return false;
  }
  if (p.has("_forge_fresh") && p.get("_forge_fresh") !== "1") return false;
  const view = p.get("view");
  if (url.pathname === "/" || url.pathname === "/index.html") return view === "companion";
  return ["/desktop","/desktop/"].includes(url.pathname) && (view === null || view === "companion");
}
function iconRoute(url) {
  if (url.href === WALNUT) return true;
  return url.origin === self.location.origin && ICONS.has(url.pathname) &&
    [...url.searchParams.keys()].length === 1 && /^\d+\.\d+\.\d+$/.test(url.searchParams.get("v") || "");
}
function classify(req) {
  if (req.method !== "GET" || req.headers.has("Authorization") || req.headers.has("Range")) return "";
  const url = new URL(req.url);
  if (req.mode === "navigate" && companionRoute(url)) return url.searchParams.has("_forge_fresh") ? "fresh" : "shell";
  if (iconRoute(url) && req.destination === "image") return "icon";
  return "";
}
async function cached(key) {
  try { return await (await caches.open(CACHE)).match(key) || null; } catch (_) { return null; }
}
async function remember(key, response) {
  try { await (await caches.open(CACHE)).put(key,response.clone()); return true; } catch (_) { return false; }
}
async function fetchPublic(url) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(url,{cache:"no-store",credentials:"omit",redirect:"error",referrerPolicy:"no-referrer",signal:controller.signal});
    if (response.status !== 200 || response.redirected) return null;
    // Consume the complete response under the same deadline, not just its headers.
    const body = await response.arrayBuffer();
    const headers = new Headers(response.headers);
    headers.delete("Content-Length"); headers.delete("Content-Encoding");
    return new Response(body,{status:200,headers});
  } catch (_) { return null; } finally { clearTimeout(timer); }
}
function shellVersion(html) {
  const m = html.match(/const APP_VERSION='(\d+\.\d+\.\d+)';/);
  return m ? m[1] : "";
}
async function announce(version) {
  try {
    const windows = await self.clients.matchAll({type:"window"});
    for (const client of windows) {
      if (companionRoute(new URL(client.url))) client.postMessage({type:"FORGE_SHELL_UPDATED",version});
    }
  } catch (_) {}
}
function refreshShell(force = false) {
  if (shellFlight) return force ? shellFlight.then(() => refreshShell(true)) : shellFlight;
  shellFlight = (async () => {
    const response = await fetchPublic(SHELL);
    if (!response || !/^text\/html\b/i.test(response.headers.get("Content-Type") || "")) return null;
    const html = await response.clone().text(), version = shellVersion(html);
    if (!version || !html.includes("FORGE — Workshop Operations")) return null;
    const old = await cached(SHELL);
    const previous = old ? shellVersion(await old.text()) : "";
    if (force || previous !== version) {
      const saved = await remember(SHELL,response);
      if (force && !saved) return null;
      if (saved && previous && previous !== version) await announce(version);
    }
    return response;
  })().catch(() => null).finally(() => {shellFlight = null;});
  return shellFlight;
}
async function iconResponse(key, force = false) {
  const hit = await cached(key);
  if (hit && !force) return hit;
  const response = await fetchPublic(key);
  const expected = key === WALNUT ? "image/webp" : new URL(key).pathname.endsWith(".svg") ? "image/svg+xml" : "image/png";
  if (!response || (response.headers.get("Content-Type") || "").split(";")[0].trim() !== expected) return Response.error();
  const saved = await remember(key,response);
  if (force && !saved) return Response.error();
  return response;
}
async function warmWalnut(response) {
  if (!response) return;
  try {
    const html = await response.clone().text();
    if (html.includes("/forge-walnut-hd-v1.webp")) await iconResponse(WALNUT);
  } catch (_) {} // The original inline walnut remains the fallback.
}
self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const shell = await refreshShell();
    if (!shell || !await cached(SHELL)) throw Error("Public shell unavailable");
    // The initial emblem is a known public, versioned asset. Failure must not block the shell.
    const html = await shell.clone().text();
    const match = html.match(/var icon='(\/forge-icon-192\.png\?v=\d+\.\d+\.\d+)';/);
    if (match) await iconResponse(new URL(match[1],self.location.origin).href);
    await warmWalnut(shell);
    await self.skipWaiting();
  })());
});
self.addEventListener("activate", event => {event.waitUntil(self.clients.claim());});
self.addEventListener("fetch", event => {
  const kind = classify(event.request);
  if (!kind) return; // All authenticated requests, API routes, TV and version checks are network-only.
  if (kind === "icon") {event.respondWith(iconResponse(event.request.url));return;}
  const hit = cached(SHELL), refresh = refreshShell();
  event.waitUntil(refresh.then(warmWalnut));
  event.respondWith((async () => {
    if (kind === "shell") {
      const local = await hit;
      if (local) return local;
    }
    const network = await refresh;
    if (network) return network.clone();
    return await hit || Response.error();
  })());
});
async function repairPublicCache() {
  const response = await refreshShell(true);
  if (!response) return {ok:false,reason:"Core shell unavailable; existing cache retained"};
  const html = await response.clone().text(), version = shellVersion(html);
  const match = html.match(/var icon='(\/forge-icon-192\.png\?v=\d+\.\d+\.\d+)';/);
  if (!match) return {ok:false,reason:"Shell refreshed; startup icon not recognized",version};
  const icon = await iconResponse(new URL(match[1],self.location.origin).href,true);
  if (icon.status !== 200) return {ok:false,reason:"Shell refreshed; icon refresh failed",version};
  if (html.includes("/forge-walnut-hd-v1.webp")) {
    const wood = await iconResponse(WALNUT,true);
    if (wood.status !== 200) return {ok:false,reason:"Shell refreshed; walnut texture refresh failed",version};
  }
  return {ok:true,version};
}
self.addEventListener("message", event => {
  if (!event.source?.url) return;
  try {
    if (!companionRoute(new URL(event.source.url))) return;
    if (event.data?.type === "FORGE_REFRESH_SHELL") event.waitUntil(refreshShell().then(warmWalnut));
    if (event.data?.type === "FORGE_REPAIR_CACHE" && event.ports?.[0]) {
      const port = event.ports[0];
      event.waitUntil(repairPublicCache().then(result => port.postMessage(result)).catch(() => port.postMessage({ok:false,reason:"Cache refresh unavailable"})));
    }
  } catch (_) {}
});

// App shell only. The check itself always goes to the network (the daily lock lives on the server).
const V = "fl-shell-v1";
const SHELL = ["./", "index.html", "logo.webp", "favicon.svg", "manifest.webmanifest", "icon-192.png", "icon-512.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(V).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const r = e.request; const u = new URL(r.url);
  if (r.method !== "GET" || u.origin !== location.origin) return;       // never touch Supabase or fonts
  const isPage = r.mode === "navigate" || u.pathname.endsWith("/index.html");
  if (isPage) {                                                        // newest page when online, cached page when not
    e.respondWith(fetch(r).then(res => { const cp = res.clone(); caches.open(V).then(c => c.put("index.html", cp)); return res; }).catch(() => caches.match("index.html")));
  } else {
    e.respondWith(caches.match(r).then(hit => hit || fetch(r)));
  }
});

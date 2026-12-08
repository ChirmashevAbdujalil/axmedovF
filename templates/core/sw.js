/* Service worker — {{ version }}. Sahifalar har doim tarmoqdan olinadi (shaxsiy ma'lumotlar keshlanmaydi),
   statik fayllar keshdan tez beriladi, internet bo'lmasa "offline" sahifasi ko'rsatiladi. */
const CACHE = "faollik-{{ version }}";
const OFFLINE_URL = "{{ offline_url }}";
const PRECACHE = [OFFLINE_URL{% for u in precache %}, "{{ u|escapejs }}"{% endfor %}];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k.startsWith("faollik-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Sahifalar: faqat tarmoq; internet yo'q bo'lsa — offline sahifa
  if (req.mode === "navigate") {
    event.respondWith(fetch(req).catch(() => caches.match(OFFLINE_URL)));
    return;
  }
  // Statik fayllar: keshdan darhol, fonda yangilash (stale-while-revalidate)
  if (url.pathname.startsWith("{{ static_prefix|escapejs }}")) {
    event.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const hit = await cache.match(req);
        const net = fetch(req).then((res) => {
          if (res.ok) cache.put(req, res.clone());
          return res;
        }).catch(() => hit);
        return hit || net;
      })
    );
  }
});

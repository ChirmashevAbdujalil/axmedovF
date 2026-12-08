/* Service worker — {{ version }}. Sahifalar har doim tarmoqdan olinadi (shaxsiy ma'lumotlar keshlanmaydi),
   statik fayllar tarmoqdan olinib, zaxira sifatida keshlanadi, internet bo'lmasa "offline" sahifasi ko'rsatiladi. */
const CACHE = "faollik-{{ version }}";
const OFFLINE_URL = "{{ offline_url }}";
const PRECACHE = [OFFLINE_URL].concat({{ precache_json|safe }});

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
  // Statik fayllar: avval tarmoqdan (har doim eng yangi CSS/JS), internet bo'lmasa — keshdan
  if (url.pathname.startsWith("{{ static_prefix|escapejs }}")) {
    event.respondWith(
      fetch(req).then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy));
        }
        return res;
      }).catch(() => caches.match(req).then((hit) => hit || caches.match(req, { ignoreSearch: true })))
    );
  }
});

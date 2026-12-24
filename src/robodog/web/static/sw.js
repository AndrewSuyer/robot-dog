// robodog phone app service worker. Everything live (video, controls) needs the laptop, so
// nothing is cached for use offline; the worker only makes the page installable and explains
// what to do when the laptop can't be reached.
const OFFLINE = `<!doctype html><meta name=viewport content="width=device-width">
<body style="font:17px system-ui;padding:2em;background:#14161a;color:#e8eaed">
<h2>Can't reach the laptop</h2>
<p>Check that <code>robodog web --phone</code> is running on the laptop, and that this phone
is on the same Wi-Fi. Then pull down to reload.</p>`;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  if (e.request.mode !== "navigate") return;  // video, sockets, etc.: straight to the network
  e.respondWith(fetch(e.request).catch(() =>
    new Response(OFFLINE, {headers: {"Content-Type": "text/html"}})));
});

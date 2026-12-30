/* global self, caches, fetch */
// Shows a page of our own when the server of Boligradar does not run, in place of an error of the browser.
// It stores only that page and its icon. Each page and each answer of the API comes from the server, so
// nothing of the homes, the searches or the answers is stored here, and an update of the program is seen at once.
const STORE = "boligradar-not-running-1";
const NOT_RUNNING = "/not-running.html";

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(STORE)
      .then((store) => store.addAll([NOT_RUNNING, "/icon.svg"]))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) => Promise.all(names.filter((name) => name !== STORE).map((name) => caches.delete(name))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.mode !== "navigate") return;
  event.respondWith(fetch(event.request).catch(() => caches.match(NOT_RUNNING)));
});

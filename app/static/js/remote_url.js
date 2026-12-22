/* Resolución de URLs localhost -> Tailscale (IP o HTTPS Tailscale Serve). Compartido por Web y /mobile. */
(function (root) {
  var cfg = { tailscale_ip: "100.84.60.82", https_proxies: { "8002": "https://desktop-jepf068.tail371773.ts.net", "8006": "https://desktop-jepf068.tail371773.ts.net:8443" } };
  var RE = /^http:\/\/(?:localhost|127\.0\.0\.1)(?::(\d+))?(?=[\/?#]|$)/i;
  function resolveRemoteUrl(url, c) {
    c = c || cfg;
    var s = String(url == null ? "" : url).trim();
    var m = RE.exec(s);
    if (!m) return s;
    var port = m[1] || "80";
    var rest = s.slice(m[0].length);
    var px = c.https_proxies && c.https_proxies[port];
    if (px) return px.replace(/\/+$/, "") + rest;
    if (!c.tailscale_ip) return s;
    return "http://" + c.tailscale_ip + (m[1] ? ":" + m[1] : "") + rest;
  }
  function setConfig(c) { if (c && c.tailscale_ip) cfg = c; }
  var api = { resolveRemoteUrl: resolveRemoteUrl, setConfig: setConfig, getConfig: function () { return cfg; } };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root && root.document) {
    root.resolveRemoteUrl = resolveRemoteUrl;
    root.JarvisRemote = api;
    var origOpen = root.open;
    root.open = function (u) { var a = Array.prototype.slice.call(arguments); if (typeof u === "string") a[0] = resolveRemoteUrl(u); return origOpen.apply(root, a); };
    root.document.addEventListener("click", function (ev) {
      var a = ev.target && ev.target.closest ? ev.target.closest("a[href]") : null;
      if (a) { var h = a.getAttribute("href"); var r = resolveRemoteUrl(h); if (r !== h) a.setAttribute("href", r); }
    }, true);
    try { fetch("/api/remote-config").then(function (r) { return r.json(); }).then(setConfig).catch(function () {}); } catch (e) {}
  }
})(typeof window !== "undefined" ? window : this);

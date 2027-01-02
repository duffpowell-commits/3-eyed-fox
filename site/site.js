(function () {
  var cfg = window.STUDIO || {};
  document.querySelectorAll(".peek").forEach(function (fig) {
    var img = fig.querySelector("img"), btn = fig.querySelector("button"), when = fig.querySelector(".when"), early = false;
    btn.addEventListener("click", function () {
      early = !early;
      img.src = early ? fig.dataset.early : fig.dataset.now;
      when.textContent = early ? fig.dataset.earlyLabel : fig.dataset.nowLabel;
      btn.setAttribute("aria-pressed", String(early));
    });
    // No earlier capture, no control.
    var probe = new Image(); probe.onerror = function () { btn.hidden = true; }; probe.loading = "lazy"; probe.src = fig.dataset.early;
  });
  var box = document.getElementById("signup");
  if (box && cfg.signupAction) {
    box.innerHTML = '<form method="post"><label for="email" hidden>Email</label><input id="email" type="email" name="email" required autocomplete="email" placeholder="you@example.com"><button class="btn">Keep me posted</button></form><p class="small">We use your address only for studio news. You confirm by email first, and every message has an unsubscribe link.</p>';
    box.querySelector("form").action = cfg.signupAction;
  }
  var t = cfg.talk || {}, talk = document.getElementById("studio-talk");
  // The official client includes the current URL in its widget. Never pass unrelated
  // query fields, and let only that client handle a single sign-in return on tap.
  var returning = /^\?giscus=[^&]+$/.test(location.search);
  function canEmbed() {
    return window.top === window && location.origin === "https://3idfoxstudios.com" &&
      ["/", "/index.html"].includes(location.pathname) &&
      (!location.search || (returning && /^\?giscus=[^&]+$/.test(location.search))) &&
      ["", "#play", "#worlds", "#talk", "#roster", "#press", "#news"].includes(location.hash);
  }
  if (talk && t.repo && t.repoId && t.category && t.categoryId && canEmbed()) {
    var show = talk.querySelector("button"), thread = document.getElementById("talk-thread"), loaded = false;
    talk.hidden = false;
    var fail = function (g) {
      thread.textContent = "The comments didn't load. Please try again later.";
      if (g) g.remove();
      loaded = false;
    };
    show.addEventListener("click", function (ev) {
      if (!ev.isTrusted || !canEmbed()) return;
      thread.hidden = !thread.hidden;
      show.setAttribute("aria-expanded", String(!thread.hidden));
      show.textContent = thread.hidden ? "Show the comments" : "Hide the comments";
      if (thread.hidden || loaded) return;
      loaded = true;
      thread.innerHTML = '<div class="giscus"></div>';
      var g = document.createElement("script"), d = {
        repo: t.repo, repoId: t.repoId, category: t.category, categoryId: t.categoryId,
        mapping: "specific", term: "Studio talk", strict: "1", reactionsEnabled: "1",
        emitMetadata: "0", inputPosition: "bottom", theme: "transparent_dark", lang: "en"
      };
      for (var k in d) g.dataset[k] = d[k];
      g.src = "https://giscus.app/client.js"; g.async = true; g.crossOrigin = "anonymous";
      g.referrerPolicy = "no-referrer";
      g.onerror = function () {
        fail(g);
        if (returning && location.search) history.replaceState(null, "", location.pathname + "#talk");
      };
      document.body.appendChild(g);
    });
    if (returning) {
      show.textContent = "Continue to comments";
      talk.scrollIntoView();
      show.focus({ preventScroll: true });
    }
  }
  // Optional aggregate counts, using https://www.goatcounter.com/help/pixel.
  // No remote script or page-derived labels. Only explicitly listed public pages.
  var endpoint = cfg.analyticsSite;
  if (endpoint !== "https://3idfoxstudios.goatcounter.com/count" ||
      location.origin !== "https://3idfoxstudios.com" || window.top !== window ||
      navigator.webdriver || navigator.doNotTrack === "1" || navigator.globalPrivacyControl ||
      typeof window.fetch !== "function") return;
  var path = location.pathname.replace(/\/index\.html$/, "/");
  var pages = ["/", "/play/", "/stories/total-foxup/", "/stories/wash-rinse-regret/",
               "/stories/the-devil-you-owe/"];
  var guides = {
    "/games/total-foxup/": "total-foxup",
    "/games/the-devil-you-owe/": "the-devil-you-owe",
    "/games/rush/": "rush",
    "/games/wash-rinse-regret/": "duff-quest",
    "/games/no-one-owns-tomorrow/": "no-one-owns-tomorrow",
    "/games/lethemoor/": "lethemoor",
    "/games/salt-and-articles/": "pirate-rpg",
    "/games/the-winter-we-keep/": "grandmas-house-rules"
  };
  var guide = guides[path];
  if (!guide && pages.indexOf(path) < 0) return;

  function cleanVisit() {
    return !location.search && !location.href.includes("?") &&
      ["", "#play", "#worlds", "#talk", "#roster", "#press", "#news"].includes(location.hash);
  }
  // Do not register a click handler on a callback, even if sign-in later clears its URL.
  if (!cleanVisit()) return;
  function count(name, event) {
    if (!cleanVisit()) return;
    try {
      window.fetch(endpoint + "?p=" + encodeURIComponent(name) + (event ? "&e=1" : ""), {
        mode: "no-cors", credentials: "omit", referrerPolicy: "no-referrer",
        cache: "no-store", keepalive: true
      }).catch(function () {});
    } catch (_) { /* Analytics must never interrupt navigation or play. */ }
  }
  count(path, false);

  var games = Object.values(guides);
  // Voluntary responses only. No cross-visit identifier or access to game saves.
  var poll = document.querySelector(".played");
  if (guide && poll) {
    poll.hidden = false;
    poll.addEventListener("click", function (ev) {
      var button = ev.target.closest("button");
      if (!button || !ev.isTrusted || button.disabled || !cleanVisit()) return;
      if (button.value !== "first" && button.value !== "again") return;
      count("reported-" + button.value + "-" + guide, true);
      poll.querySelectorAll("button").forEach(function (b) { b.disabled = true; });
      poll.querySelector("[role=status]").textContent = "Thanks for answering.";
    });
  }
  document.addEventListener("click", function (ev) {
    if (!ev.isTrusted || ev.defaultPrevented) return;
    var link = ev.target.closest("a[href]");
    if (!link || link.search) return;
    if (link.href === "https://3idfoxstudios.com/play/") {
      count("play-the-devil-you-owe", true);
      return;
    }
    if (link.origin !== "https://3-eyedfox.itch.io") return;
    if (link.pathname === "/duff-quest/purchase" && !link.hash) {
      count("download-options-duff-quest", true);
      return;
    }
    var game = games.find(function (slug) { return link.pathname === "/" + slug; });
    if (!game) return;
    if (link.hash === "#comments") count("feedback-" + game, true);
    else if (link.hash === "#download" || link.hasAttribute("download")) count("download-" + game, true);
    else if (!link.hash && !link.closest(".talk-games")) count("play-itch-" + game, true);
  });
})();

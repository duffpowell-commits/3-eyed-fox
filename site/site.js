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
  if (talk && t.repo && t.repoId && t.category && t.categoryId) {
    var show = talk.querySelector("button"), thread = document.getElementById("talk-thread"), loaded = false;
    talk.hidden = false;
    var fail = function (g) {
      thread.textContent = "The comments didn't load. Please try again later.";
      if (g) g.remove();
      loaded = false;
    };
    show.addEventListener("click", function () {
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
      g.onerror = function () { fail(g); };
      document.body.appendChild(g);
    });
    // GitHub sign-in comes back here with ?giscus=...: open the box again so giscus can finish it.
    if (new URLSearchParams(location.search).has("giscus")) { show.click(); talk.scrollIntoView(); }
  }
  // Not on the return from GitHub sign-in: the counter sends the whole query, and that one holds a sign-in token.
  if (cfg.analyticsSrc && !new URLSearchParams(location.search).has("giscus")) {
    var s = document.createElement("script"); s.async = true; s.src = cfg.analyticsSrc;
    if (cfg.analyticsSite) s.dataset.goatcounter = cfg.analyticsSite;
    document.body.appendChild(s);
  }
})();

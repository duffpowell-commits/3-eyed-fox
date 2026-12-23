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
  if (cfg.analyticsSrc) {
    var s = document.createElement("script"); s.async = true; s.src = cfg.analyticsSrc;
    if (cfg.analyticsSite) s.dataset.goatcounter = cfg.analyticsSite;
    document.body.appendChild(s);
  }
})();

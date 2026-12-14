  // Adapte les liens au port demandé (?port=NNNN) ; sans paramètre, ports par défaut du README.
  (function () {
    try {
      var port = new URLSearchParams(location.search).get("port");
      if (!/^\d{2,5}$/.test(port || "")) return;
      document.querySelectorAll("a.carte[data-hote]").forEach(function (a) {
        if (a.dataset.port) return; // Mailpit garde son port
        var url = "http://" + a.dataset.hote + ".localhost:" + port + (a.dataset.chemin || "/");
        a.href = url;
        var c = a.querySelector("[data-lien]");
        if (c) c.textContent = url;
      });
    } catch (e) { /* page statique : sans script, les liens par défaut restent valides */ }
  })();

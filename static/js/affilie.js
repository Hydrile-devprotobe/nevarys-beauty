/* Espace affilié : copie et partage MANUELS (aucun envoi automatique). Sans JavaScript, le lien reste sélectionnable. */
(function () {
  'use strict';
  function annoncer(zone, texte) { if (zone) { zone.textContent = texte; } }
  document.addEventListener('click', function (e) {
    var bouton = e.target.closest('[data-copier], [data-partager], [data-whatsapp]');
    if (!bouton) { return; }
    var bloc = bouton.closest('[data-lien]');
    var champ = bloc && bloc.querySelector('input[data-url]');
    var message = bloc && bloc.querySelector('[data-message]');
    var zone = bloc && bloc.querySelector('[role="status"]');
    if (!champ) { return; }
    if (bouton.hasAttribute('data-copier')) {
      var texte = message ? message.value : champ.value;
      var fait = function () { annoncer(zone, 'Lien copié.'); };
      var repli = function () { champ.focus(); champ.select(); annoncer(zone, 'Sélectionnez puis copiez le lien.'); };
      if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(texte).then(fait, repli); } else { repli(); }
    } else if (bouton.hasAttribute('data-partager') && navigator.share) {
      navigator.share({ title: 'NÉVARYS BEAUTY', text: message ? message.value : '', url: champ.value }).catch(function () {});
    } else if (bouton.hasAttribute('data-whatsapp')) {
      var t = encodeURIComponent(message ? message.value : champ.value);
      window.open('https://wa.me/?text=' + t, '_blank', 'noopener,noreferrer'); /* la personne choisit elle-même le destinataire */
    }
  });
  document.querySelectorAll('[data-partager]').forEach(function (b) { if (!navigator.share) { b.hidden = true; } });
})();

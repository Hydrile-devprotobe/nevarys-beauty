/* Espace affilié : copie et partage MANUELS (aucun envoi automatique).
   Sans JavaScript : l'adresse et le message restent sélectionnables et WhatsApp est un vrai lien ; les boutons de copie
   et de partage (masqués par défaut) n'apparaissent que si le navigateur sait les exécuter. */
(function () {
  'use strict';
  function annoncer(zone, texte) { if (zone) { zone.textContent = texte; } }
  function copier(texte, champ, zone, succes) {
    var repli = function () { champ.focus(); champ.select(); annoncer(zone, 'Copie automatique impossible : le texte est sélectionné, copiez-le avec votre clavier.'); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(texte).then(function () { annoncer(zone, succes); }, repli);
    } else { repli(); }
  }
  document.querySelectorAll('[data-copier-lien], [data-copier-message]').forEach(function (b) { b.hidden = false; });
  document.querySelectorAll('[data-partager]').forEach(function (b) { b.hidden = !navigator.share; });
  document.addEventListener('click', function (e) {
    var bouton = e.target.closest('[data-copier-lien], [data-copier-message], [data-partager]');
    if (!bouton) { return; }
    var bloc = bouton.closest('[data-lien]');
    var champ = bloc && bloc.querySelector('input[data-url]');
    var message = bloc && bloc.querySelector('[data-message]');
    var zone = bloc && bloc.querySelector('[role="status"]');
    if (!champ) { return; }
    if (bouton.hasAttribute('data-copier-lien')) {
      copier(champ.value, champ, zone, 'Lien copié.');
    } else if (bouton.hasAttribute('data-copier-message')) {
      copier(message ? message.value : champ.value, message || champ, zone, 'Message copié, avec la mention de partenariat.');
    } else if (bouton.hasAttribute('data-partager') && navigator.share) {
      navigator.share({ title: 'NÉVARYS BEAUTY', text: message ? message.value : '', url: champ.value })
        .then(function () { annoncer(zone, 'Partage ouvert.'); },
              function (err) { annoncer(zone, err && err.name === 'AbortError' ? 'Partage annulé.' : 'Partage impossible : copiez le message.'); });
    }
  });
})();

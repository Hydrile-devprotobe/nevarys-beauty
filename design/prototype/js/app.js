/* Routeur, état et interactions du prototype. */
'use strict';

const etatInitial = () => ({
  demo: true, reseau: 'normal', catalogueVide: false, campagneTerminee: false, scenario: 'normal',
  panier: {}, variante: {}, menuOuvert: false, avis: '', avisPrix: false, prixConfirme: false, envoi: false,
  form: { zone: '', quartier: '', repere: '', nom: '', tel: '', email: '', operateur: 'mtn', cgv: false }, erreurs: {},
  commande: null, role: 'direction', connecte: true, erreurMfa: false, avisW: '', apercuLarge: false, mediaOuvert: '',
  proto: false,
});
let E = etatInitial();
const sauvegarde = JSON.stringify(N.produits);

const commandeDemo = statut => ({
  ref: 'NV-24118', statut, livraison: statut === 'paid' ? 'preparing' : undefined, operateur: 'mtn',
  lignes: [['ECLAT-30', 1, 14500], ['VELOURS-50', 1, 12500]], frais: 1500, total: 28500, zone: 'douala-pilote',
  quartier: 'Akwa', repere: 'Près de la pharmacie', email: 'demo@example.com', creee: new Date().toISOString(),
  expire: N.heure(new Date(Date.now() + 15 * 60e3).toISOString()), resultat: statut === 'paid' ? 'succes' : null,
});

/* ---------- Routes ---------- */
const routes = [
  [/^\/?$/, () => B.accueil(), 'Accueil'],
  [/^\/collection\/([\w-]+)$/, () => B.collection(), 'Collection Rituel Éclat'],
  [/^\/boutique$/, (m, q) => B.boutique(q), 'Boutique'],
  [/^\/produit\/([\w-]+)$/, m => B.produit(m[1]), m => (N.produit(m[1]) || {}).nom || 'Produit'],
  [/^\/panier$/, () => B.panier(), 'Panier'],
  [/^\/commande$/, () => B.commande(), 'Livraison et paiement'],
  [/^\/paiement-mobile-money$/, () => B.prestataire(), 'Paiement Mobile Money (simulation)'],
  [/^\/retour-paiement$/, () => B.retour(), 'Vérification du paiement'],
  [/^\/suivi$/, () => B.retrouver(), 'Suivi de commande'],
  [/^\/suivi\/([\w-]+)$/, m => B.suivi(m[1]), m => `Suivi ${m[1]}`],
  [/^\/aide$/, () => B.aide(), 'Aide, livraison et retours'],
  [/^\/plan$/, () => plan(), 'Plan de navigation'],
  [/^\/ws\/connexion$/, () => W.connexion(), 'WORKSHOP — Connexion'],
  [/^\/ws\/mfa$/, () => W.mfa(), 'WORKSHOP — Vérification'],
  [/^\/ws$/, () => W.tableau(), 'WORKSHOP — Tableau de bord'],
  [/^\/ws\/produits$/, (m, q) => W.produits(q), 'WORKSHOP — Produits'],
  [/^\/ws\/produits\/([\w-]+)$/, m => W.produit(m[1]), m => `WORKSHOP — ${(N.produit(m[1]) || {}).nom}`],
  [/^\/ws\/produits\/([\w-]+)\/apercu$/, m => W.produit(m[1], true), 'WORKSHOP — Aperçu'],
  [/^\/ws\/stock$/, () => W.stock(), 'WORKSHOP — Stock'],
  [/^\/ws\/commandes$/, (m, q) => W.commandes(q), 'WORKSHOP — Commandes'],
  [/^\/ws\/commandes\/([\w-]+)$/, m => W.commande(m[1]), m => `WORKSHOP — Commande ${m[1]}`],
  [/^\/ws\/medias$/, () => W.medias(), 'WORKSHOP — Médias'],
  [/^\/ws\/campagnes$/, () => W.campagnes(), 'WORKSHOP — Campagnes'],
  [/^\/ws\/campagnes\/([\w-]+)$/, m => W.campagne(m[1]), 'WORKSHOP — Campagne'],
  [/^\/ws\/reglages$/, () => W.reglages(), 'WORKSHOP — Réglages'],
];

let routePrecedente = null;
function lireRoute() {
  const brut = location.hash.startsWith('#/') ? location.hash.slice(1) : '/';
  const [chemin, requete = ''] = brut.split('?');
  return { chemin, q: new URLSearchParams(requete), brut };
}

function cleFocus() {
  const a = document.activeElement;
  if (!a || a === document.body) return null;
  if (a.id) return `#${CSS.escape(a.id)}`;
  const attrs = ['data-action', 'data-sku', 'data-delta', 'data-id', 'value', 'href'].filter(k => a.hasAttribute(k)).map(k => `[${k}="${CSS.escape(a.getAttribute(k))}"]`).join('');
  return attrs ? a.tagName.toLowerCase() + attrs : null;
}

function rendre() {
  const { chemin, q, brut } = lireRoute();
  const nouvelle = brut.split('?')[0] !== routePrecedente;
  const focus = nouvelle ? null : cleFocus();
  let html = '', titre = 'NÉVARYS';
  if (chemin.startsWith('/ws') && !E.connecte && !/^\/ws\/(connexion|mfa)$/.test(chemin)) { location.hash = '#/ws/connexion'; return; }
  for (const [re, vue, t] of routes) {
    const m = chemin.match(re);
    if (m) { html = vue(m, q); titre = typeof t === 'function' ? t(m) : t; break; }
  }
  if (!html && !location.hash.startsWith('#/')) html = B.accueil();
  if (!html) return;
  document.getElementById('app').innerHTML = html;
  const surface = chemin.startsWith('/ws') ? 'NÉVARYS WORKSHOP' : 'NÉVARYS BEAUTY';
  document.title = `${titre.replace(/^WORKSHOP — /, '')} · ${surface}`;
  rendreProto();
  /* Tableau plus large que l'écran : zone défilable atteignable au clavier. */
  document.querySelectorAll('.tableau-cadre').forEach(z => {
    if (z.scrollWidth > z.clientWidth + 1) {
      const titre = z.closest('section')?.querySelector('h2')?.textContent || 'Tableau';
      z.setAttribute('tabindex', '0'); z.setAttribute('role', 'region'); z.setAttribute('aria-label', `${titre} (défilement horizontal)`);
    }
  });
  if (nouvelle) {
    routePrecedente = brut.split('?')[0];
    E.menuOuvert = false;
    window.scrollTo(0, 0);
    const cible = document.querySelector('#contenu h1') || document.getElementById('contenu');
    if (cible && routePrecedente !== null && document.readyState === 'complete') { cible.setAttribute('tabindex', '-1'); cible.focus({ preventScroll: true }); }
    annoncer(titre.replace(/^WORKSHOP — /, ''));
    apresNavigation(chemin);
  } else if (focus) {
    const el = document.querySelector(focus);
    if (el) el.focus({ preventScroll: true });
  }
}

function annoncer(texte) {
  const zone = document.getElementById('annonce');
  zone.textContent = '';
  setTimeout(() => { zone.textContent = texte; }, 60);
}
function aller(hash) { if (location.hash === hash) rendre(); else location.hash = hash; }

function apresNavigation(chemin) {
  if (chemin === '/retour-paiement' && E.commande) {
    setTimeout(() => {
      const c = E.commande;
      if (E.reseau !== 'horsligne') {
        if (c.resultat === 'succes') { c.statut = 'paid'; c.livraison = 'preparing'; E.panier = {}; }
        if (c.resultat === 'refus') c.statut = 'failed';
      }
      aller(`#/suivi/${c.ref}`);
    }, 1800);
  }
}

/* ---------- Validation du formulaire de commande ---------- */
function valider() {
  const f = E.form, er = {};
  if (!f.zone) er.zone = 'Choisissez une ville de livraison.';
  if (!f.quartier) er.quartier = 'Choisissez votre quartier.';
  if (!f.nom.trim()) er.nom = 'Indiquez votre nom complet.';
  const tel = f.tel.replace(/[ .-]/g, '').replace(/^(?:\+237|00237)/, '');
  if (!/^6\d{8}$/.test(tel)) er.tel = 'Saisissez un numéro camerounais à 9 chiffres commençant par 6, par exemple 699 00 00 00.';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email.trim())) er.email = 'Saisissez une adresse e-mail valide, par exemple nom@exemple.com.';
  if (!f.cgv) er.cgv = 'Acceptez les conditions de vente pour continuer.';
  return er;
}

function soumettreCommande() {
  E.erreurs = valider();
  if (Object.keys(E.erreurs).length) { rendre(); document.getElementById('resume-erreurs')?.focus(); return; }
  if (E.scenario === 'prix' && !E.prixConfirme) { E.avisPrix = true; rendre(); document.getElementById('avis-prix')?.focus(); return; }
  if (E.scenario === 'rupture') {
    const l = B.lignes()[0];
    l.v.physique = l.v.reserve;
    E.scenario = 'normal';
    E.avis = `<strong>${l.p.nom} ${l.v.libelle} vient d’être vendu.</strong><p>Aucun paiement n’a été lancé. Retirez l’article ou choisissez une autre contenance pour continuer.</p>`;
    aller('#/panier');
    return;
  }
  E.envoi = true; rendre();
  setTimeout(() => {
    const zone = N.zones.find(z => z.id === E.form.zone);
    const lignes = B.lignes().map(l => [l.v.sku, l.q, l.v.montant]);
    E.commande = {
      ref: 'NV-24118', statut: 'pending', operateur: E.form.operateur, lignes, frais: zone.frais,
      total: B.sousTotal() + zone.frais, zone: zone.id, quartier: E.form.quartier, repere: E.form.repere,
      email: E.form.email, creee: new Date().toISOString(), expire: N.heure(new Date(Date.now() + 15 * 60e3).toISOString()), resultat: null,
    };
    E.envoi = false; E.avisPrix = false; E.prixConfirme = false;
    aller('#/paiement-mobile-money');
  }, 900);
}

/* ---------- Événements ---------- */
document.addEventListener('click', ev => {
  const lienEvit = ev.target.closest('.lien-evitement');
  if (lienEvit) { ev.preventDefault(); const c = document.getElementById('contenu'); c?.focus(); return; }
  const focusLien = ev.target.closest('[data-focus]');
  if (focusLien) { ev.preventDefault(); document.getElementById(focusLien.dataset.focus)?.focus(); return; }
  const el = ev.target.closest('[data-action]');
  if (!el || el.matches('input, select')) return;
  const a = el.dataset.action;
  const c = E.commande;
  switch (a) {
    case 'menu': E.menuOuvert = !E.menuOuvert; rendre(); break;
    case 'reseau-retour': E.reseau = 'normal'; rendre(); annoncer('Connexion rétablie'); break;
    case 'ajouter': {
      const { v } = N.varianteSku(el.dataset.sku);
      E.panier[v.sku] = Math.min(10, N.dispo(v), (E.panier[v.sku] || 0) + 1);
      E.avis = ''; aller('#/panier'); break;
    }
    case 'qte': {
      const s = el.dataset.sku, { v } = N.varianteSku(s);
      const n = Math.min(10, N.dispo(v), (E.panier[s] || 0) + Number(el.dataset.delta));
      if (n > 0) E.panier[s] = n; else delete E.panier[s];
      rendre(); annoncer(`Quantité : ${E.panier[s] || 0}`); break;
    }
    case 'retirer': delete E.panier[el.dataset.sku]; E.avis = ''; rendre(); annoncer('Article retiré du panier'); break;
    case 'bloque': ev.preventDefault(); annoncer('Retirez les articles indisponibles pour continuer.'); break;
    case 'confirmer-prix': E.prixConfirme = true; E.avisPrix = false; soumettreCommande(); break;
    case 'presta': c.resultat = el.dataset.res; aller(el.dataset.res === 'ferme' ? `#/suivi/${c.ref}` : '#/retour-paiement'); break;
    case 'rouvrir': aller('#/paiement-mobile-money'); break;
    case 'actualiser':
      if (c.resultat === 'succes' && c.statut === 'pending') { c.statut = 'paid'; c.livraison = 'preparing'; E.panier = {}; }
      rendre(); annoncer(`Statut vérifié : ${N.libellesPaiement[c.statut]}`); break;
    case 'reessayer': aller('#/panier'); break;
    case 'reessayer-autre': E.form.operateur = c.operateur === 'mtn' ? 'orange' : 'mtn'; aller('#/commande'); break;
    case 'copier': annoncer('Lien copié'); el.innerHTML = `${N.ico('ok')}Copié`; break;
    case 'deconnexion': E.connecte = false; break;
    case 'apercu-taille': E.apercuLarge = el.dataset.large === '1'; rendre(); break;
    case 'enregistrer': E.avisW = `Brouillon enregistré à ${N.heure(new Date().toISOString())} (heure de Douala).`; rendre(); break;
    case 'publier':
      if (el.getAttribute('aria-disabled') === 'true') { const r = document.getElementById('etat-publication'); r.setAttribute('tabindex', '-1'); r.focus(); annoncer(r.textContent); }
      else document.getElementById('dlg-publier').showModal();
      break;
    case 'publier-ok': N.produit(el.dataset.id).statut = 'publie'; E.avisW = 'Fiche publiée sur BEAUTY Cameroun. Action tracée dans l’historique.'; setTimeout(rendre, 0); break;
    case 'ajuster': document.getElementById('dlg-sku').textContent = el.dataset.sku; document.getElementById('dlg-ajuster').showModal(); break;
    case 'cmd-etape': {
      const cmd = N.commande(el.dataset.ref); cmd.logistique = el.dataset.vers;
      cmd.evenements.push([new Date().toISOString(), `${N.statutLogistiqueW[el.dataset.vers][2]} — ${N.roles[E.role].personne}`]);
      E.avisW = `Commande ${cmd.ref} : ${N.statutLogistiqueW[el.dataset.vers][2].toLowerCase()}.`; rendre(); break;
    }
    case 'cmd-expedier': document.getElementById('dlg-expedier').showModal(); break;
    case 'cmd-expedier-ok': {
      const cmd = N.commande(el.dataset.ref); cmd.logistique = 'expediee';
      cmd.transport = { transporteur: document.getElementById('ex-tr').value, numero: document.getElementById('ex-num').value || '—' };
      cmd.evenements.push([new Date().toISOString(), `Expédition saisie — ${N.roles[E.role].personne}`]);
      E.avisW = `Commande ${cmd.ref} expédiée. Le client est notifié.`; setTimeout(rendre, 0); break;
    }
    case 'media': E.mediaOuvert = el.dataset.id; rendre(); document.getElementById('detail-media')?.focus(); break;
    default: break;
  }
});

document.addEventListener('change', ev => {
  const el = ev.target;
  const a = el.dataset.action;
  if (a === 'variante') { E.variante[el.dataset.produit] = el.value; rendre(); }
  if (a === 'zone') { E.form.zone = el.value; E.form.quartier = ''; delete E.erreurs.zone; rendre(); }
  if (a === 'quartier') { E.form.quartier = el.value; delete E.erreurs.quartier; rendre(); }
  if (a === 'operateur') { E.form.operateur = el.value; }
  if (a === 'cgv') { E.form.cgv = el.checked; if (el.checked && E.erreurs.cgv) { delete E.erreurs.cgv; rendre(); } }
  if (a === 'filtre-dispo' || a === 'tri') {
    const { q } = lireRoute();
    if (a === 'filtre-dispo') { if (el.checked) q.set('dispo', '1'); else q.delete('dispo'); }
    else q.set('tri', el.value);
    aller(`#/boutique?${q}`);
  }
  if (el.closest('.proto-panneau')) changerProto(el);
});
document.addEventListener('input', ev => {
  const el = ev.target;
  if (el.closest('[data-form="commande"]') && el.id in E.form && el.type !== 'radio' && el.type !== 'checkbox') E.form[el.id] = el.value;
});
/* Une erreur corrigée disparaît dès que le champ est valide (à la sortie du champ). */
document.addEventListener('focusout', ev => {
  const el = ev.target;
  if (!el.closest || !el.closest('[data-form="commande"]') || !E.erreurs[el.id]) return;
  if (!valider()[el.id]) {
    delete E.erreurs[el.id];
    el.removeAttribute('aria-invalid');
    document.getElementById(`${el.id}-err`)?.remove();
    const item = document.querySelector(`#resume-erreurs [data-focus="${el.id}"]`)?.closest('li');
    item?.remove();
    const resume = document.getElementById('resume-erreurs');
    const n = Object.keys(E.erreurs).length;
    if (resume) { if (!n) resume.remove(); else resume.querySelector('strong').textContent = `${n} information(s) à corriger`; }
  }
});
document.addEventListener('submit', ev => {
  const f = ev.target.dataset.form;
  if (!f) return;
  ev.preventDefault();
  if (f === 'recherche') { const { q } = lireRoute(); const v = document.getElementById('q').value.trim(); if (v) q.set('q', v); else q.delete('q'); aller(`#/boutique?${q}`); }
  if (f === 'commande') soumettreCommande();
  if (f === 'retrouver') { const ref = document.getElementById('ref').value.trim().toUpperCase(); if (E.commande && ref === E.commande.ref) aller(`#/suivi/${ref}`); else annoncer('Aucune commande trouvée avec ces informations.'); }
  if (f === 'connexion') aller('#/ws/mfa');
  if (f === 'mfa') {
    const code = document.getElementById('w-code').value;
    if (code === '000000') { E.erreurMfa = true; rendre(); document.getElementById('w-code').focus(); return; }
    E.erreurMfa = false; E.connecte = true; E.role = ev.target.querySelector('[name=role]:checked').value; aller('#/ws');
  }
});
document.addEventListener('keydown', ev => {
  if (ev.key === 'Escape' && E.proto) { E.proto = false; rendreProto(); document.querySelector('.proto-bouton')?.focus(); }
});
window.addEventListener('hashchange', rendre);

/* ---------- Panneau Prototype ---------- */
function rendreProto() {
  let hote = document.getElementById('proto');
  if (!hote) { hote = document.createElement('div'); hote.id = 'proto'; document.body.appendChild(hote); }
  const radio = (nom, val, lib, actuel) => `<label><input type="radio" name="${nom}" value="${val}" ${actuel === val ? 'checked' : ''}>${lib}</label>`;
  hote.innerHTML = `<button class="proto-bouton" aria-expanded="${E.proto}" aria-controls="proto-panneau" onclick="E.proto=!E.proto;rendreProto();if(E.proto)document.querySelector('#proto-panneau h2').focus()">Prototype · états</button>
  <section id="proto-panneau" class="proto-panneau" aria-label="Commandes du prototype" ${E.proto ? '' : 'hidden'}>
    <h2 tabindex="-1">Piloter le prototype</h2>
    <p class="tres-petit texte-sourdine">Outil de revue, absent de l’implémentation. Échap pour fermer.</p>
    <nav class="ligne envelopper petit" aria-label="Surfaces"><a href="#/">BEAUTY</a><a href="#/ws">WORKSHOP</a><a href="#/plan">Plan des écrans</a></nav>
    <fieldset><legend>Réseau et données (BEAUTY)</legend>${radio('p-reseau', 'normal', 'Normal', E.reseau)}${radio('p-reseau', 'chargement', 'Chargement', E.reseau)}${radio('p-reseau', 'horsligne', 'Connexion perdue', E.reseau)}
      <label><input type="checkbox" name="p-vide" ${E.catalogueVide ? 'checked' : ''}>Catalogue vide</label><label><input type="checkbox" name="p-camp" ${E.campagneTerminee ? 'checked' : ''}>Campagne d’accueil terminée</label></fieldset>
    <fieldset><legend>Réponse serveur au paiement</legend>${radio('p-scen', 'normal', 'Acceptée', E.scenario)}${radio('p-scen', 'prix', 'Prix modifié (409)', E.scenario)}${radio('p-scen', 'rupture', 'Rupture au dernier moment (409)', E.scenario)}</fieldset>
    <fieldset><legend>Statut de la commande NV-24118 (suivi)</legend>${['pending', 'paid', 'failed', 'expired', 'review'].map(s => radio('p-statut', s, N.libellesPaiement[s], E.commande?.statut)).join('')}
      <span class="tres-petit texte-sourdine">Livraison (si payée) :</span>${['preparing', 'shipped', 'delivered'].map(s => radio('p-livr', s, N.libellesLivraison[s], E.commande?.livraison)).join('')}</fieldset>
    <fieldset><legend>Rôle WORKSHOP</legend>${Object.entries(N.roles).map(([k, r]) => radio('p-role', k, r.libelle, E.role)).join('')}</fieldset>
    <label><input type="checkbox" name="p-annot" ${document.body.classList.contains('sans-annotations') ? '' : 'checked'}>Afficher les annotations</label>
    <button class="btn btn--discret btn--compact" onclick="localStorage.clear();E=etatInitial();N.produits=JSON.parse(sauvegarde);location.hash='#/';rendre()">Réinitialiser le prototype</button>
  </section>`;
}
function changerProto(el) {
  const n = el.name;
  if (n === 'p-reseau') E.reseau = el.value;
  if (n === 'p-vide') E.catalogueVide = el.checked;
  if (n === 'p-camp') E.campagneTerminee = el.checked;
  if (n === 'p-scen') { E.scenario = el.value; E.prixConfirme = false; }
  if (n === 'p-statut') {
    if (!E.commande) E.commande = commandeDemo(el.value);
    E.commande.statut = el.value;
    E.commande.livraison = el.value === 'paid' ? (E.commande.livraison || 'preparing') : undefined;
    if (!location.hash.startsWith('#/suivi/')) { aller(`#/suivi/${E.commande.ref}`); return; }
  }
  if (n === 'p-livr') { if (!E.commande) E.commande = commandeDemo('paid'); E.commande.statut = 'paid'; E.commande.livraison = el.value; }
  if (n === 'p-role') { E.role = el.value; E.connecte = true; }
  if (n === 'p-annot') document.body.classList.toggle('sans-annotations', !el.checked);
  rendre();
  document.querySelector(`.proto-panneau [name="${n}"]${el.type === 'radio' ? `[value="${el.value}"]` : ''}`)?.focus();
}

/* ---------- Plan de navigation ---------- */
function plan() {
  const ligne = (ecran, route, action, suite) => `<tr><td><a href="#${route}">${ecran}</a></td><td class="num tres-petit">${route}</td><td>${action}</td><td>${suite}</td></tr>`;
  return `<div class="beauty"><main id="contenu" class="plan" tabindex="-1">
    <div class="ligne-entre envelopper"><img src="img/nevarys-beauty.svg" alt="NÉVARYS BEAUTY" height="46" width="168" style="height:46px;width:auto"><img src="img/nevarys-workshop.svg" alt="NÉVARYS WORKSHOP" height="46" width="168" style="height:46px;width:auto"></div>
    <div><p class="surtitre">Lot 0 — conception</p><h1 class="titre-edito t-xl">Plan de navigation</h1><p class="texte-sourdine">Chaque écran est associé à son action principale et à l’écran suivant. Les liens ouvrent le prototype.</p></div>
    <section class="pile"><h2 class="titre-edito t-l">BEAUTY — boutique (web 390 px et grand écran)</h2>
      <div class="tableau-cadre panneau"><table class="tableau"><thead><tr><th>Écran</th><th>Route</th><th>Action principale</th><th>Suite</th></tr></thead><tbody>
        ${ligne('Accueil', '/', 'Découvrir la collection', 'Collection ou Boutique')}
        ${ligne('Collection', '/collection/rituel-eclat', 'Ouvrir une fiche', 'Fiche produit')}
        ${ligne('Catalogue filtrable', '/boutique', 'Filtrer, rechercher, ouvrir une fiche', 'Fiche produit')}
        ${ligne('Fiche produit', '/produit/ambre', 'Choisir la variante puis « Ajouter au panier »', 'Panier')}
        ${ligne('Panier', '/panier', '« Continuer vers la livraison »', 'Livraison et paiement')}
        ${ligne('Livraison et paiement', '/commande', 'Ville, quartier, coordonnées, opérateur puis « Payer par Mobile Money »', 'Page prestataire')}
        ${ligne('Page prestataire (simulée)', '/paiement-mobile-money', 'Autoriser sur le téléphone', 'Retour → vérification')}
        ${ligne('Vérification du paiement', '/retour-paiement', 'Attendre la vérification serveur', 'Suivi')}
        ${ligne('Suivi invité', '/suivi/NV-24118', 'Selon statut : ouvrir le paiement, actualiser, revenir au panier, contacter', 'Panier ou Boutique')}
        ${ligne('Retrouver une commande', '/suivi', 'Référence + téléphone', 'Suivi')}
        ${ligne('Aide, livraison et retours', '/aide', 'Consulter zones, retours, contact', '—')}
      </tbody></table></div></section>
    <section class="pile"><h2 class="titre-edito t-l">WORKSHOP — portail interne</h2>
      <div class="tableau-cadre panneau"><table class="tableau"><thead><tr><th>Écran</th><th>Route</th><th>Action principale</th><th>Rôles</th></tr></thead><tbody>
        ${ligne('Connexion', '/ws/connexion', 'E-mail + mot de passe', 'Tous')}
        ${ligne('Vérification MFA', '/ws/mfa', 'Code TOTP à 6 chiffres', 'Tous')}
        ${ligne('Tableau de bord', '/ws', 'Ouvrir la file à traiter', 'Tous (contenu selon rôle)')}
        ${ligne('Produits', '/ws/produits', 'Filtrer, créer, ouvrir une fiche', 'Direction, Catalogue')}
        ${ligne('Édition produit', '/ws/produits/foulard', 'Compléter → Aperçu → Publier', 'Direction, Catalogue (prix : Direction)')}
        ${ligne('Aperçu BEAUTY', '/ws/produits/ambre/apercu', 'Contrôler le rendu 390 px / grand écran', 'Direction, Catalogue')}
        ${ligne('Stock', '/ws/stock', 'Ajuster par mouvement motivé', 'Direction, Logistique')}
        ${ligne('Commandes', '/ws/commandes', 'Traiter la file « À préparer »', 'Direction, Logistique')}
        ${ligne('Commande détaillée', '/ws/commandes/NV-24117', 'Préparer → Expédier → Livrée', 'Direction, Logistique')}
        ${ligne('Commande à rapprocher', '/ws/commandes/NV-24115', 'Décider : réaffecter, rembourser, rapprocher', 'Direction (Logistique en lecture)')}
        ${ligne('Médiathèque', '/ws/medias', 'Téléverser, texte alternatif, droits', 'Direction, Catalogue')}
        ${ligne('Campagnes', '/ws/campagnes', 'Ouvrir ou créer une campagne', 'Direction, Catalogue')}
        ${ligne('Campagne d’accueil', '/ws/campagnes/rituel-eclat-nov', 'Programmer période, visuel, UTM', 'Direction, Catalogue')}
        ${ligne('Réglages', '/ws/reglages', 'Marchés, zones, équipe', 'Direction')}
      </tbody></table></div></section>
    <p class="petit">Spécification complète : <code>design/SPEC-CONCEPTION.md</code>.</p>
  </main></div>`;
}

/* ---------- Démarrage ---------- */
const params = new URLSearchParams(location.search);
if (params.has('capture')) document.body.classList.add('capture');
if (params.has('sans-annotations')) document.body.classList.add('sans-annotations');
rendre();

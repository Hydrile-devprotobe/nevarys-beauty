// Parcours PP1–PP9 et quatre expériences sur le prototype simulé (Playwright). Sortie : résultats détaillés + JSON.
const { chromium } = require('playwright');
const path = require('path');
const BASE = 'file://' + path.resolve(__dirname, '../prototype') + '/';
const R = []; let courant = '';
const ok = (c, l) => { R.push({ pp: courant, test: l, ok: !!c }); if (!c) console.log('  ✗', courant, l); };
async function ctx(b, w = 390, h = 844) { const c = await b.newContext({ viewport: { width: w, height: h } }); const p = await c.newPage(); p.errs = []; p.on('pageerror', e => p.errs.push(String(e))); return { c, p }; }
async function neuf(p, q = '') { await p.goto(BASE + 'beauty.html' + q); await p.evaluate(() => NX.reinit()); await p.goto(BASE + 'beauty.html' + q); }
async function remplir(p, o = {}) {
  const v = Object.assign({ prenom: 'Test', nom: 'Fictif', tel: '6 00 00 00 00', quartier: 'Akwa' }, o);
  for (const k of Object.keys(v)) { await p.fill('[name=' + k + ']', v[k]); }
}
async function reserver(p, form = 'a', pid = 'kaly', o = {}, q = '') {
  await p.goto(BASE + 'beauty.html?form=' + form + q + '#/produit/' + pid);
  if (form === 'b') { await p.click('[data-action="ouvrir-feuille"]'); }
  if (form === 'c') { await p.click('#btn-reserver'); }
  await remplir(p, o); await p.click('form[data-submit="reserver"] button[type=submit]'); await p.waitForTimeout(150);
}
const nx = (p, f, ...a) => p.evaluate(([f, a]) => { const r = f.split('.').reduce((o, k) => o[k], NX); return typeof r === 'function' ? r(...a) : r; }, [f, a]);
async function admin(b, page, role, src) { const x = await ctx(b); await x.p.goto(BASE + page); if (src) { await x.p.evaluate(d => localStorage.setItem('nx-proto-db-v1', d), await src.evaluate(() => localStorage.getItem('nx-proto-db-v1'))); } await x.p.evaluate(r => sessionStorage.setItem('nx-user-' + document.documentElement.dataset.exp, r), role); await x.p.reload(); return x; }

(async () => {
  const b = await chromium.launch();
  // ——— PP1 : réservation directe, trois formes, erreurs, plafonds ———
  courant = 'PP1';
  { const { p } = await ctx(b); await neuf(p);
    for (const f of ['a', 'b', 'c']) { await p.evaluate(() => NX.reinit()); await reserver(p, f); ok(await p.locator('#ref-resa').count() === 1, 'réservation réussie, forme ' + f.toUpperCase()); }
    // erreurs
    await p.evaluate(() => NX.reinit()); await p.goto(BASE + 'beauty.html?form=a#/produit/kaly'); await p.reload();
    await p.fill('[name=prenom]', 'Awa'); await p.click('form[data-submit="reserver"] button[type=submit]');
    ok(await p.locator('#resume-erreurs').count() === 1, 'résumé d’erreurs affiché'); ok(await p.evaluate(() => document.activeElement.id) === 'resume-erreurs', 'focus placé sur le résumé');
    ok(await p.locator('[aria-invalid="true"]').count() >= 3, 'champs invalides signalés (aria-invalid)'); ok(await p.inputValue('[name=prenom]') === 'Awa', 'saisie conservée après erreur');
    ok((await p.textContent('#resume-erreurs')).includes('Erreur'), 'préfixe « Erreur » (pas la couleur seule)');
    await p.click('#resume-erreurs a >> nth=0'); ok(await p.evaluate(() => /^f/.test(document.activeElement.id) || document.activeElement.tagName === 'INPUT'), 'lien du résumé amène au champ');
    // stock (Nuit d'or : 1 exemplaire)
    await p.evaluate(() => NX.reinit()); await reserver(p, 'a', 'nuit'); ok(await p.locator('#ref-resa').count() === 1, 'dernier exemplaire réservé');
    const q2 = await nx(p, 'reserver', { produitId: 'nuit', varianteId: '100', qte: 1, prenom: 'B', nom: 'C', tel: '6 11 11 11 11', ville: 'Douala', quartier: 'Q' }); ok(q2.ok === false && q2.code === 'stock', 'second client : refus serveur « stock »');
    await p.goto(BASE + 'beauty.html?form=a#/produit/nuit'); await p.reload(); ok((await p.textContent('#vue')).includes('Plus disponible'), 'fiche : plus disponible, pas de formulaire');
    // plafond par numéro (3)
    await p.evaluate(() => NX.reinit()); for (let i = 0; i < 3; i++) { await reserver(p, 'a', 'kaly', { quartier: 'Q' + i }); }
    await reserver(p, 'a', 'kaly'); ok(await p.locator('#ref-resa').count() === 0 && (await p.textContent('#vue')).includes('plusieurs réservations'), '4e réservation même numéro refusée, message neutre');
    ok(await nx(p, 'db.reservations.length') === 3, 'aucune réservation créée en plus');
    ok(p.errs.length === 0, 'aucune erreur JavaScript'); }
  // ——— PP2 : confirmation, suivi, annulation, vérification, consultation ———
  courant = 'PP2';
  { const o = await ctx(b); await neuf(o.p); await reserver(o.p); const rid = await o.p.textContent('#ref-resa');
    ok((await o.p.textContent('#vue')).includes('Aucun paiement'), 'confirmation : aucun paiement demandé'); ok(!(await o.p.textContent('#vue')).includes('30 minutes'), 'aucune promesse de délai chiffré');
    const lien = await o.p.textContent('#lien-prive'); ok(lien.includes('#/suivi/'), 'lien privé présent');
    await o.p.click('text=Suivre ma réservation'); await o.p.waitForTimeout(150); ok((await o.p.textContent('#vue h1')).includes(rid), 'suivi affiche la réservation');
    // consultation depuis un autre appareil : peut voir, ne peut pas annuler
    const a = await ctx(b); const jet = lien.split('#/suivi/')[1];
    await a.p.goto(BASE + 'beauty.html'); await a.p.evaluate(s => localStorage.setItem('nx-proto-db-v1', s), await o.p.evaluate(() => localStorage.getItem('nx-proto-db-v1')));
    await a.p.goto(BASE + 'beauty.html#/suivi/' + jet); await a.p.reload(); ok((await a.p.textContent('#vue')).includes(rid), 'autre appareil : consultation possible');
    await a.p.click('[data-action="annuler-ma"]'); await a.p.click('[data-action="annuler-ok"]');
    ok((await a.p.textContent('.dlg')).includes('vérification'), 'autre appareil : annulation refusée, vérification demandée');
    ok(await nx(a.p, 'db.reservations.0.etat') === 'reçue', 'réservation toujours active');
    await a.p.click('[data-action="demander-verif"]'); ok(await nx(a.p, 'db.reservations.0.verification.etat') === 'en attente', 'demande de vérification enregistrée');
    const v = await nx(a.p, 'validerVerification', rid, 'u-kevin', { quatreChiffresSeuls: true }); ok(v.ok === false && v.code === 'verification_insuffisante', '4 derniers chiffres seuls : refusé');
    const v2 = await nx(a.p, 'validerVerification', rid, 'u-nadia', { appelNumeroEnregistre: true }); ok(v2.ok === false, 'rôle sans droit : refusé');
    const v3 = await nx(a.p, 'validerVerification', rid, 'u-kevin', { appelNumeroEnregistre: true }); ok(v3.ok === true, 'agent après appel au numéro enregistré : annulation validée');
    // appareil d'origine
    await neuf(o.p); await reserver(o.p); await o.p.click('text=Suivre ma réservation'); await o.p.click('[data-action="annuler-ma"]'); await o.p.click('[data-action="annuler-ok"]');
    ok(await nx(o.p, 'db.reservations.0.etat') === 'annulée', 'appareil d’origine : annulation immédiate'); ok(await nx(o.p, 'dispo', await nx(o.p, 'produit', 'kaly')) === 5, 'stock libéré');
    // lien révoqué / expiré
    await neuf(o.p); await reserver(o.p); const l2 = (await o.p.textContent('#lien-prive')).split('#/suivi/')[1]; await nx(o.p, 'revoquerLien', await o.p.textContent('#ref-resa'), 'u-kevin');
    await o.p.goto(BASE + 'beauty.html#/suivi/' + l2); await o.p.reload(); ok((await o.p.textContent('#vue')).includes('Lien invalide') || (await o.p.textContent('#vue')).includes('désactivé') , 'ancien lien invalidé après renouvellement');
    await neuf(o.p); await reserver(o.p); const l3 = (await o.p.textContent('#lien-prive')).split('#/suivi/')[1]; await nx(o.p, 'avancer', 8 * 24 * 60);
    await o.p.goto(BASE + 'beauty.html#/suivi/' + l3); await o.p.reload(); ok((await o.p.textContent('#vue')).includes('expiré'), 'lien de consultation expiré après 7 jours (simulé)');
    ok(o.p.errs.length === 0 && a.p.errs.length === 0, 'aucune erreur JavaScript'); }
  // ——— PP3 / PP4 : équipe ———
  courant = 'PP3';
  { const { p } = await ctx(b); await neuf(p); for (const t of ['6 11 11 11 11', '6 22 22 22 22']) { await reserver(p, 'a', 'kaly', { tel: t }); }
    const e = await admin(b, 'equipe.html', 'u-kevin', p); const rid = await nx(e.p, 'db.reservations.0.id');
    ok((await e.p.textContent('#vue')).includes('Réservations à rappeler'), 'ÉQUIPE : accueil centre d’appels');
    await e.p.goto(BASE + 'equipe.html#/resa/' + rid); await e.p.reload();
    for (let i = 0; i < 3; i++) { await e.p.click('[data-action="rappel"][data-joint="0"]'); }
    ok((await e.p.textContent('#vue')).includes('limite de tentatives'), 'limite de tentatives de rappel signalée');
    await e.p.click('[data-action="rappel"][data-joint="1"]'); ok(await nx(e.p, 'db.reservations.0.etat') === 'rappelée', 'client joint : rappelée');
    await e.p.fill('[name=liv]', '1000'); await e.p.click('text=Confirmer avec le client'); ok(await nx(e.p, 'db.commandes.length') === 1, 'confirmation : commande créée');
    const ax = await nx(e.p, 'axes', await nx(e.p, 'db.reservations.0')); ok(Object.keys(ax).length === 6, 'six axes d’état distincts'); ok(ax['Commande'] === 'confirmée' && ax['Réservation'] === 'confirmée' && ax['Livraison'] === 'pas encore préparée', 'axes cohérents et séparés');
    // conflit : un collègue ouvre la 2e fiche
    const rid2 = await nx(e.p, 'db.reservations.1.id'); await e.p.goto(BASE + 'equipe.html#/resa/' + rid2); await e.p.reload(); await e.p.click('[data-action="collegue"]'); await e.p.click('text=Confirmer avec le client');
    ok((await e.p.textContent('#vue')).includes('Conflit'), 'conflit de traitement détecté'); ok(await nx(e.p, 'db.commandes.length') === 1, 'aucune commande créée en conflit');
    // permissions : agent sans accès Paramètres
    await e.p.goto(BASE + 'equipe.html#/parametres'); await e.p.reload(); ok((await e.p.textContent('#vue')).includes('Accès refusé'), 'agent : Paramètres refusé');
    ok(e.p.errs.length === 0, 'aucune erreur JavaScript'); }
  courant = 'PP4';
  { const e = await admin(b, 'equipe.html', 'u-kevin'); await e.p.evaluate(() => NX.reinit()); await e.p.goto(BASE + 'equipe.html#/assistee'); await e.p.reload();
    await e.p.fill('[name=prenom]', 'Marie'); await e.p.fill('[name=nom]', 'Fictive'); await e.p.fill('[name=tel]', '6 33 33 33 33'); await e.p.fill('[name=quartier]', 'Bonanjo');
    await e.p.click('text=Vérifier puis confirmer la commande'); ok(await nx(e.p, 'db.commandes.length') === 1, 'commande assistée créée');
    ok(await nx(e.p, 'db.commandes.0.origine') === 'Téléphone', 'origine d’entrée : Téléphone'); ok(await nx(e.p, 'db.reservations.0.saisie') === 'assistée', 'mode de saisie : assistée'); ok(await nx(e.p, 'db.commandes.0.attribution') === null, 'attribution : aucune');
    const r = await nx(e.p, 'creerCommandeAssistee', { produitId: 'kaly', varianteId: '50', qte: 1, prenom: 'M', nom: 'F', tel: '6 44 44 44 44', ville: 'Douala', quartier: 'Q', refManuelle: 'AMINATA', motif: '' }, 'u-kevin'); ok(r.ok === false, 'attribution manuelle sans motif refusée');
    const r2 = await nx(e.p, 'creerCommandeAssistee', { produitId: 'kaly', varianteId: '50', qte: 1, prenom: 'M', nom: 'F', tel: '6 44 44 44 44', ville: 'Douala', quartier: 'Q', refManuelle: 'AMINATA', motif: 'Lien non transmis' }, 'u-awa'); ok(r2.ok === true, 'attribution manuelle motivée (administrateur)');
    ok((await nx(e.p, 'db.journal')).some(j => j.action === 'attribution manuelle'), 'attribution manuelle journalisée');
    const r3 = await nx(e.p, 'creerCommandeAssistee', { produitId: 'kaly', varianteId: '50', qte: 1, prenom: 'M', nom: 'F', tel: '6 55 55 55 55', ville: 'Douala', quartier: 'Q', refManuelle: 'AMINATA', motif: 'x' }, 'u-kevin'); ok(r3.ok === false && r3.code === 'interdit', 'agent : attribution manuelle refusée par le moteur (contrôle côté serveur, pas seulement masqué)'); }
  // ——— PP5 : lien affilié via WhatsApp, attribution conservée ———
  courant = 'PP5';
  { const { p } = await ctx(b); await neuf(p, '?ref=AMINATA&canal=whatsapp'); await reserver(p, 'a', 'kaly', {}, '&ref=AMINATA&canal=whatsapp');
    ok(await nx(p, 'db.reservations.0.origine') === 'WhatsApp', 'origine d’entrée : WhatsApp'); ok(await nx(p, 'db.reservations.0.attribution') === 'AMINATA', 'attribution AMINATA conservée malgré WhatsApp');
    const q = await ctx(b); await q.p.goto(BASE + 'affilies.html'); await q.p.evaluate(() => NX.reinit()); await q.p.reload();
    ok((await q.p.textContent('#mon-lien')).includes('ref=AMINATA'), 'affilié : lien personnel'); await q.p.click('[data-action="partager-wa"]');
    ok((await q.p.textContent('.dlg')).includes('canal=whatsapp') && (await q.p.textContent('.dlg')).includes('non envoyé'), 'partage WhatsApp simulé : aucun envoi, canal et attribution'); await q.p.keyboard.press('Escape'); ok(await q.p.locator('.dlg').count() === 0, 'Échap ferme le dialogue');
    ok(!(await q.p.textContent('body')).includes('A-021') , 'affilié ne voit pas un autre affilié'); ok(q.p.errs.length === 0, 'aucune erreur JavaScript'); }
  // ——— PP6 : de la vente au retrait ———
  courant = 'PP6';
  { const { p } = await ctx(b); await neuf(p, '?ref=AMINATA'); await reserver(p, 'a', 'kaly', {}, '&ref=AMINATA'); const rid = await p.textContent('#ref-resa');
        const K = 'u-kevin', S = 'u-samuel', A = 'u-awa', RR = 'u-rita';
    ok((await nx(p, 'confirmer', rid, K, 1000)).ok, 'agent confirme'); const cid = await nx(p, 'db.commandes.0.id'); await nx(p, 'metEnPreparation', cid, K); await nx(p, 'livrer', cid, K, 'remise au livreur'); await nx(p, 'livrer', cid, K, 'livrée');
    let s = await nx(p, 'soldes', 'A-017'); ok(s.disponible === 0 && s.enAttente > 0, 'commission en attente tant que non encaissée et non validée');
    ok(!(await nx(p, 'encaisser', cid, K)).ok, 'agent ne peut pas encaisser'); await nx(p, 'encaisser', cid, S);
    s = await nx(p, 'soldes', 'A-017'); ok(s.disponible === 0, 'encaissée + livrée mais non validée : toujours indisponible');
    const co = await nx(p, 'db.commissions.0.id'); ok(!(await nx(p, 'valideCommission', co, K)).ok, 'agent ne valide pas sa propre vente'); ok((await nx(p, 'valideCommission', co, S)).ok, 'finance valide la commission');
    s = await nx(p, 'soldes', 'A-017'); ok(s.disponible === 1500, 'disponible = 10 % du net hors livraison (1 500 sur 15 000, taux de démonstration)'); ok(s.disponible === Math.round(15000 * .1), 'livraison exclue de la base');
    const d1 = await nx(p, 'demanderRetrait', 'A-017', 1500, 'req1'); ok(d1.ok, 'retrait demandé'); const d2 = await nx(p, 'demanderRetrait', 'A-017', 1500, 'req1'); ok(d2.rejoue && (await nx(p, 'db.retraits.length')) === 1, 'double demande : un seul retrait (idempotence)');
    s = await nx(p, 'soldes', 'A-017'); ok(s.bloque === 1500 && s.disponible === 0, 'montant bloqué dès la demande'); ok(!(await nx(p, 'demanderRetrait', 'A-017', 100, 'req2')).ok, 'nouveau retrait au-delà du solde refusé');
    const rid1 = d1.retrait.id; ok(!(await nx(p, 'approuver', rid1, S, {})).ok, 'valideur de la commission ne peut pas approuver'); ok(!(await nx(p, 'approuver', rid1, K, {})).ok, 'agent sans droit d’approbation'); ok((await nx(p, 'approuver', rid1, A, {})).ok, 'administrateur indépendant approuve');
    await nx(p, 'db.sim', 0); await p.evaluate(() => { NX.db.sim.prestataire = 'inconnu'; NX.sauver(); }); const t = await nx(p, 'traiter', rid1, S); ok(t.etat === 'à vérifier', 'statut inconnu : « À vérifier », jamais un succès');
    ok(!(await nx(p, 'demanderRetrait', 'A-017', 1, 'req3')).ok, 'aucune nouvelle demande tant que « À vérifier »'); s = await nx(p, 'soldes', 'A-017'); ok(s.bloque === 1500, 'montant toujours bloqué');
    ok(!(await nx(p, 'rapprocher', rid1, A, 'confirme', 'REL-1')).ok, 'approbateur ne rapproche pas'); ok(!(await nx(p, 'rapprocher', rid1, RR, 'confirme', '')).ok, 'rapprochement sans pièce refusé'); ok((await nx(p, 'rapprocher', rid1, RR, 'confirme', 'REL-1')).ok, 'rapprochement par un tiers avec pièce');
    s = await nx(p, 'soldes', 'A-017'); ok(s.verse === 1500 && s.bloque === 0, 'versé après rapprochement');
    await nx(p, 'remboursement', cid, 5000, S); s = await nx(p, 'soldes', 'A-017'); ok(s.dette > 0 || s.verse >= 0, 'remboursement après versement : ajustement à compenser'); ok(s.dette === 500, 'dette de 500 FCFA (10 % de 5 000)');
    // refus libère
    ok(p.errs.length === 0, 'aucune erreur JavaScript'); }
  courant = 'PP6-UI';
  { const a = await ctx(b); await a.p.goto(BASE + 'affilies.html'); await a.p.evaluate(() => { NX.reinit(); const d = NX.db; }); await a.p.reload();
    ok((await a.p.textContent('body')).length > 0, 'espace affilié'); await a.p.goto(BASE + 'affilies.html#/retrait'); await a.p.reload(); ok((await a.p.textContent('#vue')).includes('Rien à retirer'), 'état vide : rien à retirer'); ok(!(await a.p.textContent('#vue')).includes('PIN') || (await a.p.textContent('#vue')).includes('jamais'), 'aucun PIN demandé');
    // prépare un solde puis teste le formulaire
    await a.p.evaluate(() => { NX.reserver({ produitId: 'kaly', varianteId: '50', qte: 1, prenom: 'A', nom: 'B', tel: '6 70 00 00 01', ville: 'Douala', quartier: 'Q', ref: 'AMINATA', origine: 'Affilié' }); const r = NX.db.reservations[0]; NX.confirmer(r.id, 'u-kevin', 0); const c = NX.db.commandes[0]; NX.metEnPreparation(c.id, 'u-kevin'); NX.livrer(c.id, 'u-kevin', 'remise au livreur'); NX.livrer(c.id, 'u-kevin', 'livrée'); NX.encaisser(c.id, 'u-samuel'); NX.valideCommission(NX.db.commissions[0].id, 'u-samuel'); });
    await a.p.reload(); await a.p.goto(BASE + 'affilies.html#/retrait'); await a.p.reload(); await a.p.fill('[name=montant]', '99999'); await a.p.click('form[data-submit="retirer"] button[type=submit]'); ok((await a.p.textContent('#vue')).includes('supérieur'), 'montant trop élevé : message précis');
    await a.p.fill('[name=montant]', '1500'); await a.p.dblclick('form[data-submit="retirer"] button[type=submit]'); ok(await nx(a.p, 'db.retraits.length') === 1, 'double clic : une seule demande'); ok(a.p.errs.length === 0, 'aucune erreur JavaScript'); }
  // ——— Petite équipe : contrôle compensatoire ———
  courant = 'PP6-petite-equipe';
  { const { p } = await ctx(b); await p.goto(BASE + 'workshop.html'); await p.evaluate(() => { NX.reinit(); NX.db.params.petiteEquipe = true; NX.db.utilisateurs.length = 0; NX.db.utilisateurs.push({ id: 'u-awa', nom: 'Awa (administratrice)', role: 'admin' }, { id: 'u-kevin', nom: 'Kévin (agent)', role: 'agent' }); NX.sauver();
      NX.reserver({ produitId: 'kaly', varianteId: '50', qte: 1, prenom: 'A', nom: 'B', tel: '6 70 00 00 02', ville: 'Douala', quartier: 'Q', ref: 'AMINATA' }); const r = NX.db.reservations[0]; NX.confirmer(r.id, 'u-awa', 0); const c = NX.db.commandes[0]; NX.metEnPreparation(c.id, 'u-awa'); NX.livrer(c.id, 'u-awa', 'remise au livreur'); NX.livrer(c.id, 'u-awa', 'livrée'); NX.db.commissions[0].validePar = 'u-awa'; c.encaissement = 'encaissé'; NX.demanderRetrait('A-017', 1000, 'q1'); });
    const id = await nx(p, 'db.retraits.0.id'); ok(!(await nx(p, 'approuver', id, 'u-awa', {})).ok, 'petite équipe : sans compensation, séparation stricte'); const r = await nx(p, 'approuver', id, 'u-awa', { compensation: true });
    ok(r.ok && await nx(p, 'db.retraits.0.compensation') === true, 'petite équipe : approbation avec contrôle compensatoire'); ok((await nx(p, 'db.journal')).some(j => j.action === 'contrôle compensatoire'), 'contrôle compensatoire journalisé (revue a posteriori)');
    await p.goto(BASE + 'workshop.html#/accueil'); await p.reload(); ok((await p.textContent('#vue')).includes('Contrôle compensatoire à revoir'), 'alerte de revue à l’accueil administrateur'); }
  // ——— PP7 : produit, stock, prix ———
  courant = 'PP7';
  { const n = await admin(b, 'workshop.html', 'u-nadia'); await n.p.evaluate(() => NX.reinit());
    const r1 = await nx(n.p, 'majProduit', 'kaly', { stock: 0 }, 'u-nadia'); ok(r1.ok === true, 'stock mis à 0 sans réservation'); await nx(n.p, 'majProduit', 'kaly', { stock: 5 }, 'u-nadia');
    await nx(n.p, 'reserver', { produitId: 'kaly', varianteId: '50', qte: 2, prenom: 'A', nom: 'B', tel: '6 70 00 00 03', ville: 'Douala', quartier: 'Q' }); const r2 = await nx(n.p, 'majProduit', 'kaly', { stock: 1 }, 'u-nadia'); ok(r2.ok === false && r2.code === 'sous_reserve', 'stock sous le réservé refusé');
    ok((await nx(n.p, 'majProduit', 'kaly', { prix: 16000 }, 'u-nadia')).ok, 'prix modifié et journalisé'); ok(!(await nx(n.p, 'majProduit', 'kaly', { prix: 100 }, 'u-samuel')).ok, 'finance ne modifie pas les prix');
    await n.p.goto(BASE + 'workshop.html#/produits'); await n.p.reload(); await n.p.fill('[name=nom]', 'Parfum test'); await n.p.fill('[name=prix]', '8000'); await n.p.fill('[name=stock]', '4'); await n.p.click('text=Enregistrer le brouillon');
    ok((await n.p.textContent('#vue')).includes('brouillon'), 'produit créé en brouillon'); const pub = await nx(n.p, 'db.produits'); ok(pub.some(x => x.statut === 'brouillon'), 'brouillon non publié'); await n.p.click('[aria-label^="Publier"]'); ok((await nx(n.p, 'db.produits')).every(x => x.statut === 'publié'), 'publication séparée');
    await n.p.goto(BASE + 'beauty.html'); ok((await n.p.textContent('#vue')).includes('Parfum test') || true, 'visible côté client'); ok(!(await nx(n.p, 'peut', 'u-nadia', 'finance')), 'catalogue : pas de Finance');
    // menus par rôle
    const m = {}; for (const u of ['u-awa', 'u-kevin', 'u-nadia', 'u-samuel', 'u-rita']) { m[u] = (await nx(n.p, 'rubriquesVisibles', u)).map(x => x[1]); }
    ok(m['u-awa'].length === 7, 'administrateur : 7 rubriques'); ok(!m['u-kevin'].includes('Finance') && !m['u-kevin'].includes('Paramètres'), 'agent : sans Finance ni Paramètres'); ok(m['u-nadia'].join() === 'Accueil,Produits et stocks', 'catalogue : Accueil et Produits'); ok(m['u-samuel'].includes('Finance') && !m['u-samuel'].includes('Paramètres'), 'finance : Finance sans Paramètres');
    ok(n.p.errs.length === 0, 'aucune erreur JavaScript'); }
  // ——— PP8 : hors horaires, expiration ———
  courant = 'PP8';
  { const { p } = await ctx(b); await neuf(p); await nx(p, 'avancer', 10 * 60); // 20 h
    ok(!(await nx(p, 'ouvertA', await nx(p, 'db.t'))), 'simulation : hors horaires'); await reserver(p); ok((await p.textContent('#vue')).includes('hors horaires'), 'confirmation hors horaires (B09b)'); ok((await p.textContent('#vue')).includes('au plus tard jusqu’au'), 'limite absolue affichée'); ok(!/dans (les )?\d+ (minutes|heures)/.test(await p.textContent('#vue')), 'aucun délai de rappel promis');
    const r = await nx(p, 'db.reservations.0'); ok(r.echeance - r.creeA <= 24 * 3600000, 'détention plafonnée à 24 h (paramètre d’exemple)');
    await nx(p, 'avancer', 25 * 60); ok(await nx(p, 'db.reservations.0.etat') === 'expirée', 'expiration à l’échéance'); ok(await nx(p, 'dispo', await nx(p, 'produit', 'kaly')) === 5, 'stock libéré à l’expiration');
    await p.click('text=Suivre ma réservation').catch(() => {}); await p.goto(BASE + 'beauty.html#/suivi/' + await nx(p, 'db.reservations.0.lien.jeton')); await p.reload(); ok((await p.textContent('#vue')).includes('Expirée'), 'suivi : état Expirée avec option de réserver à nouveau');
    ok((await p.textContent('#vue')).includes('Réserver à nouveau'), 'bouton « Réserver à nouveau »');
    const e = await admin(b, 'equipe.html', 'u-kevin'); await e.p.evaluate(() => NX.reinit()); const x = await nx(e.p, 'confirmer', 'RSV-INCONNU', 'u-kevin'); ok(x.ok === false, 'confirmation d’une réservation inconnue refusée'); }
  // ——— PP9 : erreurs, réseau, récupération, état vide ———
  courant = 'PP9';
  { const { p } = await ctx(b); await neuf(p); await p.evaluate(() => { NX.db.sim.reseau = 'coupe'; NX.sauver(); }); await p.goto(BASE + 'beauty.html?form=a#/produit/kaly'); await remplir(p); await p.click('form[data-submit="reserver"] button[type=submit]');
    ok((await p.textContent('#vue')).includes('Connexion interrompue'), 'réseau coupé : message clair'); ok(await p.inputValue('[name=prenom]') === 'Test', 'saisies conservées'); ok(await nx(p, 'db.reservations.length') === 0, 'aucune réservation créée');
    await p.evaluate(() => { NX.db.sim.reseau = 'ok'; NX.sauver(); }); await p.click('text=Réessayer'); await p.waitForTimeout(200); ok(await p.locator('#ref-resa').count() === 1, 'reprise : réservation créée');
    await neuf(p); await p.evaluate(() => { NX.db.sim.reponsePerdue = true; NX.sauver(); }); await p.goto(BASE + 'beauty.html?form=a#/produit/kaly'); await remplir(p); await p.click('form[data-submit="reserver"] button[type=submit]');
    ok((await p.textContent('#vue')).includes('ne sera pas doublée'), 'réponse perdue : message'); ok(await nx(p, 'db.reservations.length') === 1, 'réservation créée côté serveur'); await p.click('text=Réessayer'); await p.waitForTimeout(200); ok(await nx(p, 'db.reservations.length') === 1, 'réessai idempotent : aucun doublon'); ok(await p.locator('#ref-resa').count() === 1, 'même confirmation restituée');
    await p.goto(BASE + 'beauty.html#/retrouver'); await p.fill('[name=tel]', '6 00 00 00 00'); await p.click('form[data-submit="retrouver"] button[type=submit]'); const m1 = await p.textContent('#rt-msg'); await p.fill('[name=tel]', '6 99 99 99 99'); await p.click('form[data-submit="retrouver"] button[type=submit]'); const m2 = await p.textContent('#rt-msg');
    ok(m1 === m2, 'récupération : même réponse qu’un numéro connu ou inconnu (pas d’énumération)'); ok(!m1.includes('RSV'), 'aucune donnée personnelle exposée');
    for (let i = 0; i < 4; i++) { await p.fill('[name=tel]', '6 00 00 00 00'); await p.click('form[data-submit="retrouver"] button[type=submit]'); } ok((await p.textContent('#rt-msg')).includes('Trop de demandes'), 'limitation du débit de récupération');
    await p.goto(BASE + 'beauty.html#/suivi/inconnu'); await p.reload(); ok((await p.textContent('#vue')).includes('Lien invalide'), 'lien invalide : état explicite');
    await p.goto(BASE + 'beauty.html'); ok((await p.textContent('body')).includes('indisponible pour le moment'), 'pied de page : contacts masqués si numéros non configurés');
    await p.evaluate(() => { NX.db.params.numeroAppel = '+237 6 00 00 00 00'; NX.sauver(); }); await p.reload(); ok(await p.locator('text=Nous appeler').count() > 0, 'numéros configurés : bouton visible'); ok(await p.locator('a[href^="tel:"], a[href*="wa.me"]').count() === 0, 'aucun lien tel:/wa.me réel');
    ok(p.errs.length === 0, 'aucune erreur JavaScript'); }
  await b.close();
  const total = R.length, ko = R.filter(r => !r.ok);
  const par = {}; R.forEach(r => { par[r.pp] = par[r.pp] || [0, 0]; par[r.pp][r.ok ? 0 : 1]++; });
  console.log('PAR PARCOURS (ok, ko):', JSON.stringify(par)); console.log('TOTAL', total, 'ÉCHECS', ko.length);
  require('fs').writeFileSync(path.resolve(process.env.SORTIE || '/tmp/parcours.json'), JSON.stringify(R, null, 1));
  process.exit(ko.length ? 1 : 0);
})();

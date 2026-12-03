// Non-régression des constats de la revue D1 (sécurité et finance) sur le moteur simulé.
const { chromium } = require('playwright');
const path = require('path');
const BASE = 'file://' + path.resolve(__dirname, '../prototype') + '/';
const R = [];
const ok = (c, l) => { R.push({ test: l, ok: !!c }); if (!c) console.log('  ✗', l); };
(async () => {
  const b = await chromium.launch(); const p = await (await b.newContext()).newPage();
  await p.goto(BASE + 'beauty.html');
  const res = await p.evaluate(() => {
    const o = {}; NX.reinit();
    const D = { produitId: 'kaly', varianteId: '50', qte: 1, prenom: 'A', nom: 'B', tel: '6 70 00 00 01', ville: 'Douala', quartier: 'Q' };
    const jet = r => r.lien.jeton;
    const r1 = NX.reserver(D).reservation, r2 = NX.reserver(Object.assign({}, D, { tel: '6 70 00 00 02' })).reservation;
    o.jetonsImprevisibles = jet(r1).length >= 32 && jet(r1) !== jet(r2) && r1.jetonAnnulation !== r2.jetonAnnulation;
    NX.autreAppareil(); o.autreAppareilRefuse = NX.annulerClient(r1.id, jet(r1)).code === 'verification_requise';
    o.verifRefuseeSiObjetFaux = NX.validerVerification(r1.id, 'u-kevin', { quatreChiffresSeuls: true }).ok === false;
    // lien expiré : plus d'action
    NX.avancer(8 * 24 * 60); o.lienExpire = NX.annulerClient(r1.id, jet(r1)).code === 'inconnu' && NX.demanderVerification(r1.id, jet(r1)).code === 'inconnu';
    // vente encaissée : plus annulable en ligne
    NX.reinit(); const a = NX.reserver(Object.assign({}, D, { ref: 'aminata' })).reservation; o.refMinuscule = a.attribution === 'AMINATA';
    const x = NX.confirmer(a.id, 'u-kevin', 0); NX.encaisser(x.commandeId, 'u-samuel');
    o.encaisseePasAnnulable = NX.demanderVerification(a.id, a.lien.jeton).code === 'non_annulable';
    o.refInconnueIgnoree = NX.reserver(Object.assign({}, D, { tel: '6 70 00 00 09', ref: 'ZZZ' })).reservation.attribution === null;
    // remboursement invalide
    o.rembNegatifRefuse = NX.remboursement(x.commandeId, -5000, 'u-samuel').ok === false && NX.remboursement(x.commandeId, NaN, 'u-samuel').ok === false;
    o.encaisserDeuxFois = NX.encaisser(x.commandeId, 'u-samuel').ok === false;
    // validation commerciale : non remplaçable, ni par celui qui a confirmé
    const co = NX.db.commissions[0];
    o.valideurConfirmeur = NX.valideCommission(co.id, 'u-awa').ok; // Awa n'a pas confirmé : autorisé
    o.revalidationRefusee = NX.valideCommission(co.id, 'u-samuel').code === 'deja';
    // retrait : double validation, solde recontrôlé
    NX.livrer; NX.metEnPreparation(x.commandeId, 'u-kevin'); NX.livrer(x.commandeId, 'u-kevin', 'remise au livreur'); NX.livrer(x.commandeId, 'u-kevin', 'livrée');
    NX.db.params.doubleValidation = true;
    const d = NX.demanderRetrait('A-017', 1000, 'k1'); o.autreAffilieRejeu = NX.demanderRetrait('A-021', 1000, 'k1').ok === false;
    NX.db.params.petiteEquipe = false;
    o.traiterAvant2 = NX.traiter(d.retrait.id, 'u-samuel').ok === false;
    const a1 = NX.approuver(d.retrait.id, 'u-samuel'); o.premiere = a1.ok && a1.attend2 === true;
    o.traiterApres1 = NX.traiter(d.retrait.id, 'u-samuel').ok === false;
    o.memePersonne2 = NX.approuver(d.retrait.id, 'u-samuel').ok === false;
    o.seconde = NX.approuver(d.retrait.id, 'u-awa').ok === true;
    NX.remboursement(x.commandeId, 15000, 'u-samuel');
    o.soldeRecontrole = NX.traiter(d.retrait.id, 'u-samuel').code === 'solde';
    // paramètres bornés, rapprochement strict
    o.tauxBorne = NX.majParams({ tauxDemo: 900 }, 'u-awa').ok === false;
    return o;
  });
  for (const k of Object.keys(res)) { ok(res[k], k); }
  await b.close();
  const ko = R.filter(r => !r.ok); console.log('SÉCURITÉ', R.length, 'ÉCHECS', ko.length); console.log(JSON.stringify(res));
  process.exit(ko.length ? 1 : 0);
})();

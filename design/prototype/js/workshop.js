/* NÉVARYS WORKSHOP — écrans du prototype. */
'use strict';

const W = {};
W.peut = droit => N.droits[E.role].includes(droit);

W.nav = actif => {
  const items = [
    ['tableau', '#/ws', 'tableau', 'Tableau de bord'],
    ['produits', '#/ws/produits', 'boutique', 'Catalogue'],
    ['medias', '#/ws/medias', 'image', 'Médias'],
    ['campagnes', '#/ws/campagnes', 'campagne', 'Campagnes'],
    ['commandes', '#/ws/commandes', 'suivi', 'Commandes', 2],
    ['stock', '#/ws/stock', 'stock', 'Stock', 3],
    ['reglages', '#/ws/reglages', 'reglages', 'Réglages'],
  ].filter(([d]) => W.peut(d));
  return `<nav class="w-lateral sur-prune" aria-label="Navigation WORKSHOP">
    <a class="w-logo" href="#/ws"><img src="img/nevarys-workshop-ivoire.svg" alt="NÉVARYS WORKSHOP — tableau de bord" width="190" height="52"></a>
    <div class="w-menu"><ul>${items.map(([k, h, i, t, n]) => `<li><a href="${h}" ${actif === k ? 'aria-current="page"' : ''}>${N.ico(i)}${t}${n ? `<span class="compteur" aria-label="${n} à traiter">${n}</span>` : ''}</a></li>`).join('')}</ul></div>
    <p class="w-env"><strong>RECETTE</strong><br>Données fictives · paiement simulé</p>
  </nav>`;
};

W.page = (actif, fil, contenu) => `<div class="workshop"><div class="w-cadre">${W.nav(actif)}
  <div class="w-principal">
    <header class="w-haut">
      <nav class="fil" aria-label="Fil d’Ariane">${fil}</nav>
      <div class="w-utilisateur"><span class="initiales" aria-hidden="true">${N.roles[E.role].initiales}</span><span>${N.roles[E.role].personne}<br><span class="badge-role">${N.roles[E.role].libelle}</span></span><a class="btn-icone" href="#/ws/connexion" data-action="deconnexion">${N.ico('sortie')}<span class="sr-only">Se déconnecter</span></a></div>
    </header>
    <main id="contenu" class="w-contenu" tabindex="-1">${contenu}</main>
  </div></div></div>`;

W.interdit = () => `<div class="avis avis--erreur" role="alert">${N.ico('cadenas')}<div><strong>Accès réservé</strong><p>Votre rôle (${N.roles[E.role].libelle}) ne donne pas accès à cet écran. L’URL directe renvoie 403 côté serveur.</p></div></div>`;

/* ---------- Connexion et MFA ---------- */
W.connexion = () => `<main id="contenu" class="w-connexion" tabindex="-1"><form class="boite" data-form="connexion">
  <img src="img/nevarys-workshop.svg" alt="NÉVARYS WORKSHOP" width="205" height="56">
  <div><h1 style="font-size:22px">Connexion</h1><p class="petit texte-sourdine">Accès réservé à l’équipe NÉVARYS.</p></div>
  ${E.erreurConnexion ? `<div class="avis avis--erreur" role="alert">${N.ico('alerte')}<div>E-mail ou mot de passe incorrect.</div></div>` : ''}
  <div class="champ"><label for="w-email">E-mail professionnel</label><input id="w-email" class="saisie" type="email" autocomplete="username" value="direction@example.com"></div>
  <div class="champ"><label for="w-mdp">Mot de passe</label><input id="w-mdp" class="saisie" type="password" autocomplete="current-password" value="demonstration"></div>
  <button class="btn btn--bloc" type="submit">Continuer</button>
  <p class="tres-petit texte-sourdine">Après 5 échecs, le compte est temporisé 15 minutes et la Direction est alertée. Aucune création de compte en libre-service.</p>
</form></main>`;

W.mfa = () => `<main id="contenu" class="w-connexion" tabindex="-1"><form class="boite" data-form="mfa">
  <img src="img/nevarys-workshop.svg" alt="NÉVARYS WORKSHOP" width="205" height="56">
  <div><h1 style="font-size:22px">Vérification en deux étapes</h1><p class="petit texte-sourdine">Saisissez le code à 6 chiffres affiché par votre application d’authentification.</p></div>
  ${E.erreurMfa ? `<div class="avis avis--erreur" role="alert">${N.ico('alerte')}<div><strong>Code incorrect.</strong> Il vous reste 4 essais.</div></div>` : ''}
  <div class="champ"><label for="w-code">Code de vérification</label><input id="w-code" class="saisie code-mfa" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" placeholder="000000" ${E.erreurMfa ? 'aria-invalid="true"' : ''}></div>
  <fieldset><legend class="legende">Ouvrir la session en tant que (prototype)</legend>
    <div class="options">${Object.entries(N.roles).map(([k, r]) => `<label class="option"><input type="radio" name="role" value="${k}" ${E.role === k ? 'checked' : ''}><span>${r.libelle}</span></label>`).join('')}</div>
  </fieldset>
  <button class="btn btn--bloc" type="submit">Vérifier</button>
  <p class="tres-petit texte-sourdine">Code perdu : demandez une réinitialisation à la Direction (codes de secours prévus au lot 1). Saisissez 000000 pour voir l’erreur.</p>
</form></main>`;

/* ---------- Tableau de bord ---------- */
W.tableau = () => {
  const ind = [];
  if (W.peut('commandes')) {
    ind.push(`<a class="indicateur attention" href="#/ws/commandes?f=apreparer"><span class="valeur">1</span><span class="libelle">Commande à préparer</span><span class="detail">Payée, plus ancienne : 09:44</span></a>`);
    ind.push(`<a class="indicateur" href="#/ws/commandes?f=attente"><span class="valeur">1</span><span class="libelle">Paiement en attente</span><span class="detail">Rapprochement auto toutes les 5 min</span></a>`);
    ind.push(`<a class="indicateur alerte" href="#/ws/commandes/NV-24115"><span class="valeur">1</span><span class="libelle">À rapprocher</span><span class="detail">Succès tardif — préparation bloquée</span></a>`);
  }
  if (W.peut('stock') || W.peut('produits')) ind.push(`<a class="indicateur alerte" href="${W.peut('stock') ? '#/ws/stock' : '#/ws/produits'}"><span class="valeur">2</span><span class="libelle">SKU en rupture</span><span class="detail">SATIN-50, IRIS-15</span></a>`);
  if (W.peut('produits')) ind.push(`<a class="indicateur" href="#/ws/produits?f=brouillon"><span class="valeur">1</span><span class="libelle">Brouillon à compléter</span><span class="detail">Foulard Signature (Vestiaire)</span></a>`);
  if (W.peut('campagnes')) ind.push(`<a class="indicateur" href="#/ws/campagnes/rituel-eclat-nov"><span class="valeur" style="font-size:20px">En cours</span><span class="libelle">Rituel Éclat — accueil</span><span class="detail">Jusqu’au 30 nov., 23:59</span></a>`);
  const ventes = W.peut('reglages') ? `<section class="panneau" aria-labelledby="t-semaine"><header><h2 id="t-semaine">Semaine en cours</h2><span class="petit texte-sourdine">Données de recette</span></header>
    <div class="corps"><div class="indicateurs">
      <div class="indicateur"><span class="valeur">9</span><span class="libelle">Commandes payées</span></div>
      <div class="indicateur"><span class="valeur">64 %</span><span class="libelle">Paiements aboutis / checkouts ouverts</span></div>
      <div class="indicateur"><span class="valeur num">24 300</span><span class="libelle">Panier TTC moyen (FCFA)</span></div>
      <div class="indicateur"><span class="valeur">19 h</span><span class="libelle">Délai médian paiement → expédition</span></div>
    </div><p class="tres-petit texte-sourdine">Objectifs fixés après deux semaines de référence (cadrage § 7).</p></div></section>` : '';
  const aTraiter = W.peut('commandes') ? `<section class="panneau" aria-labelledby="t-traiter"><header><h2 id="t-traiter">À traiter maintenant</h2><a href="#/ws/commandes">Toutes les commandes</a></header>
    <div class="corps tableau-cadre">${W.tableCommandes(N.commandes.filter(c => ['apreparer', 'bloquee', 'retour'].includes(c.logistique)))}</div></section>` : '';
  const catal = E.role === 'catalogue' ? `<section class="panneau" aria-labelledby="t-cat"><header><h2 id="t-cat">Fiches et contenus</h2></header><div class="corps">
    <ul class="liste-controle"><li><span class="ko">${N.ico('alerte', 'ico-s')}</span>Foulard Signature : composition, guide de tailles et visuel manquants</li><li><span class="ko">${N.ico('alerte', 'ico-s')}</span>Huile Satin, Brume Iris, Baume Lèvres : visuel provisoire affiché sur BEAUTY</li><li><span class="ok">${N.ico('ok', 'ico-s')}</span>Campagne « Fêtes » programmée le 1er déc. à 08:00</li></ul></div></section>` : '';
  return W.page('tableau', 'Tableau de bord', `
    <div class="w-titre"><div><h1>Bonjour</h1><p class="petit texte-sourdine">Dimanche 22 novembre 2026 · heure de Douala · Marché actif : Cameroun (CM)</p></div></div>
    <div class="indicateurs">${ind.join('')}</div>
    ${aTraiter}${catal}${ventes}
    ${B.annot('Tableau de bord par rôle', 'Chaque tuile mène à une liste filtrée. Direction : toutes les tuiles + indicateurs hebdomadaires. Catalogue : fiches, médias, campagnes, sans commandes ni adresses. Logistique : préparation, rapprochements bloquants (lecture), stock.')}`);
};

W.tableCommandes = liste => `<table class="tableau empilable"><caption class="sr-only">Commandes</caption><thead><tr><th scope="col">Référence</th><th scope="col">Date (Douala)</th><th scope="col">Client</th><th scope="col">Zone</th><th scope="col">Opérateur</th><th scope="col" class="nombre">Montant</th><th scope="col">Paiement</th><th scope="col">Logistique</th></tr></thead>
  <tbody>${liste.map(c => `<tr><td data-libelle="Référence"><a href="#/ws/commandes/${c.ref}">${c.ref}</a></td><td data-libelle="Date" class="num">${N.date(c.date)}</td><td data-libelle="Client">${W.peut('adresses') ? c.client : '<span class="masque">Masqué</span>'}</td><td data-libelle="Zone">${N.zones.find(z => z.id === c.zone).libelle} · ${c.quartier}</td><td data-libelle="Opérateur">${N.operateurs[c.operateur].libelle}</td><td data-libelle="Montant" class="nombre">${N.prix(N.totalCommande(c))}</td><td data-libelle="Paiement">${N.statut(N.statutPaiementW[c.paiement])}</td><td data-libelle="Logistique">${N.statut(N.statutLogistiqueW[c.logistique])}</td></tr>`).join('')}</tbody></table>`;

/* ---------- Produits ---------- */
W.produits = q => {
  if (!W.peut('produits')) return W.page('produits', 'Catalogue', W.interdit());
  const f = q.get('f') || 'tous';
  const liste = N.produits.filter(p => f === 'tous' || (f === 'brouillon' ? p.statut === 'brouillon' : f === 'publie' ? p.statut === 'publie' : p.variantes.some(v => N.dispo(v) === 0)));
  const cnt = k => N.produits.filter(p => k === 'tous' || (k === 'brouillon' ? p.statut === 'brouillon' : k === 'publie' ? p.statut === 'publie' : p.variantes.some(v => N.dispo(v) === 0))).length;
  return W.page('produits', 'Catalogue', `
    <div class="w-titre"><div><h1>Produits</h1><p class="petit texte-sourdine">${N.produits.length} fiches · Marché Cameroun</p></div><div class="actions"><button class="btn">${N.ico('plus')}Nouveau produit</button></div></div>
    <div class="onglets">${[['tous', 'Tous'], ['publie', 'Publiés'], ['brouillon', 'Brouillons'], ['rupture', 'Avec rupture']].map(([k, t]) => `<a href="#/ws/produits?f=${k}" ${f === k ? 'aria-current="page"' : ''}>${t}<span class="n">${cnt(k)}</span></a>`).join('')}</div>
    <div class="barre-filtres"><div class="champ"><label for="w-rech">Rechercher</label><input id="w-rech" class="saisie" type="search" placeholder="Nom ou SKU"></div><div class="champ"><label for="w-fam">Famille</label><select id="w-fam" class="saisie"><option>Toutes</option><option>Soins</option><option>Parfums</option><option>Vestiaire</option></select></div></div>
    <div class="panneau tableau-cadre"><table class="tableau empilable"><caption class="sr-only">Liste des produits</caption><thead><tr><th scope="col"><span class="sr-only">Visuel</span></th><th scope="col">Produit</th><th scope="col">Famille</th><th scope="col">Variantes</th><th scope="col" class="nombre">Prix</th><th scope="col" class="nombre">Disponible</th><th scope="col">Statut</th><th scope="col">Fiche</th></tr></thead>
    <tbody>${liste.map(p => { const manq = W.manques(p); return `<tr><td data-libelle="Visuel"><div class="vignette">${B.visuel(p)}</div></td><td data-libelle="Produit"><a href="#/ws/produits/${p.id}">${p.nom}</a></td><td data-libelle="Famille">${p.categorie}</td><td data-libelle="Variantes">${p.variantes.map(v => v.sku).join(', ')}</td><td data-libelle="Prix" class="nombre">${p.variantes.length > 1 ? 'dès ' : ''}${N.prix(N.prixMin(p))}</td><td data-libelle="Disponible" class="nombre">${p.variantes.reduce((t, v) => t + N.dispo(v), 0)}</td><td data-libelle="Statut">${p.statut === 'publie' ? N.statut(['ok', 'oeil', 'Publié']) : N.statut(['neutre', 'crayon', 'Brouillon'])}</td><td data-libelle="Fiche">${manq.length ? N.statut(['attente', 'alerte', `${manq.length} manque(s)`]) : N.statut(['ok', 'ok', 'Complète'])}</td></tr>`; }).join('')}</tbody></table></div>`);
};

/* Liste de contrôle avant publication : [libellé, rempli]. */
W.controle = p => {
  const textile = p.categorie === 'Vestiaire';
  return [
    ['Nom et famille', Boolean(p.nom && p.categorie)],
    ['Prix en FCFA sur chaque variante active', p.variantes.every(v => Number.isInteger(v.montant) && v.montant > 0)],
    ['Au moins une variante active', p.variantes.some(v => v.actif)],
    ...(textile ? [['Composition', Boolean(p.composition)], ['Guide de tailles', Boolean(p.guideTailles)]]
      : [['Usage', Boolean(p.usage)], ['Liste INCI fournie', Boolean(p.inci) && !/compléter/.test(p.inci)], ['Précautions', Boolean(p.precautions)]]),
    ['Photo principale avec droits consignés', Boolean(p.photo)],
    ['Texte alternatif de la photo', Boolean(p.photo && p.alt)],
  ];
};
W.manques = p => W.controle(p).filter(([, ok]) => !ok).map(([l]) => l);

W.produit = (id, apercu) => {
  if (!W.peut('produits')) return W.page('produits', 'Catalogue', W.interdit());
  const p = N.produit(id);
  if (!p) return W.page('produits', 'Catalogue', '<p>Produit introuvable.</p>');
  const manq = W.manques(p);
  const prixRO = !W.peut('prix');
  const fil = `<a href="#/ws/produits">Catalogue</a> › ${p.nom}`;
  if (apercu) return W.page('produits', `${fil} › Aperçu`, `
    <div class="w-titre"><div><h1>Aperçu BEAUTY — ${p.nom}</h1><p class="petit texte-sourdine">Rendu avec le gabarit public, sans indexation ni ajout au panier.</p></div><div class="actions"><a class="btn btn--discret" href="#/ws/produits/${p.id}">${N.ico('retour')}Retour à l’édition</a></div></div>
    <div class="onglets" role="tablist"><button role="tab" aria-selected="${E.apercuLarge ? 'false' : 'true'}" data-action="apercu-taille" data-large="0">Mobile 390 px</button><button role="tab" aria-selected="${E.apercuLarge ? 'true' : 'false'}" data-action="apercu-taille" data-large="1">Grand écran</button></div>
    <div class="cadre-apercu ${E.apercuLarge ? 'large' : ''}"><p class="bandeau-apercu">APERÇU — ${p.statut === 'publie' ? 'version publiée + modifications non publiées' : 'brouillon non publié'}</p>
      <div style="padding:16px" class="beauty"><div class="fiche" style="${E.apercuLarge ? '' : 'grid-template-columns:1fr;gap:16px'}">${B.visuel(p, 'grand')}<div class="pile"><p class="surtitre">${p.categorie}</p><h2 class="titre-edito t-xl">${p.nom}</h2><p class="prix-fiche num">${N.prix(N.prixMin(p))}</p><p>${p.accroche}</p><div class="options">${p.variantes.map((v, i) => `<span class="option"><span ${i === 0 ? 'style="background:var(--prune-nuit);color:var(--ivoire)"' : ''}>${v.libelle}</span></span>`).join('')}</div><button class="btn btn--bloc" disabled>Ajouter au panier (désactivé en aperçu)</button></div></div></div>
    </div>`);
  const champRO = ro => ro ? 'readonly class="saisie lecture-seule" aria-readonly="true"' : 'class="saisie"';
  return W.page('produits', fil, `
    <div class="w-titre"><div><p class="petit">${p.statut === 'publie' ? N.statut(['ok', 'oeil', 'Publié sur BEAUTY Cameroun']) : N.statut(['neutre', 'crayon', 'Brouillon — invisible sur BEAUTY'])}</p><h1 style="margin-top:6px">${p.nom}</h1></div>
      <div class="actions"><button class="btn btn--discret" data-action="enregistrer">Enregistrer le brouillon</button><a class="btn btn--discret" href="#/ws/produits/${p.id}/apercu">${N.ico('oeil')}Aperçu</a>
      ${W.peut('publier') ? `<button class="btn" data-action="publier" data-id="${p.id}" ${manq.length ? 'aria-disabled="true"' : ''} aria-describedby="etat-publication">${p.statut === 'publie' ? 'Publier les modifications' : 'Publier'}</button>` : ''}</div></div>
    ${E.avisW ? `<div class="avis avis--ok" role="status">${N.ico('ok')}<div>${E.avisW}</div></div>` : ''}
    <div class="disposition-edition">
      <form class="formulaire-w" data-form="produit" onsubmit="return false">
        <section class="panneau" aria-labelledby="t-infos"><header><h2 id="t-infos">Informations</h2></header><div class="corps">
          <div class="grille-champs deux"><div class="champ"><label for="p-nom">Nom</label><input id="p-nom" class="saisie" value="${N.esc(p.nom)}"></div>
          <div class="champ"><label for="p-fam">Famille</label><select id="p-fam" class="saisie">${['Soins', 'Parfums', 'Vestiaire'].map(x => `<option ${x === p.categorie ? 'selected' : ''}>${x}</option>`).join('')}</select><span class="aide">Les champs obligatoires dépendent de la famille.</span></div></div>
          <div class="champ"><label for="p-acc">Description courte</label><textarea id="p-acc" class="saisie">${N.esc(p.accroche)}</textarea><span class="aide">Pas d’allégation de performance, de fabrication ou de provenance sans preuve.</span></div>
        </div></section>
        <section class="panneau" aria-labelledby="t-var"><header><h2 id="t-var">Variantes, prix et stock</h2>${prixRO ? `<span class="petit masque">${N.ico('cadenas', 'ico-s')}Prix modifiables par la Direction</span>` : ''}</header>
          <div class="corps tableau-cadre"><table class="tableau"><caption class="sr-only">Variantes</caption><thead><tr><th scope="col">SKU</th><th scope="col">Libellé</th><th scope="col" class="nombre">Prix (FCFA)</th><th scope="col" class="nombre">Disponible</th><th scope="col">Active</th></tr></thead>
          <tbody>${p.variantes.map(v => `<tr><td class="num">${v.sku}</td><td><label class="sr-only" for="l-${v.sku}">Libellé ${v.sku}</label><input id="l-${v.sku}" class="saisie" style="min-height:40px" value="${v.libelle}"></td><td class="nombre"><label class="sr-only" for="m-${v.sku}">Prix ${v.sku}</label><input id="m-${v.sku}" ${champRO(prixRO)} style="min-height:40px;max-width:130px;text-align:right" inputmode="numeric" value="${v.montant}"></td><td class="nombre">${N.dispo(v)} ${N.dispo(v) === 0 ? N.statut(['erreur', 'refus', 'Rupture']) : ''}</td><td><label class="case" style="padding:0"><input type="checkbox" ${v.actif ? 'checked' : ''}><span class="sr-only">Variante ${v.sku} active</span></label></td></tr>`).join('')}</tbody></table>
          <p class="tres-petit texte-sourdine">Montants entiers en XAF. Un changement de prix est horodaté, attribué et demande confirmation. Le stock se modifie dans Stock (mouvements tracés).</p></div></section>
        <section class="panneau" aria-labelledby="t-fiche"><header><h2 id="t-fiche">${p.categorie === 'Vestiaire' ? 'Fiche textile' : 'Fiche cosmétique'}</h2><span class="petit texte-sourdine">Informations validées par le fournisseur</span></header><div class="corps">
          ${p.categorie === 'Vestiaire' ? `<div class="champ"><label for="p-comp">Composition</label><input id="p-comp" class="saisie" aria-invalid="true" aria-describedby="p-comp-err" placeholder="Ex. 100 % soie"><p class="erreur-champ" id="p-comp-err">${N.ico('alerte', 'ico-s')}Obligatoire pour publier un article Vestiaire.</p></div><div class="champ"><label for="p-tailles">Guide de tailles</label><textarea id="p-tailles" class="saisie" aria-invalid="true"></textarea></div>`
      : `<div class="champ"><label for="p-usage">Usage</label><textarea id="p-usage" class="saisie">${N.esc(p.usage)}</textarea></div><div class="champ"><label for="p-inci">Ingrédients — liste INCI fournie</label><textarea id="p-inci" class="saisie">${N.esc(p.inci)}</textarea></div><div class="champ"><label for="p-prec">Précautions</label><textarea id="p-prec" class="saisie">${N.esc(p.precautions)}</textarea></div>`}
        </div></section>
        <section class="panneau" aria-labelledby="t-med"><header><h2 id="t-med">Médias</h2><a href="#/ws/medias">Médiathèque</a></header><div class="corps">
          <div class="ligne envelopper" style="align-items:flex-start"><div style="width:120px">${B.visuel(p)}</div><div class="pile-s petit">${p.photo ? `<strong>Photo principale</strong><span>Texte alternatif : « ${N.esc(p.alt)} »</span><span>Droits : visuel généré — démonstration uniquement</span>` : `<strong>Aucune photo publiable</strong><span>BEAUTY affiche un visuel provisoire identifié.</span>`}<button class="btn btn--compact btn--discret" style="justify-self:start">${N.ico('image')}Choisir dans la médiathèque</button></div></div>
        </div></section>
      </form>
      <aside>
        <section class="panneau" aria-labelledby="t-ctrl"><header><h2 id="t-ctrl">Contrôle avant publication</h2></header><div class="corps">
          <ul class="liste-controle">${W.controle(p).map(([x, ok]) => `<li><span class="${ok ? 'ok' : 'ko'}">${N.ico(ok ? 'ok' : 'refus', 'ico-s')}</span>${x}<span class="sr-only">${ok ? ' — complet' : ' — manquant'}</span></li>`).join('')}</ul>
          <p id="etat-publication" class="petit ${manq.length ? '' : 'texte-sourdine'}">${manq.length ? `<strong>Publication impossible :</strong> ${manq.join(', ')}.` : 'Fiche complète : publication possible.'}</p>
          ${p.categorie === 'Vestiaire' ? `<div class="avis avis--info">${N.ico('info')}<div class="petit">La famille Vestiaire n’est pas encore ouverte sur BEAUTY : elle apparaîtra quand un premier article sera publié.</div></div>` : ''}
        </div></section>
        <section class="panneau" aria-labelledby="t-vis"><header><h2 id="t-vis">Visibilité</h2></header><div class="corps petit"><p>Marché : <strong>Cameroun (CM)</strong> — seul marché actif.</p><p class="texte-sourdine">Gabon, Congo : non activés (profils de marché en réglages).</p></div></section>
        <section class="panneau" aria-labelledby="t-hist"><header><h2 id="t-hist">Historique</h2></header><div class="corps"><ul class="journal">
          <li><time>21 nov. 2026, 17:02</time><span>Prix AMBRE-30 : 21 000 → 22 000 FCFA</span><span class="tres-petit texte-sourdine">A. Ngo (Direction)</span></li>
          <li><time>20 nov. 2026, 10:15</time><span>Fiche publiée</span><span class="tres-petit texte-sourdine">C. Eyenga (Catalogue)</span></li>
          <li><time>19 nov. 2026, 16:40</time><span>Brouillon créé</span><span class="tres-petit texte-sourdine">C. Eyenga (Catalogue)</span></li></ul></div></section>
      </aside>
    </div>
    <dialog id="dlg-publier" aria-labelledby="dlg-publier-t"><form method="dialog" class="dialogue"><h2 id="dlg-publier-t" style="font-size:20px">Publier « ${p.nom} » ?</h2><p>La fiche sera visible immédiatement sur BEAUTY Cameroun, sur le web et dans l’application mobile.</p><div class="actions"><button class="btn btn--discret" value="annuler">Annuler</button><button class="btn" value="ok" data-action="publier-ok" data-id="${p.id}">Publier maintenant</button></div></form></dialog>
    ${B.annot('Édition produit', 'Brouillon → Aperçu → Contrôle → Publication confirmée. Le bouton Publier reste focusable mais aria-disabled tant que la liste de contrôle n’est pas complète, et la raison est annoncée (aria-describedby). Catalogue : prix en lecture seule. Logistique : écran inaccessible.')}`);
};

/* ---------- Stock ---------- */
W.stock = () => {
  if (!W.peut('stock')) return W.page('stock', 'Stock', W.interdit());
  const lignes = N.produits.flatMap(p => p.variantes.map(v => ({ p, v })));
  const etat = v => { const d = N.dispo(v); return d === 0 ? N.statut(['erreur', 'refus', 'Rupture']) : d <= v.seuil ? N.statut(['attente', 'alerte', 'Stock bas']) : N.statut(['ok', 'ok', 'En stock']); };
  return W.page('stock', 'Stock', `
    <div class="w-titre"><div><h1>Stock</h1><p class="petit texte-sourdine">Un entrepôt · disponible = physique − réservé</p></div><div class="actions"><button class="btn btn--discret">${N.ico('televerser')}Réception fournisseur</button></div></div>
    <div class="panneau tableau-cadre"><table class="tableau empilable"><caption class="sr-only">Stock par SKU</caption><thead><tr><th scope="col">SKU</th><th scope="col">Produit</th><th scope="col" class="nombre">Physique</th><th scope="col" class="nombre">Réservé</th><th scope="col" class="nombre">Disponible</th><th scope="col" class="nombre">Seuil</th><th scope="col">État</th><th scope="col"><span class="sr-only">Actions</span></th></tr></thead>
    <tbody>${lignes.map(({ p, v }) => `<tr><td data-libelle="SKU" class="num">${v.sku}</td><td data-libelle="Produit">${p.nom} · ${v.libelle}${p.statut !== 'publie' ? ' <span class="texte-sourdine">(brouillon)</span>' : ''}</td><td data-libelle="Physique" class="nombre">${v.physique}</td><td data-libelle="Réservé" class="nombre">${v.reserve}</td><td data-libelle="Disponible" class="nombre"><strong>${N.dispo(v)}</strong></td><td data-libelle="Seuil" class="nombre">${v.seuil}</td><td data-libelle="État">${etat(v)}</td><td data-libelle="Actions"><button class="btn btn--compact btn--discret" data-action="ajuster" data-sku="${v.sku}">Ajuster<span class="sr-only"> ${v.sku}</span></button></td></tr>`).join('')}</tbody></table></div>
    <section class="panneau" aria-labelledby="t-mvt"><header><h2 id="t-mvt">Derniers mouvements</h2></header><div class="corps tableau-cadre"><table class="tableau empilable"><thead><tr><th scope="col">Date (Douala)</th><th scope="col">SKU</th><th scope="col">Type</th><th scope="col" class="nombre">Quantité</th><th scope="col">Motif / référence</th><th scope="col">Opérateur</th></tr></thead><tbody>
      <tr><td data-libelle="Date" class="num">${N.date('2026-11-22T09:44:02Z')}</td><td data-libelle="SKU">ECLAT-30</td><td data-libelle="Type">Réservation convertie</td><td data-libelle="Quantité" class="nombre">−1</td><td data-libelle="Motif">NV-24117</td><td data-libelle="Opérateur">Système</td></tr>
      <tr><td data-libelle="Date" class="num">${N.date('2026-11-22T08:20:00Z')}</td><td data-libelle="SKU">AMBRE-50</td><td data-libelle="Type">Réservation libérée</td><td data-libelle="Quantité" class="nombre">+1</td><td data-libelle="Motif">NV-24115 expirée</td><td data-libelle="Opérateur">Système</td></tr>
      <tr><td data-libelle="Date" class="num">${N.date('2026-11-21T08:00:00Z')}</td><td data-libelle="SKU">IRIS-50</td><td data-libelle="Type">Réception</td><td data-libelle="Quantité" class="nombre">+6</td><td data-libelle="Motif">Bon fournisseur BF-0192</td><td data-libelle="Opérateur">L. Mbarga</td></tr>
    </tbody></table></div></section>
    <dialog id="dlg-ajuster" aria-labelledby="dlg-ajuster-t"><form method="dialog" class="dialogue"><h2 id="dlg-ajuster-t" style="font-size:20px">Ajuster <span id="dlg-sku"></span></h2>
      <div class="champ"><label for="aj-type">Type de mouvement</label><select id="aj-type" class="saisie"><option>Réception fournisseur</option><option>Correction d’inventaire</option><option>Casse ou perte</option><option>Retour inspecté — remise en stock</option></select></div>
      <div class="champ"><label for="aj-qte">Quantité (+ ou −)</label><input id="aj-qte" class="saisie" inputmode="numeric" value="+1"></div>
      <div class="champ"><label for="aj-motif">Motif ou référence</label><input id="aj-motif" class="saisie" required><span class="aide">Obligatoire. Le mouvement est horodaté et attribué.</span></div>
      <div class="actions"><button class="btn btn--discret" value="annuler">Annuler</button><button class="btn" value="ok">Enregistrer le mouvement</button></div></form></dialog>
    ${B.annot('Stock', 'Aucune saisie directe de quantité : chaque changement est un mouvement typé avec motif. Le stock d’un retour remonte seulement après inspection. Ruptures et stocks bas : libellé + icône, pas seulement la couleur.')}`);
};

/* ---------- Commandes ---------- */
W.commandes = q => {
  if (!W.peut('commandes')) return W.page('commandes', 'Commandes', W.interdit());
  const f = q.get('f') || 'toutes';
  const filtres = { apreparer: c => c.logistique === 'apreparer' || c.logistique === 'preparation', attente: c => c.paiement === 'pending', rapprocher: c => c.paiement === 'review', expediees: c => ['expediee', 'livree'].includes(c.logistique), retours: c => c.logistique === 'retour', toutes: () => true };
  const liste = N.commandes.filter(filtres[f]);
  return W.page('commandes', 'Commandes', `
    <div class="w-titre"><div><h1>Commandes</h1><p class="petit texte-sourdine">Horaires affichés à l’heure de Douala</p></div></div>
    <div class="onglets">${[['apreparer', 'À préparer'], ['attente', 'En attente de paiement'], ['rapprocher', 'À rapprocher'], ['expediees', 'Expédiées'], ['retours', 'Retours'], ['toutes', 'Toutes']].map(([k, t]) => `<a href="#/ws/commandes?f=${k}" ${f === k ? 'aria-current="page"' : ''}>${t}<span class="n">${N.commandes.filter(filtres[k]).length}</span></a>`).join('')}</div>
    <div class="panneau tableau-cadre">${liste.length ? W.tableCommandes(liste) : `<div class="vide" style="padding:24px"><p>Aucune commande dans cette vue.</p></div>`}</div>`);
};

W.commande = ref => {
  if (!W.peut('commandes')) return W.page('commandes', 'Commandes', W.interdit());
  const c = N.commande(ref);
  if (!c) return W.page('commandes', 'Commandes', '<p>Commande introuvable.</p>');
  const total = N.totalCommande(c);
  const z = N.zones.find(x => x.id === c.zone);
  let actions = '';
  if (W.peut('expedier')) {
    if (c.logistique === 'apreparer') actions = `<button class="btn" data-action="cmd-etape" data-ref="${c.ref}" data-vers="preparation">${N.ico('boite')}Marquer en préparation</button>`;
    if (c.logistique === 'preparation') actions = `<button class="btn" data-action="cmd-expedier" data-ref="${c.ref}">${N.ico('camion')}Saisir l’expédition</button>`;
    if (c.logistique === 'expediee') actions = `<button class="btn btn--discret" data-action="cmd-etape" data-ref="${c.ref}" data-vers="livree">${N.ico('ok')}Marquer livrée</button>`;
    if (c.logistique === 'retour') actions = `<button class="btn btn--discret">${N.ico('demitour')}Réceptionner le retour</button>`;
  }
  const ecart = c.paiement === 'review' ? `<div class="avis avis--erreur" role="alert">${N.ico('alerte')}<div><strong>Incohérence à rapprocher</strong><p>${c.ecart}</p>
    ${W.peut('rapprocher') ? `<div class="actions-avis"><button class="btn btn--compact">Réaffecter le stock disponible (1)</button><button class="btn btn--compact btn--discret">Préparer un remboursement</button><button class="btn btn--compact btn--discret">Marquer comme rapproché…</button></div><p class="tres-petit">Chaque action exige une note et reste tracée. Le remboursement suit la procédure validée avec le prestataire.</p>` : `<p class="petit"><strong>En attente de décision de la Direction.</strong> Ne pas préparer.</p>`}</div></div>` : '';
  return W.page('commandes', `<a href="#/ws/commandes">Commandes</a> › ${c.ref}`, `
    <div class="w-titre"><div><h1>Commande ${c.ref}</h1><p class="ligne envelopper" style="margin-top:8px">${N.statut(N.statutPaiementW[c.paiement])}${N.statut(N.statutLogistiqueW[c.logistique])}<span class="petit texte-sourdine num">${N.date(c.date)}</span></p></div><div class="actions">${actions}</div></div>
    ${E.avisW ? `<div class="avis avis--ok" role="status">${N.ico('ok')}<div>${E.avisW}</div></div>` : ''}
    ${ecart}
    ${c.retour ? `<div class="avis avis--info">${N.ico('demitour')}<div><strong>Retour demandé</strong><p>${c.retour}</p></div></div>` : ''}
    <div class="disposition-edition">
      <div class="pile">
        <section class="panneau" aria-labelledby="t-lignes"><header><h2 id="t-lignes">Articles (prix figés à la commande)</h2></header><div class="corps tableau-cadre"><table class="tableau"><thead><tr><th scope="col">SKU</th><th scope="col">Article</th><th scope="col" class="nombre">Qté</th><th scope="col" class="nombre">Prix unitaire</th><th scope="col" class="nombre">Total</th></tr></thead><tbody>
          ${c.lignes.map(([sku, q, m]) => { const { p, v } = N.varianteSku(sku); return `<tr><td class="num">${sku}</td><td>${p.nom} · ${v.libelle}</td><td class="nombre">${q}</td><td class="nombre">${N.prix(m)}</td><td class="nombre">${N.prix(q * m)}</td></tr>`; }).join('')}
          <tr><td></td><td>Livraison ${z.libelle}</td><td></td><td></td><td class="nombre">${N.prix(c.frais)}</td></tr>
          <tr><th scope="row" colspan="4" style="text-align:right;background:none">Total</th><td class="nombre"><strong>${N.prix(total)}</strong></td></tr></tbody></table></div></section>
        <section class="panneau" aria-labelledby="t-pay"><header><h2 id="t-pay">Paiement</h2><span class="petit texte-sourdine">${N.operateurs[c.operateur].libelle} · prestataire simulé</span></header><div class="corps tableau-cadre"><table class="tableau empilable"><thead><tr><th scope="col">Réf. marchande</th><th scope="col">Id prestataire</th><th scope="col">Statut vérifié</th><th scope="col" class="nombre">Montant</th><th scope="col">Horodatage</th></tr></thead><tbody>
          ${c.tentatives.map(t => `<tr><td data-libelle="Réf." class="num">${t.ref}</td><td data-libelle="Id" class="num">${t.fournisseur}</td><td data-libelle="Statut">${t.statut}</td><td data-libelle="Montant" class="nombre">${N.prix(t.montant).replace('FCFA', 'XAF')}</td><td data-libelle="Horodatage" class="num">${N.date(t.le)}</td></tr>`).join('')}</tbody></table>
          <p class="tres-petit texte-sourdine">Une seule tentative active par commande. Un webhook rejoué est ignoré (clé d’idempotence).</p></div></section>
        <section class="panneau" aria-labelledby="t-journal"><header><h2 id="t-journal">Journal</h2></header><div class="corps"><ul class="journal">${c.evenements.map(([d, t]) => `<li><time>${N.date(d)}</time><span>${t}</span></li>`).join('')}</ul></div></section>
      </div>
      <aside>
        <section class="panneau" aria-labelledby="t-livr"><header><h2 id="t-livr">Livraison</h2></header><div class="corps petit">
          ${W.peut('adresses') ? `<p><strong>${c.client}</strong><br>${c.tel}<br>${c.quartier}, ${z.libelle}${c.repere ? `<br>Repère : ${c.repere}` : ''}</p>` : `<p class="masque">${N.ico('cadenas', 'ico-s')}Coordonnées masquées pour votre rôle</p>`}
          <p>Zone ${z.libelle} · ${z.delai}</p>
          ${c.transport ? `<p><strong>Transport :</strong> ${c.transport.transporteur}<br>N° de suivi : <span class="num">${c.transport.numero}</span></p>` : ''}
        </div></section>
        ${W.peut('rembourser') ? `<section class="panneau" aria-labelledby="t-fin"><header><h2 id="t-fin">Rapprochement financier</h2></header><div class="corps petit"><p>Réglement : ${c.paiement === 'paid' || c.paiement === 'review' ? N.prix(total).replace('FCFA', 'XAF') : '—'}<br>Frais prestataire : à importer<br>Versement : non rapproché</p></div></section>` : ''}
      </aside>
    </div>
    <dialog id="dlg-expedier" aria-labelledby="dlg-exp-t"><form method="dialog" class="dialogue"><h2 id="dlg-exp-t" style="font-size:20px">Saisir l’expédition de ${c.ref}</h2>
      <div class="champ"><label for="ex-tr">Transporteur</label><select id="ex-tr" class="saisie"><option>Coursier partenaire (fictif)</option><option>Remise en main propre</option></select></div>
      <div class="champ"><label for="ex-num">Numéro de suivi <span class="facultatif">(facultatif)</span></label><input id="ex-num" class="saisie"></div>
      <p class="petit">Le client voit « Expédiée » sur son suivi et reçoit un e-mail transactionnel.</p>
      <div class="actions"><button class="btn btn--discret" value="annuler">Annuler</button><button class="btn" value="ok" data-action="cmd-expedier-ok" data-ref="${c.ref}">Confirmer l’expédition</button></div></form></dialog>
    ${B.annot('Commande détaillée', 'Actions dans l’ordre du flux : À préparer → En préparation → Expédiée → Livrée → retour éventuel. Les actions qui touchent stock ou client demandent confirmation. Coordonnées visibles pour Direction et Logistique seulement.')}`);
};

/* ---------- Médiathèque ---------- */
W.medias = () => {
  if (!W.peut('medias')) return W.page('medias', 'Médias', W.interdit());
  const m = N.medias.find(x => x.id === E.mediaOuvert);
  return W.page('medias', 'Médias', `
    <div class="w-titre"><div><h1>Médiathèque</h1><p class="petit texte-sourdine">${N.medias.length} visuels · originaux privés, dérivés publiés</p></div></div>
    <div class="depot">${N.ico('televerser', 'ico-l')}<p><strong>Déposer des images</strong> ou <button class="btn btn--compact btn--discret">Parcourir</button></p><p class="tres-petit texte-sourdine">JPEG, PNG ou WebP · 10 Mo et 6000 px maximum · métadonnées retirées, image réencodée, tailles dérivées générées.</p></div>
    <div class="barre-filtres"><div class="champ"><label for="m-f">Afficher</label><select id="m-f" class="saisie"><option>Tous les visuels</option><option>Sans texte alternatif</option><option>Droits non consignés ou expirant</option><option>Non utilisés</option></select></div></div>
    <ul class="grille-medias">${N.medias.map(x => `<li class="media"><button class="ouvrir" data-action="media" data-id="${x.id}" aria-label="Ouvrir ${x.fichier}">${B.visuel(x.photo ? { photo: x.photo, alt: '' } : null)}</button><div class="infos"><strong>${x.fichier}</strong>
      ${x.alt ? N.statut(['ok', 'ok', 'Texte alternatif']) : N.statut(['erreur', 'alerte', 'Texte alternatif manquant'])}
      ${/non consignés/.test(x.droits) ? N.statut(['attente', 'alerte', 'Droits à consigner']) : `<span class="texte-sourdine">${x.droits}</span>`}
      <span class="texte-sourdine">${x.statut === 'publie' ? `Publié · ${x.usages} usage(s)` : 'Privé'}</span></div></li>`).join('')}</ul>
    ${m ? `<section class="panneau" aria-labelledby="t-media" id="detail-media" tabindex="-1"><header><h2 id="t-media">${m.fichier}</h2><button class="btn btn--compact btn--discret" data-action="media" data-id="">Fermer</button></header><div class="corps"><div class="detail-media">${B.visuel(m.photo ? { photo: m.photo, alt: m.alt } : null)}
      <div class="pile"><p class="petit texte-sourdine">${m.dims} px · ${m.statut === 'publie' ? 'dérivés 400/800/1600 px publiés' : 'original privé, non publié'}</p>
      <div class="champ"><label for="m-alt">Texte alternatif</label><textarea id="m-alt" class="saisie" ${m.alt ? '' : 'aria-invalid="true" aria-describedby="m-alt-err"'}>${N.esc(m.alt)}</textarea>${m.alt ? '<span class="aide">Décrit le produit tel qu’il apparaît, sans allégation.</span>' : `<p class="erreur-champ" id="m-alt-err">${N.ico('alerte', 'ico-s')}Obligatoire avant toute publication.</p>`}</div>
      <div class="grille-champs deux"><div class="champ"><label for="m-src">Source et titulaire des droits</label><input id="m-src" class="saisie" value="${N.esc(m.droits)}"></div><div class="champ"><label for="m-fin">Fin des droits <span class="facultatif">(si limitée)</span></label><input id="m-fin" class="saisie" type="date"></div></div>
      <fieldset><legend class="legende">Usages autorisés</legend><label class="case"><input type="checkbox" checked><span>Site et application BEAUTY</span></label><label class="case"><input type="checkbox"><span>Réseaux sociaux et campagnes</span></label></fieldset>
      <div class="ligne envelopper"><button class="btn">Enregistrer</button>${m.statut === 'prive' ? '<button class="btn btn--discret" aria-disabled="true" aria-describedby="m-alt-err">Publier les dérivés</button>' : ''}</div></div></div></div></section>` : ''}
    ${B.annot('Médiathèque', 'Un visuel ne peut être publié qu’avec texte alternatif et droits consignés. Les visuels générés de démonstration sont étiquetés comme tels et ne doivent pas servir aux vraies fiches.')}`);
};

/* ---------- Campagnes ---------- */
W.campagnes = () => {
  if (!W.peut('campagnes')) return W.page('campagnes', 'Campagnes', W.interdit());
  const st = { encours: ['ok', 'campagne', 'En cours'], programmee: ['attente', 'calendrier', 'Programmée'], terminee: ['neutre', 'ok', 'Terminée'] };
  return W.page('campagnes', 'Campagnes', `
    <div class="w-titre"><div><h1>Campagnes éditoriales</h1><p class="petit texte-sourdine">Mises en avant BEAUTY et liens de campagne. Budgets et diffusion restent dans les régies.</p></div><div class="actions"><button class="btn">${N.ico('plus')}Nouvelle campagne</button></div></div>
    <div class="panneau tableau-cadre"><table class="tableau empilable"><thead><tr><th scope="col">Campagne</th><th scope="col">Emplacement</th><th scope="col">Période (Douala)</th><th scope="col">Canal prévu</th><th scope="col">Statut</th></tr></thead><tbody>
      ${N.campagnes.map(c => `<tr><td data-libelle="Campagne"><a href="#/ws/campagnes/${c.id}">${c.nom}</a></td><td data-libelle="Emplacement">${c.emplacement}</td><td data-libelle="Période" class="num">${N.date(c.debut)} → ${N.date(c.fin)}</td><td data-libelle="Canal">${c.canal}</td><td data-libelle="Statut">${N.statut(st[c.statut])}</td></tr>`).join('')}</tbody></table></div>`);
};

W.campagne = id => {
  if (!W.peut('campagnes')) return W.page('campagnes', 'Campagnes', W.interdit());
  const c = N.campagnes.find(x => x.id === id);
  if (!c) return W.page('campagnes', 'Campagnes', '<p>Campagne introuvable.</p>');
  const utm = `https://beauty.example.com/collection/${c.collection}?utm_source=${c.utm.source}&utm_medium=${c.utm.medium}&utm_campaign=${c.utm.campaign}`;
  const loc = iso => new Date(new Date(iso).getTime() + 3600e3).toISOString().slice(0, 16);
  /* Frise : 1er nov. → 31 déc. */
  const t0 = Date.parse('2026-11-01T00:00:00Z'), t1 = Date.parse('2027-01-01T00:00:00Z');
  const pc = t => ((t - t0) / (t1 - t0) * 100).toFixed(2);
  const seg = N.campagnes.filter(x => x.emplacement === c.emplacement).map(x => `<div class="seg campagne" style="left:${pc(Date.parse(x.debut))}%;width:${pc(Date.parse(x.fin)) - pc(Date.parse(x.debut))}%;${x.id === c.id ? 'outline:3px solid var(--or);outline-offset:-3px' : 'opacity:.75'}">${x.nom}</div>`).join('');
  return W.page('campagnes', `<a href="#/ws/campagnes">Campagnes</a> › ${c.nom}`, `
    <div class="w-titre"><div><p>${N.statut(c.statut === 'encours' ? ['ok', 'campagne', 'En cours'] : c.statut === 'programmee' ? ['attente', 'calendrier', 'Programmée'] : ['neutre', 'ok', 'Terminée'])}</p><h1 style="margin-top:6px">${c.nom}</h1></div><div class="actions"><button class="btn btn--discret">Enregistrer</button><button class="btn">Programmer</button></div></div>
    <section class="panneau" aria-labelledby="t-frise"><header><h2 id="t-frise">Planning de l’emplacement « ${c.emplacement} »</h2><span class="petit texte-sourdine">nov. → déc. 2026</span></header><div class="corps">
      <div class="frise" role="img" aria-label="Contenu permanent hors campagnes ; ${N.campagnes.map(x => `${x.nom} du ${N.date(x.debut)} au ${N.date(x.fin)}`).join(' ; ')}"><div class="seg permanent" style="left:0;right:0"></div>${seg}<span class="maintenant" style="left:${pc(Date.parse('2026-11-22T10:00:00Z'))}%"></span></div>
      <p class="tres-petit texte-sourdine">Fond sable : contenu permanent. Prune : campagnes. Trait rouge : maintenant. Hors période, l’accueil revient automatiquement au contenu permanent. Deux campagnes ne peuvent pas se chevaucher sur le même emplacement.</p></div></section>
    <div class="disposition-edition">
      <form class="formulaire-w" onsubmit="return false">
        <section class="panneau" aria-labelledby="t-contenu"><header><h2 id="t-contenu">Contenu</h2></header><div class="corps">
          <div class="champ"><label for="c-titre">Titre éditorial</label><input id="c-titre" class="saisie" value="${N.esc(c.titre)}"><span class="aide">Instrument Serif sur BEAUTY. 40 caractères conseillés.</span></div>
          <div class="grille-champs deux"><div class="champ"><label for="c-coll">Collection liée</label><select id="c-coll" class="saisie"><option>Rituel Éclat</option></select></div><div class="champ"><label for="c-media">Visuel</label><select id="c-media" class="saisie">${N.medias.filter(m => m.alt).map(m => `<option ${m.id === c.media ? 'selected' : ''}>${m.fichier}</option>`).join('')}</select><span class="aide">Seuls les visuels avec texte alternatif et droits consignés sont proposés.</span></div></div>
        </div></section>
        <section class="panneau" aria-labelledby="t-periode"><header><h2 id="t-periode">Période</h2><span class="petit texte-sourdine">Fuseau Africa/Douala (UTC+1)</span></header><div class="corps"><div class="grille-champs deux">
          <div class="champ"><label for="c-debut">Début</label><input id="c-debut" class="saisie" type="datetime-local" value="${loc(c.debut)}"></div>
          <div class="champ"><label for="c-fin">Fin</label><input id="c-fin" class="saisie" type="datetime-local" value="${loc(c.fin)}"></div></div>
          <p class="petit">À la fin : <strong>retour au contenu permanent</strong> et retrait du visuel de l’accueil.</p></div></section>
        <section class="panneau" aria-labelledby="t-diff"><header><h2 id="t-diff">Diffusion prévue (lancement manuel)</h2></header><div class="corps">
          <div class="grille-champs deux"><div class="champ"><label for="c-angle">Angle</label><input id="c-angle" class="saisie" value="${N.esc(c.angle)}"></div><div class="champ"><label for="c-canal">Canal prévu</label><select id="c-canal" class="saisie">${['instagram', 'facebook', 'whatsapp', 'tiktok', 'e-mail (base autorisée)'].map(x => `<option ${x === c.canal ? 'selected' : ''}>${x}</option>`).join('')}</select></div></div>
          <div class="champ"><label for="c-utm">Lien de campagne UTM</label><div class="ligne"><input id="c-utm" class="saisie" readonly value="${utm}"><button class="btn btn--discret btn--compact" data-action="copier" style="flex:none">${N.ico('copier')}Copier</button></div><span class="aide">Généré à partir du canal et du nom. Domaine d’exemple fictif.</span></div>
        </div></section>
      </form>
      <aside><section class="panneau" aria-labelledby="t-ap"><header><h2 id="t-ap">Aperçu accueil (390 px)</h2></header><div class="corps">
        <div class="ouverture" style="min-height:300px;margin:0"><img src="${N.photos[c.media === 'hero' ? 'hero' : c.media].petit}" alt=""><span class="etiquette-demo">Visuel de démonstration</span><div class="copie" style="padding:18px"><p class="surtitre">Collection Rituel Éclat</p><p class="titre-edito" style="font-size:34px;color:var(--ivoire)">${c.titre}</p><span class="btn btn--or btn--compact" aria-hidden="true">Découvrir la collection</span></div></div>
      </div></section></aside>
    </div>
    ${B.annot('Campagne planifiée', 'WORKSHOP garde l’angle, le canal prévu et le lien UTM ; aucun appel aux régies. Programmer demande une période valide sans chevauchement et un visuel conforme.')}`);
};

/* ---------- Réglages ---------- */
W.reglages = () => {
  if (!W.peut('reglages')) return W.page('reglages', 'Réglages', W.interdit());
  return W.page('reglages', 'Réglages', `
    <div class="w-titre"><h1>Réglages</h1></div>
    <section class="panneau" aria-labelledby="t-marches"><header><h2 id="t-marches">Profils de marché</h2></header><div class="corps tableau-cadre"><table class="tableau empilable"><thead><tr><th scope="col">Pays</th><th scope="col">Devise</th><th scope="col">Langue</th><th scope="col">Fuseau</th><th scope="col">Opérateurs</th><th scope="col">Prestataire</th><th scope="col">Statut</th></tr></thead><tbody>
      <tr><td data-libelle="Pays">Cameroun (CM)</td><td data-libelle="Devise">XAF · affichage FCFA</td><td data-libelle="Langue">fr (en préparé)</td><td data-libelle="Fuseau">Africa/Douala</td><td data-libelle="Opérateurs">MTN MoMo, Orange Money</td><td data-libelle="Prestataire">Simulé (recette)</td><td data-libelle="Statut">${N.statut(['ok', 'ok', 'Actif'])}</td></tr>
      <tr><td data-libelle="Pays">Gabon (GA)</td><td data-libelle="Devise">XAF</td><td data-libelle="Langue">fr</td><td data-libelle="Fuseau">Africa/Libreville</td><td data-libelle="Opérateurs">À qualifier</td><td data-libelle="Prestataire">—</td><td data-libelle="Statut">${N.statut(['neutre', 'cadenas', 'Non activé'])}</td></tr>
      <tr><td data-libelle="Pays">Congo (CG)</td><td data-libelle="Devise">XAF</td><td data-libelle="Langue">fr</td><td data-libelle="Fuseau">Africa/Brazzaville</td><td data-libelle="Opérateurs">À qualifier</td><td data-libelle="Prestataire">—</td><td data-libelle="Statut">${N.statut(['neutre', 'cadenas', 'Non activé'])}</td></tr></tbody></table></div></section>
    <section class="panneau" aria-labelledby="t-zones"><header><h2 id="t-zones">Zones livrables — Cameroun</h2><span class="petit texte-sourdine">Valeurs de recette à faire valider par la logistique</span></header><div class="corps tableau-cadre"><table class="tableau empilable"><thead><tr><th scope="col">Zone</th><th scope="col" class="nombre">Frais</th><th scope="col">Délai</th><th scope="col">Quartiers desservis</th></tr></thead><tbody>${N.zones.map(z => `<tr><td data-libelle="Zone">${z.libelle}</td><td data-libelle="Frais" class="nombre">${N.prix(z.frais)}</td><td data-libelle="Délai">${z.delai}</td><td data-libelle="Quartiers">${z.quartiers.join(', ')}</td></tr>`).join('')}</tbody></table></div></section>
    <section class="panneau" aria-labelledby="t-users"><header><h2 id="t-users">Équipe et rôles</h2><button class="btn btn--compact">Inviter</button></header><div class="corps tableau-cadre"><table class="tableau empilable"><thead><tr><th scope="col">Personne</th><th scope="col">Rôle</th><th scope="col">MFA</th><th scope="col">Dernière connexion</th></tr></thead><tbody>${Object.values(N.roles).map((r, i) => `<tr><td data-libelle="Personne">${r.personne.split(' (')[0]}</td><td data-libelle="Rôle">${r.libelle}</td><td data-libelle="MFA">${N.statut(['ok', 'bouclier', 'Activée'])}</td><td data-libelle="Connexion" class="num">${N.date(`2026-11-2${2 - i}T08:0${i}:00Z`)}</td></tr>`).join('')}</tbody></table></div></section>`);
};

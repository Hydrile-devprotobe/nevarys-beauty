/* NÉVARYS BEAUTY — écrans du prototype.
   Chaque fonction rend un écran ; E (état du prototype) est défini dans app.js. */
'use strict';

const B = {};
const ico = N.ico;

B.visuel = (p, taille = 'petit', eager = false) => {
  if (p && p.photo) {
    const ph = N.photos[p.photo];
    return `<div class="visuel"><img src="${ph[taille]}" alt="${N.esc(p.alt || '')}" width="400" height="500" ${eager ? 'fetchpriority="high"' : 'loading="lazy"'} decoding="async"><span class="etiquette-demo">Visuel de démonstration</span></div>`;
  }
  return `<div class="visuel"><div class="visuel-provisoire" role="img" aria-label="Visuel provisoire${p ? ' — ' + N.esc(p.nom) : ''}"><img src="img/monogramme-nevarys-or.svg" alt=""><span>Visuel provisoire</span></div></div>`;
};

B.nbPanier = () => Object.values(E.panier).reduce((a, b) => a + b, 0);
B.lignes = () => Object.entries(E.panier).map(([sku, q]) => ({ ...N.varianteSku(sku), q })).filter(l => l.v);
B.sousTotal = () => B.lignes().reduce((t, l) => t + l.q * l.v.montant, 0);

B.annot = (titre, texte) => `<div class="annotation" role="note" aria-label="Annotation de conception"><strong>${titre}</strong><span>${texte}</span></div>`;

B.entete = actif => {
  const n = B.nbPanier();
  const lien = (h, t, k) => `<a href="${h}" ${actif === k ? 'aria-current="page"' : ''}>${t}</a>`;
  return `
  ${E.reseau === 'horsligne' ? `<div class="bandeau-reseau" role="status">${ico('horsligne')}<span><strong>Connexion perdue.</strong> Votre panier et votre commande restent enregistrés.</span><button class="btn btn--or" data-action="reseau-retour">Réessayer</button></div>` : ''}
  <header class="b-entete">
    <div class="interieur">
      <button class="btn-icone bouton-menu" aria-expanded="${E.menuOuvert ? 'true' : 'false'}" aria-controls="menu-mobile" data-action="menu">${ico(E.menuOuvert ? 'fermer' : 'menu')}<span class="sr-only">Menu</span></button>
      <a class="b-logo" href="#/"><img src="img/nevarys-beauty.svg" alt="NÉVARYS BEAUTY — accueil" width="168" height="46"></a>
      <nav class="b-nav" aria-label="Navigation principale">
        ${lien('#/boutique', 'Boutique', 'boutique')}${lien('#/collection/rituel-eclat', 'Rituel Éclat', 'collection')}${lien('#/boutique?cat=Soins', 'Soins', 'soins')}${lien('#/boutique?cat=Parfums', 'Parfums', 'parfums')}
      </nav>
      <a class="btn-icone" href="#/suivi" ${actif === 'suivi' ? 'aria-current="page"' : ''}>${ico('suivi')}<span class="sr-only">Suivi de commande</span></a>
      <a class="btn-icone" href="#/panier" ${actif === 'panier' ? 'aria-current="page"' : ''}>${ico('panier')}<span class="sr-only">Panier, ${n} article${n > 1 ? 's' : ''}</span>${n ? `<span class="pastille" aria-hidden="true">${n}</span>` : ''}</a>
    </div>
    <nav id="menu-mobile" class="b-menu-mobile" aria-label="Menu" ${E.menuOuvert ? '' : 'hidden'}>
      <a href="#/">Accueil</a><a href="#/boutique">Boutique</a><a href="#/collection/rituel-eclat">Rituel Éclat</a><a href="#/panier">Panier</a><a href="#/suivi">Suivi</a><a href="#/aide">Aide, livraison et retours</a>
    </nav>
    ${E.demo ? '<p class="bandeau-demo">MODE DÉMONSTRATION · données fictives</p>' : ''}
  </header>`;
};

B.pied = () => `
  <footer class="b-pied sur-prune">
    <div class="interieur">
      <div class="pile-s"><img src="img/nevarys-beauty-ivoire.svg" alt="NÉVARYS BEAUTY" width="160" height="44"><p class="petit">Livraison à Douala et Yaoundé (zones de recette). Paiement MTN MoMo et Orange Money. Prix en FCFA, taxes incluses selon statut fiscal à valider.</p></div>
      <div><h2 class="surtitre" style="color:var(--or)">Boutique</h2><ul><li><a href="#/boutique?cat=Soins">Soins</a></li><li><a href="#/boutique?cat=Parfums">Parfums</a></li></ul></div>
      <div><h2 class="surtitre" style="color:var(--or)">Commande</h2><ul><li><a href="#/suivi">Suivre une commande</a></li><li><a href="#/aide">Livraison et retours</a></li></ul></div>
      <div><h2 class="surtitre" style="color:var(--or)">Informations</h2><ul><li><a href="#/aide">CGV (à valider)</a></li><li><a href="#/aide">Confidentialité</a></li><li><a href="#/plan">Plan du prototype</a></li></ul></div>
    </div>
  </footer>`;

B.page = (actif, contenu, options = {}) => `<div class="beauty">${B.entete(actif)}<main id="contenu" class="b-principal" tabindex="-1">${contenu}</main>${options.sansPied ? '' : B.pied()}</div>`;

B.carte = p => {
  const dispo = p.variantes.some(v => v.actif && N.dispo(v) > 0);
  const plusieurs = p.variantes.length > 1;
  return `<li><a class="carte-produit" href="#/produit/${p.id}">
    ${B.visuel(p)}
    <span class="categorie">${p.categorie}</span>
    <span class="nom">${p.nom}</span>
    <span class="prix num">${plusieurs ? 'Dès ' : ''}${N.prix(N.prixMin(p))}</span>
    ${dispo ? '' : `<span class="dispo rupture">${ico('refus', 'ico-s')}Rupture de stock</span>`}
  </a></li>`;
};
B.squelettes = n => `<ul class="grille-produits" aria-hidden="true">${Array.from({ length: n }, () => '<li class="pile-s"><div class="squelette" style="aspect-ratio:4/5"></div><div class="squelette" style="height:12px;width:40%"></div><div class="squelette" style="height:22px;width:80%"></div><div class="squelette" style="height:14px;width:50%"></div></li>').join('')}</ul><p class="sr-only" role="status">Chargement du catalogue…</p>`;

B.repriseCommande = () => {
  const c = E.commande;
  if (!c || !['pending', 'review'].includes(c.statut)) return '';
  return `<div class="avis avis--attente" role="status" style="margin-top:16px">${ico('horloge')}<div><strong>Commande ${c.ref} : ${N.libellesPaiement[c.statut].toLowerCase()}.</strong><p>Vous pouvez reprendre là où vous vous êtes arrêté.</p><div class="actions-avis"><a class="btn btn--compact" href="#/suivi/${c.ref}">Reprendre le suivi</a></div></div></div>`;
};

/* ---------- Accueil ---------- */
B.accueil = () => {
  const camp = N.campagnes.find(c => c.statut === 'encours');
  const sel = ['eclat', 'ambre', 'velours', 'iris'].map(N.produit);
  const ouverture = camp && !E.campagneTerminee ? `
    <section class="ouverture" aria-labelledby="titre-ouverture">
      <img src="${N.photos.hero.grand}" srcset="${N.photos.hero.petit} 400w, ${N.photos.hero.grand} 830w" sizes="(min-width: 1240px) 1192px, 100vw" alt="" fetchpriority="high" width="830" height="748">
      <span class="etiquette-demo">Visuel de démonstration</span>
      <div class="copie">
        <p class="surtitre">Collection Rituel Éclat</p>
        <h1 id="titre-ouverture" class="titre-edito t-xxl">La beauté,<br>en signature.</h1>
        <p>Quatre soins pour une routine simple, matin et soir.</p>
        <div class="ligne envelopper"><a class="btn btn--or" href="#/collection/rituel-eclat">Découvrir la collection ${ico('fleche')}</a><a class="btn btn--lien" style="color:var(--ivoire)" href="#/boutique">Toute la boutique</a></div>
      </div>
    </section>` : `
    <section class="ouverture" aria-labelledby="titre-ouverture" style="min-height:320px">
      <div class="copie"><p class="surtitre">NÉVARYS BEAUTY</p><h1 id="titre-ouverture" class="titre-edito t-xxl">Soins et parfums,<br>choisis avec soin.</h1><a class="btn btn--or" href="#/boutique">Découvrir la boutique ${ico('fleche')}</a></div>
    </section>`;
  const grille = E.reseau === 'chargement' ? B.squelettes(4) : E.catalogueVide ? B.catalogueVide() : `<ul class="grille-produits">${sel.map(B.carte).join('')}</ul>`;
  return B.page('accueil', `
    ${B.repriseCommande()}
    ${ouverture}
    ${B.annot('Accueil · ouverture planifiée', `Contenu piloté par la campagne « ${camp.nom} » (WORKSHOP › Campagnes). À la fin prévue, le site revient au contenu permanent (bascule « Campagne terminée » dans le panneau Prototype). Une seule action principale par ouverture.`)}
    <section class="b-section" aria-labelledby="titre-selection">
      <div class="titre-section"><h2 id="titre-selection" class="titre-edito t-l">La sélection</h2><a href="#/boutique" class="btn--lien">Tout voir</a></div>
      ${grille}
    </section>
    <section class="b-section" aria-labelledby="titre-confiance">
      <h2 id="titre-confiance" class="sr-only">Livraison et paiement</h2>
      <ul class="grille-produits" style="list-style:none">
        <li class="pile-s">${ico('camion', 'ico-l')}<strong>Livraison par zone</strong><span class="petit texte-sourdine">Douala 1 500 FCFA, Yaoundé 2 000 FCFA (recette).</span></li>
        <li class="pile-s">${ico('telephone', 'ico-l')}<strong>Mobile Money</strong><span class="petit texte-sourdine">MTN MoMo ou Orange Money, validé sur votre téléphone.</span></li>
        <li class="pile-s">${ico('suivi', 'ico-l')}<strong>Suivi sans compte</strong><span class="petit texte-sourdine">Un lien privé pour retrouver votre commande.</span></li>
        <li class="pile-s">${ico('demitour', 'ico-l')}<strong>Retours encadrés</strong><span class="petit texte-sourdine">Conditions affichées avant paiement.</span></li>
      </ul>
    </section>`);
};

B.catalogueVide = () => `<div class="vide"><div class="rond">${ico('boutique', 'ico-l')}</div><h2 class="titre-edito t-m">La boutique se prépare</h2><p class="texte-sourdine">Aucun article n’est en vente pour le moment. Revenez bientôt.</p><a class="btn btn--discret" href="#/suivi">Suivre une commande existante</a></div>`;

/* ---------- Collection ---------- */
B.collection = () => {
  const c = N.collection;
  const prods = c.produits.map(N.produit).filter(p => p.statut === 'publie');
  return B.page('collection', `
    <section class="ouverture" aria-labelledby="titre-coll" style="min-height:340px">
      <img src="${N.photos.serum.grand}" alt="" width="500" height="650" style="object-position:center 30%">
      <span class="etiquette-demo">Visuel de démonstration</span>
      <div class="copie"><p class="surtitre">${c.surtitre}</p><h1 id="titre-coll" class="titre-edito t-xxl">${c.nom}</h1><p>${c.texte}</p></div>
    </section>
    <section class="b-section" aria-labelledby="titre-coll-liste">
      <div class="titre-section"><h2 id="titre-coll-liste" class="titre-edito t-l">${prods.length} soins</h2><a class="btn--lien" href="#/boutique">Toute la boutique</a></div>
      ${E.reseau === 'chargement' ? B.squelettes(4) : `<ul class="grille-produits">${prods.map(B.carte).join('')}</ul>`}
    </section>
    ${B.annot('Collection', 'Ordre des produits défini dans WORKSHOP. Un produit en rupture reste visible, marqué « Rupture de stock » en texte, pour ne pas casser la collection.')}`);
};

/* ---------- Catalogue filtrable ---------- */
B.boutique = q => {
  const cat = q.get('cat') || 'Tout';
  const rech = (q.get('q') || '').trim();
  const dispoSeul = q.get('dispo') === '1';
  const tri = q.get('tri') || 'selection';
  const pub = N.publies();
  /* N'afficher que les familles avec au moins un produit en vente. */
  const familles = ['Tout', ...new Set(pub.map(p => p.categorie))];
  let liste = pub.filter(p => (cat === 'Tout' || p.categorie === cat) &&
    `${p.nom} ${p.categorie}`.toLocaleLowerCase('fr').includes(rech.toLocaleLowerCase('fr')) &&
    (!dispoSeul || p.variantes.some(v => N.dispo(v) > 0)));
  if (tri === 'prix-asc') liste = [...liste].sort((a, b) => N.prixMin(a) - N.prixMin(b));
  if (tri === 'prix-desc') liste = [...liste].sort((a, b) => N.prixMin(b) - N.prixMin(a));
  const url = (k, v) => { const n = new URLSearchParams(q); if (v === null) n.delete(k); else n.set(k, v); return `#/boutique?${n}`; };
  let resultat;
  if (E.reseau === 'chargement') resultat = B.squelettes(6);
  else if (E.catalogueVide) resultat = B.catalogueVide();
  else if (!liste.length) resultat = `<div class="vide"><div class="rond">${ico('recherche', 'ico-l')}</div><h2 class="titre-edito t-m">Aucun article ne correspond</h2><p class="texte-sourdine">Essayez un autre mot ou retirez un filtre.</p><a class="btn btn--discret" href="#/boutique">Effacer les filtres</a></div>`;
  else resultat = `<ul class="grille-produits">${liste.map(B.carte).join('')}</ul>`;
  const actif = cat === 'Soins' ? 'soins' : cat === 'Parfums' ? 'parfums' : 'boutique';
  return B.page(actif, `
    <div class="b-section" style="padding-top:24px"><h1 class="titre-edito t-xl">${cat === 'Tout' ? 'Boutique' : cat}</h1></div>
    <div class="catalogue-disposition">
      <form class="filtres" role="search" data-form="recherche" aria-label="Filtrer le catalogue">
        <div class="recherche">${ico('recherche')}<label class="sr-only" for="q">Rechercher un produit</label><input id="q" name="q" class="saisie" type="search" value="${N.esc(rech)}" placeholder="Rechercher un produit" enterkeyhint="search"></div>
        <div role="group" aria-label="Famille" class="puces">${familles.map(f => `<a class="puce" href="${url('cat', f === 'Tout' ? null : f)}" aria-pressed="${f === cat}" role="button">${f}</a>`).join('')}</div>
        <label class="case"><input type="checkbox" data-action="filtre-dispo" ${dispoSeul ? 'checked' : ''}> <span>Disponibles uniquement</span></label>
        <div class="champ"><label for="tri">Trier par</label><select id="tri" class="saisie" data-action="tri"><option value="selection" ${tri === 'selection' ? 'selected' : ''}>Sélection NÉVARYS</option><option value="prix-asc" ${tri === 'prix-asc' ? 'selected' : ''}>Prix croissant</option><option value="prix-desc" ${tri === 'prix-desc' ? 'selected' : ''}>Prix décroissant</option></select></div>
      </form>
      <section aria-labelledby="titre-resultats">
        <h2 id="titre-resultats" class="compte-resultats" aria-live="polite">${E.reseau === 'chargement' ? 'Chargement…' : `${liste.length} article${liste.length > 1 ? 's' : ''}`}</h2>
        <div style="margin-top:12px">${resultat}</div>
      </section>
    </div>
    ${B.annot('Catalogue', 'La famille Vestiaire existe dans WORKSHOP (brouillon) mais n’apparaît pas : seules les familles comptant un article publié sont proposées. Les filtres sont des liens partageables (paramètres d’URL) et fonctionnent sans JavaScript côté Django.')}`);
};

/* ---------- Fiche produit ---------- */
B.produit = id => {
  const p = N.produit(id);
  if (!p || p.statut !== 'publie') return B.page('boutique', `<div class="vide"><div class="rond">${ico('info', 'ico-l')}</div><h1 class="titre-edito t-l">Cet article n’est pas disponible</h1><p class="texte-sourdine">Il a pu être retiré de la vente.</p><a class="btn" href="#/boutique">Voir la boutique</a></div>`);
  if (E.reseau === 'chargement') return B.page('boutique', `<div class="fiche" aria-busy="true"><div class="squelette" style="aspect-ratio:4/5"></div><div class="pile"><div class="squelette" style="height:14px;width:30%"></div><div class="squelette" style="height:44px;width:80%"></div><div class="squelette" style="height:28px;width:40%"></div><div class="squelette" style="height:48px"></div></div></div><p class="sr-only" role="status">Chargement de la fiche…</p>`);
  const sku = E.variante[id] && p.variantes.find(v => v.sku === E.variante[id]) ? E.variante[id] : (p.variantes.find(v => N.dispo(v) > 0) || p.variantes[0]).sku;
  const v = p.variantes.find(x => x.sku === sku);
  const d = N.dispo(v);
  const dispo = d === 0 ? `<p class="dispo-fiche rupture">${ico('refus')}Rupture de stock pour ${v.libelle}</p>`
    : d <= 2 ? `<p class="dispo-fiche bas">${ico('horloge')}Plus que ${d} en stock</p>`
      : `<p class="dispo-fiche ok">${ico('ok')}En stock</p>`;
  const bloque = E.commande && ['pending', 'review'].includes(E.commande.statut);
  const bouton = d === 0 ? `<button class="btn btn--bloc" disabled>Indisponible</button>`
    : bloque ? `<a class="btn btn--bloc btn--discret" href="#/suivi/${E.commande.ref}">Paiement en cours — voir le suivi</a>`
      : `<button class="btn btn--bloc" data-action="ajouter" data-sku="${v.sku}">${ico('panier')}Ajouter au panier</button>`;
  return B.page('boutique', `
    <nav aria-label="Fil d’Ariane" class="petit" style="padding-top:16px"><a href="#/boutique">Boutique</a> › <a href="#/boutique?cat=${p.categorie}">${p.categorie}</a> › <span aria-current="page">${p.nom}</span></nav>
    <article class="fiche">
      <div class="galerie">${B.visuel(p, 'grand', true)}
        ${p.photo ? `<div class="vignettes" role="group" aria-label="Photos"><button aria-pressed="true" aria-label="Photo 1 : packshot">${B.visuel(p)}</button><button aria-pressed="false" aria-label="Photo 2 : texture (à produire)">${B.visuel(null)}</button></div>` : ''}
      </div>
      <div class="pile">
        <div><p class="surtitre">${p.categorie}</p><h1 class="titre-edito t-xl">${p.nom}</h1></div>
        <p class="prix-fiche num" aria-live="polite"><span class="sr-only">Prix : </span>${N.prix(v.montant)}</p>
        <p>${p.accroche}</p>
        <fieldset>
          <legend class="legende">${p.categorie === 'Vestiaire' ? 'Taille' : 'Contenance'} : ${v.libelle}</legend>
          <div class="options">${p.variantes.map(x => `<label class="option"><input type="radio" name="variante" value="${x.sku}" data-action="variante" data-produit="${p.id}" ${x.sku === sku ? 'checked' : ''}><span>${x.libelle}<small>${N.dispo(x) ? N.prix(x.montant) : 'Épuisé'}</small></span></label>`).join('')}</div>
        </fieldset>
        ${dispo}
        <div class="barre-achat">
          <div class="resume"><strong class="num">${N.prix(v.montant)}</strong><span>${p.nom} · ${v.libelle}</span></div>
          ${bouton}
        </div>
        <div class="encart-livraison">
          <div class="ligne">${ico('camion')}<div><strong>Livraison</strong><br><span class="petit">Douala 1 500 FCFA (24 à 48 h) · Yaoundé 2 000 FCFA (48 à 72 h). Quartiers desservis listés à l’étape suivante.</span></div></div>
          <div class="ligne">${ico('telephone')}<div><strong>Paiement Mobile Money</strong><br><span class="petit">MTN MoMo ou Orange Money. Le total est affiché avant paiement.</span></div></div>
          <div class="ligne">${ico('demitour')}<div><strong>Retours</strong><br><span class="petit">Produit non ouvert, conditions détaillées dans <a href="#/aide">Livraison et retours</a>.</span></div></div>
        </div>
        <div>
          <details class="accordeon" open><summary>Usage</summary><div>${p.usage}</div></details>
          <details class="accordeon"><summary>Ingrédients (liste INCI)</summary><div>${p.inci}</div></details>
          <details class="accordeon"><summary>Quantité et précautions</summary><div>${v.libelle}. ${p.precautions}</div></details>
        </div>
      </div>
    </article>
    ${B.annot('Fiche produit', 'Ordre de lecture fixe : nom → prix final en FCFA → variante → disponibilité → action. Sous 1024 px, prix et « Ajouter au panier » restent visibles dans une barre collante. Le prix suit la variante (zone aria-live). Variante épuisée : barrée, en pointillés et libellée « Épuisé », jamais seulement grisée.')}`);
};

/* ---------- Panier ---------- */
B.panier = () => {
  const lignes = B.lignes();
  const bloque = E.commande && ['pending', 'review'].includes(E.commande.statut);
  if (!lignes.length) return B.page('panier', `<div class="vide"><div class="rond">${ico('panier', 'ico-l')}</div><h1 class="titre-edito t-l">Le panier est vide</h1><p class="texte-sourdine">Retrouvez les soins et parfums dans la boutique.</p><a class="btn" href="#/boutique">Parcourir la boutique</a></div>${E.avis ? `<div class="avis avis--attente" role="alert">${ico('alerte')}<div>${E.avis}</div></div>` : ''}`);
  const ruptures = lignes.filter(l => N.dispo(l.v) === 0);
  const st = B.sousTotal();
  return B.page('panier', `
    <ol class="etapes" style="padding-top:20px" aria-label="Étapes"><li aria-current="step">1. Panier</li><li>2. Livraison et paiement</li><li>3. Suivi</li></ol>
    <div class="colonnes-achat">
      <section aria-labelledby="titre-panier">
        <h1 id="titre-panier" class="titre-edito t-xl">Votre panier</h1>
        ${E.avis ? `<div class="avis avis--attente" role="alert" style="margin-top:12px">${ico('alerte')}<div>${E.avis}</div></div>` : ''}
        ${bloque ? `<div class="avis avis--info" role="status" style="margin-top:12px">${ico('cadenas')}<div><strong>Paiement en cours pour la commande ${E.commande.ref}.</strong><p>Le panier est verrouillé tant que le paiement n’est pas terminé.</p><div class="actions-avis"><a class="btn btn--compact" href="#/suivi/${E.commande.ref}">Suivre le paiement</a></div></div></div>` : ''}
        <ul style="list-style:none;padding:0;margin:8px 0 0">
          ${lignes.map(({ p, v, q }) => `<li class="ligne-panier">
            <a href="#/produit/${p.id}" tabindex="-1" aria-hidden="true">${B.visuel(p)}</a>
            <div>
              <a class="nom" href="#/produit/${p.id}" style="text-decoration:none">${p.nom}</a>
              <p class="petit texte-sourdine">${v.libelle} · ${N.prix(v.montant)} l’unité</p>
              ${N.dispo(v) === 0 ? `<p class="erreur-champ">${ico('refus', 'ico-s')}Plus disponible — retirez l’article pour continuer.</p>` : N.dispo(v) < q ? `<p class="erreur-champ">${ico('alerte', 'ico-s')}Seulement ${N.dispo(v)} disponible(s).</p>` : ''}
              <div class="actions-ligne">
                <div class="qte" role="group" aria-label="Quantité de ${p.nom}">
                  <button data-action="qte" data-sku="${v.sku}" data-delta="-1" ${bloque ? 'disabled' : ''} aria-label="Retirer une unité de ${p.nom}">${ico('moins')}</button>
                  <output aria-live="polite" class="num">${q}</output>
                  <button data-action="qte" data-sku="${v.sku}" data-delta="1" ${bloque || q >= Math.min(10, N.dispo(v)) ? 'disabled' : ''} aria-label="Ajouter une unité de ${p.nom}">${ico('plus')}</button>
                </div>
                <strong class="num">${N.prix(q * v.montant)}</strong>
              </div>
              <button class="btn--lien btn tres-petit" data-action="retirer" data-sku="${v.sku}" ${bloque ? 'disabled' : ''}>Retirer</button>
            </div>
          </li>`).join('')}
        </ul>
      </section>
      <aside class="recap" aria-labelledby="titre-recap">
        <h2 id="titre-recap" class="titre-edito t-m">Récapitulatif</h2>
        <dl>
          <div><dt>Sous-total</dt><dd class="num">${N.prix(st)}</dd></div>
          <div><dt>Livraison</dt><dd>Selon la zone, dès ${N.prix(1500)}</dd></div>
        </dl>
        <div class="barre-achat">
          <div class="resume"><strong class="num">${N.prix(st)}</strong><span>Sous-total, hors livraison</span></div>
          ${bloque ? `<a class="btn" href="#/suivi/${E.commande.ref}">Suivre le paiement</a>` : `<a class="btn" href="#/commande" ${ruptures.length ? 'aria-disabled="true" data-action="bloque"' : ''}>Continuer vers la livraison</a>`}
        </div>
        ${ruptures.length ? `<p class="erreur-champ">${ico('alerte', 'ico-s')}Retirez les articles indisponibles pour continuer.</p>` : ''}
        <p class="tres-petit texte-sourdine">Les frais de livraison dépendent de la zone choisie. Le stock est réservé au moment du paiement.</p>
      </aside>
    </div>`);
};

/* ---------- Livraison et paiement ---------- */
B.commande = () => {
  const lignes = B.lignes();
  if (!lignes.length) { location.hash = '#/panier'; return ''; }
  const f = E.form, er = E.erreurs || {};
  const zone = N.zones.find(z => z.id === f.zone);
  const horsZone = f.quartier === '__autre';
  const st = B.sousTotal();
  const total = st + (zone ? zone.frais : 0);
  const champ = (id, libelle, attrs = '', aide = '', facultatif = false) => `
    <div class="champ">
      <label for="${id}">${libelle}${facultatif ? ' <span class="facultatif">(facultatif)</span>' : ''}</label>
      ${aide ? `<span class="aide" id="${id}-aide">${aide}</span>` : ''}
      <input id="${id}" name="${id}" class="saisie" value="${N.esc(f[id] || '')}" ${attrs} ${er[id] ? `aria-invalid="true" aria-describedby="${id}-err${aide ? ` ${id}-aide` : ''}"` : aide ? `aria-describedby="${id}-aide"` : ''}>
      ${er[id] ? `<p class="erreur-champ" id="${id}-err">${ico('alerte', 'ico-s')}${er[id]}</p>` : ''}
    </div>`;
  const resume = Object.keys(er).length ? `<div class="avis avis--erreur" role="alert" tabindex="-1" id="resume-erreurs">${ico('alerte')}<div><strong>${Object.keys(er).length} information(s) à corriger</strong><ul style="margin:6px 0 0;padding-left:18px">${Object.entries(er).map(([k, m]) => `<li><a href="#${k}" data-focus="${k}">${m}</a></li>`).join('')}</ul></div></div>` : '';
  const avis409 = E.avisPrix ? `<div class="avis avis--attente" role="alert" tabindex="-1" id="avis-prix">${ico('alerte')}<div><strong>Le prix a changé depuis l’ajout au panier.</strong><p>Ambre de Nuit 30 ml : 21 000 → ${N.prix(22000)}. Nouveau total : <strong class="num">${N.prix(total)}</strong>. Aucun paiement n’a été lancé.</p><div class="actions-avis"><button class="btn btn--compact" data-action="confirmer-prix">Confirmer le nouveau total</button><a class="btn btn--compact btn--discret" href="#/panier">Revoir le panier</a></div></div></div>` : '';
  return B.page('panier', `
    <ol class="etapes" style="padding-top:20px" aria-label="Étapes"><li class="fait">${ico('ok', 'ico-s')}1. Panier</li><li aria-current="step">2. Livraison et paiement</li><li>3. Suivi</li></ol>
    <form class="colonnes-achat" data-form="commande" novalidate>
      <div>
        <h1 class="titre-edito t-xl">Livraison et paiement</h1>
        <p class="texte-sourdine petit" style="margin-top:6px">Achat sans compte. Tous les champs sont obligatoires sauf mention contraire.</p>
        <div class="pile" style="margin-top:12px">${resume}${avis409}</div>
        <section class="bloc-etape" aria-labelledby="t-livraison">
          <h2 id="t-livraison" class="titre-edito t-m"><span class="rang" aria-hidden="true">1</span>Livraison</h2>
          <fieldset ${er.zone ? 'aria-describedby="zone-err"' : ''}>
            <legend class="legende">Ville de livraison</legend>
            <div class="options options--cartes">${N.zones.map(z => `<label class="option"><input type="radio" name="zone" value="${z.id}" data-action="zone" ${f.zone === z.id ? 'checked' : ''}><span>${z.libelle}<small>${N.prix(z.frais)} · ${z.delai}</small></span></label>`).join('')}</div>
            ${er.zone ? `<p class="erreur-champ" id="zone-err">${ico('alerte', 'ico-s')}${er.zone}</p>` : ''}
          </fieldset>
          <div class="champ">
            <label for="quartier">Quartier</label>
            <select id="quartier" name="quartier" class="saisie" data-action="quartier" ${zone ? '' : 'disabled'} ${er.quartier ? 'aria-invalid="true" aria-describedby="quartier-err"' : ''}>
              <option value="">${zone ? 'Choisir un quartier desservi' : 'Choisissez d’abord une ville'}</option>
              ${zone ? zone.quartiers.map(q => `<option ${f.quartier === q ? 'selected' : ''}>${q}</option>`).join('') + `<option value="__autre" ${horsZone ? 'selected' : ''}>Mon quartier n’est pas dans la liste</option>` : ''}
            </select>
            ${er.quartier ? `<p class="erreur-champ" id="quartier-err">${ico('alerte', 'ico-s')}${er.quartier}</p>` : ''}
          </div>
          ${horsZone ? `<div class="avis avis--erreur" role="alert">${ico('alerte')}<div><strong>Nous ne livrons pas encore ce quartier.</strong><p>Quartiers desservis à ${zone.libelle} : ${zone.quartiers.join(', ')}. Choisissez un quartier voisin où vous pouvez recevoir le colis, ou contactez-nous. Votre panier est conservé.</p><div class="actions-avis"><a class="btn btn--compact btn--discret" href="#/aide">Contacter le service client</a></div></div></div>` : ''}
          ${champ('repere', 'Repère de livraison', 'autocomplete="off" maxlength="96" placeholder="Ex. près de la pharmacie"', 'Aide le livreur à trouver l’adresse.', true)}
          <div class="grille-champs deux">
            ${champ('nom', 'Nom complet', 'autocomplete="name" maxlength="96"')}
            <div class="champ">
              <label for="tel">Téléphone de livraison</label>
              <span class="aide" id="tel-aide">Numéro camerounais à 9 chiffres, commençant par 6.</span>
              <div class="prefixe"><span aria-hidden="true">+237</span><input id="tel" name="tel" class="saisie" inputmode="tel" autocomplete="tel-national" maxlength="14" value="${N.esc(f.tel || '')}" aria-describedby="tel-aide${er.tel ? ' tel-err' : ''}" ${er.tel ? 'aria-invalid="true"' : ''}></div>
              ${er.tel ? `<p class="erreur-champ" id="tel-err">${ico('alerte', 'ico-s')}${er.tel}</p>` : ''}
            </div>
          </div>
          ${champ('email', 'E-mail pour le reçu', 'type="email" autocomplete="email" maxlength="96" autocapitalize="none" spellcheck="false"', 'Reçu et lien de suivi. Aucune prospection sans votre accord.')}
        </section>
        <section class="bloc-etape" aria-labelledby="t-paiement">
          <h2 id="t-paiement" class="titre-edito t-m"><span class="rang" aria-hidden="true">2</span>Paiement</h2>
          <fieldset>
            <legend class="legende">Opérateur Mobile Money</legend>
            <div class="options options--cartes">${Object.entries(N.operateurs).map(([k, o]) => `<label class="option"><input type="radio" name="operateur" value="${k}" data-action="operateur" ${f.operateur === k ? 'checked' : ''}><span>${o.libelle}<small>${o.aide}</small></span></label>`).join('')}</div>
          </fieldset>
          <p class="mention-securite">${ico('bouclier')}<span>Vous serez redirigé vers la page sécurisée de notre prestataire de paiement pour saisir votre numéro et valider sur votre téléphone. <strong>NÉVARYS ne demande jamais votre code secret.</strong></span></p>
          <label class="case"><input type="checkbox" name="cgv" ${f.cgv ? 'checked' : ''} data-action="cgv" ${er.cgv ? 'aria-invalid="true" aria-describedby="cgv-err"' : ''} id="cgv"><span>J’accepte les <a href="#/aide">conditions de vente</a> et la <a href="#/aide">politique de retours</a>.</span></label>
          ${er.cgv ? `<p class="erreur-champ" id="cgv-err">${ico('alerte', 'ico-s')}${er.cgv}</p>` : ''}
        </section>
      </div>
      <aside class="recap" aria-labelledby="t-recap">
        <h2 id="t-recap" class="titre-edito t-m">Votre commande</h2>
        <ul style="list-style:none;padding:0;margin:0;display:grid;gap:8px" class="petit">${lignes.map(({ p, v, q }) => `<li class="ligne-entre"><span>${q} × ${p.nom} <span class="texte-sourdine">${v.libelle}</span></span><span class="num">${N.prix(q * v.montant)}</span></li>`).join('')}</ul>
        <dl>
          <div><dt>Sous-total</dt><dd class="num">${N.prix(st)}</dd></div>
          <div><dt>Livraison${zone ? ` · ${zone.libelle}` : ''}</dt><dd class="num">${zone ? N.prix(zone.frais) : 'Choisissez une ville'}</dd></div>
          <div class="total"><dt>Total à payer</dt><dd class="num" aria-live="polite">${N.prix(total)}</dd></div>
        </dl>
        <div class="barre-achat">
          <div class="resume"><strong class="num">${N.prix(total)}</strong><span>${zone ? 'Livraison incluse' : 'Hors livraison'}</span></div>
          <button class="btn" type="submit" ${horsZone || E.reseau === 'horsligne' ? 'disabled' : ''} ${E.envoi ? 'aria-busy="true" disabled' : ''}>${E.envoi ? '<span class="spinner"></span>Préparation du paiement…' : 'Payer par Mobile Money'}</button>
        </div>
        ${horsZone ? `<p class="erreur-champ">${ico('alerte', 'ico-s')}Choisissez un quartier desservi pour payer.</p>` : ''}
        ${E.reseau === 'horsligne' ? `<p class="erreur-champ">${ico('horsligne', 'ico-s')}Connexion requise pour lancer le paiement.</p>` : ''}
        <p class="tres-petit texte-sourdine">Le stock est réservé pendant 15 minutes à partir du lancement du paiement.</p>
      </aside>
    </form>
    ${B.annot('Livraison et paiement', 'Une seule page, comme l’écran « Livraison et paiement » de l’app. Ville = zone livrable (frais + délai). Quartier = liste validée + « pas dans la liste » → état hors zone, paiement désactivé. Erreurs : résumé focalisé en tête + message sous chaque champ. Le serveur recalcule prix et stock : 409 → avis « prix changé » sans paiement lancé.')}`);
};

/* ---------- Page prestataire simulée ---------- */
B.prestataire = () => {
  const c = E.commande;
  if (!c) { location.hash = '#/'; return ''; }
  return `<main id="contenu" class="prestataire" tabindex="-1">
    <div class="boite">
      <p class="avertissement-simu">Page prestataire simulée — aucun débit</p>
      <h1 style="font-size:20px;margin:0">Paiement ${N.operateurs[c.operateur].libelle}</h1>
      <p style="margin:0">Marchand : NÉVARYS BEAUTY<br>Référence : <strong>${c.ref}</strong><br>Montant : <strong>${N.prix(c.total).replace('FCFA', 'XAF')}</strong></p>
      <p style="margin:0;font-size:14px;color:#4A5160">Dans l’implémentation, cette page appartient au prestataire retenu (Notch Pay à tester en premier). Le client y saisit son numéro et valide sur son téléphone.</p>
      <button class="principal" data-action="presta" data-res="succes">Autoriser le paiement (simulation)</button>
      <button data-action="presta" data-res="refus">Refuser (simulation)</button>
      <button data-action="presta" data-res="ferme">Fermer la page sans répondre</button>
    </div>
  </main>`;
};

/* ---------- Retour du prestataire : vérification, jamais confirmation ---------- */
B.retour = () => {
  const c = E.commande;
  if (!c) { location.hash = '#/suivi'; return ''; }
  return B.page('suivi', `
    <div class="vide" style="padding-top:56px" role="status" aria-live="polite">
      <span class="spinner" style="width:40px;height:40px;color:var(--pourpre)"></span>
      <h1 class="titre-edito t-l">Vérification du paiement…</h1>
      <p>Nous interrogeons ${N.operateurs[c.operateur].libelle} pour la commande <strong>${c.ref}</strong>. Gardez cette page ouverte.</p>
    </div>
    ${B.annot('Retour navigateur', 'Le retour depuis le prestataire déclenche une vérification serveur (GET /checkouts/{id}). Il ne vaut jamais confirmation : seul le statut vérifié côté serveur fait passer la commande en « Paiement confirmé ».')}`, { sansPied: true });
};

/* ---------- Suivi invité ---------- */
B.retrouver = () => B.page('suivi', `
  <div class="colonnes-achat">
    <section class="pile" aria-labelledby="t-retrouver">
      <h1 id="t-retrouver" class="titre-edito t-xl">Suivi de commande</h1>
      ${E.commande ? `<div class="avis avis--info">${ico('suivi')}<div><strong>Dernière commande sur cet appareil : ${E.commande.ref}</strong><p>${N.libellesPaiement[E.commande.statut]}</p><div class="actions-avis"><a class="btn btn--compact" href="#/suivi/${E.commande.ref}">Ouvrir le suivi</a></div></div></div>` : `<div class="vide" style="padding:8px 0"><div class="rond">${ico('suivi', 'ico-l')}</div><p class="texte-sourdine">Aucune commande enregistrée sur cet appareil. Votre dernière commande apparaîtra ici.</p></div>`}
      <form class="carte pile" data-form="retrouver">
        <h2 class="titre-edito t-m">Retrouver une commande</h2>
        <p class="petit texte-sourdine">Utilisez le lien privé reçu par e-mail, ou saisissez la référence et le téléphone de livraison.</p>
        <div class="champ"><label for="ref">Référence de commande</label><input id="ref" class="saisie" placeholder="NV-00000" autocapitalize="characters" value="${E.commande ? E.commande.ref : ''}"></div>
        <div class="champ"><label for="tel2">Téléphone de livraison</label><div class="prefixe"><span aria-hidden="true">+237</span><input id="tel2" class="saisie" inputmode="tel" autocomplete="tel-national"></div></div>
        <button class="btn" type="submit">Afficher la commande</button>
      </form>
      ${B.annot('Retrouver', 'Accès invité limité : référence + téléphone, avec limitation des tentatives côté serveur. Le lien privé (jeton) donne accès à cette seule commande, comme le jeton du client mobile.')}
    </section>
  </div>`);

B.suivi = ref => {
  const c = E.commande;
  if (!c || c.ref !== ref) return B.retrouver();
  const op = N.operateurs[c.operateur].libelle;
  const horsLigne = E.reseau === 'horsligne';
  const verif = `<p class="tres-petit texte-sourdine" role="status">Dernière vérification : ${N.heure(new Date().toISOString())} (heure de Douala)</p>`;
  const actu = `<button class="btn btn--discret" data-action="actualiser" ${horsLigne ? 'disabled' : ''}>${ico('actualiser')}Actualiser le statut</button>`;
  const etats = {
    pending: { ton: 'attente', icone: 'horloge', titre: N.libellesPaiement.pending,
      texte: `Validez la demande de paiement de <strong class="num">${N.prix(c.total)}</strong> sur votre téléphone ${op}. Vos articles sont réservés jusqu’à <strong>${c.expire}</strong>.`,
      actions: `<button class="btn" data-action="rouvrir" ${horsLigne ? 'disabled' : ''}>${ico('telephone')}Ouvrir le paiement Mobile Money</button>${actu}` },
    paid: { ton: 'ok', icone: 'ok', titre: N.libellesPaiement.paid,
      texte: `Merci. Le paiement de <strong class="num">${N.prix(c.total)}</strong> a été vérifié auprès de ${op}. Un reçu a été envoyé à ${N.esc(c.email)}.`,
      actions: `<a class="btn btn--discret" href="#/boutique">Continuer mes achats</a>` },
    failed: { ton: 'erreur', icone: 'refus', titre: N.libellesPaiement.failed,
      texte: `${op} n’a pas validé le paiement. Vos articles ne sont plus réservés et votre panier a été conservé.`,
      actions: `<button class="btn" data-action="reessayer">Revenir au panier</button><button class="btn btn--discret" data-action="reessayer-autre">Payer avec ${c.operateur === 'mtn' ? 'Orange Money' : 'MTN MoMo'}</button>` },
    expired: { ton: 'erreur', icone: 'horloge', titre: N.libellesPaiement.expired,
      texte: `Le délai de validation est dépassé. Aucun paiement n’a été confirmé et la réservation a été libérée. Votre panier a été conservé.`,
      actions: `<button class="btn" data-action="reessayer">Revenir au panier</button>` },
    review: { ton: 'verif', icone: 'alerte', titre: N.libellesPaiement.review,
      texte: `Nous avons reçu une information de paiement que notre équipe doit rapprocher avant de préparer la commande. <strong>Ne refaites pas de paiement.</strong> Nous vous contactons sous 24 h ouvrées au numéro de livraison.`,
      actions: `<a class="btn btn--discret" href="#/aide">Contacter le service client</a>${actu}` },
  };
  const s = etats[c.statut];
  const etapes = [
    ['Commande créée', N.heure(c.creee), 'fait'],
    [c.statut === 'paid' ? 'Paiement confirmé' : s.titre, c.statut === 'paid' ? N.heure(c.creee) : '', c.statut === 'paid' ? 'fait' : c.statut === 'review' ? 'bloque' : c.statut === 'pending' ? 'encours' : 'echec'],
    ['En préparation', '', c.statut === 'paid' ? (c.livraison === 'preparing' ? 'encours' : c.livraison ? 'fait' : 'encours') : ''],
    ['Expédiée', c.livraison === 'shipped' || c.livraison === 'delivered' ? 'Coursier partenaire · CP-55812' : '', c.livraison === 'shipped' ? 'encours' : c.livraison === 'delivered' ? 'fait' : ''],
    ['Livrée', '', c.livraison === 'delivered' ? 'fait' : ''],
  ];
  return B.page('suivi', `
    <ol class="etapes" style="padding-top:20px" aria-label="Étapes"><li class="fait">${ico('ok', 'ico-s')}1. Panier</li><li class="fait">${ico('ok', 'ico-s')}2. Livraison et paiement</li><li aria-current="step">3. Suivi</li></ol>
    <div class="colonnes-achat">
      <section class="pile" aria-labelledby="t-suivi">
        <div><p class="surtitre">Commande ${c.ref}</p><h1 id="t-suivi" class="titre-edito t-xl">Suivi de commande</h1></div>
        ${horsLigne ? `<div class="avis avis--attente" role="status">${ico('horsligne')}<div><strong>Statut impossible à vérifier hors connexion.</strong><p>Votre commande ${c.ref} est enregistrée. Nous vérifierons le paiement dès le retour du réseau ; vous pouvez fermer la page et revenir avec le lien privé.</p></div></div>` : ''}
        <div class="carte-statut" role="status" aria-live="polite">
          <div class="entete-statut"><div class="rond rond--${s.ton}">${ico(s.icone, 'ico-l')}</div><div class="pile-s"><h2 class="titre-edito t-m">${s.titre}</h2>${c.statut === 'paid' && c.livraison ? `<span class="statut statut--ok">${ico('camion', 'ico-s')}${N.libellesLivraison[c.livraison]}</span>` : ''}<p>${s.texte}</p></div></div>
          <div class="ligne envelopper">${s.actions}</div>
          ${['pending', 'review'].includes(c.statut) ? verif : ''}
        </div>
        <div class="lien-prive">${ico('lien')}<span>Lien privé de suivi :</span><code>beauty.example.com/suivi/${c.ref}?t=•••</code><button class="btn btn--compact btn--discret" data-action="copier">${ico('copier')}Copier le lien</button></div>
        <p class="tres-petit texte-sourdine">Ce lien donne accès à cette seule commande. Il est aussi envoyé par e-mail. Vous pouvez fermer cette page pendant la validation sur votre téléphone et revenir plus tard.</p>
        <section class="carte" aria-labelledby="t-etapes"><h2 id="t-etapes" class="titre-edito t-m" style="margin-bottom:14px">Étapes</h2>
          <ol class="chrono">${etapes.map(([t, d, k]) => `<li class="${k}"><span class="point">${k === 'fait' ? ico('ok', 'ico-s') : k === 'encours' ? ico('horloge', 'ico-s') : k === 'bloque' ? ico('alerte', 'ico-s') : k === 'echec' ? ico('refus', 'ico-s') : ''}</span><div><strong>${t}</strong>${d ? `<small>${d}</small>` : ''}<span class="sr-only">${k === 'fait' ? ' — terminé' : k === 'encours' ? ' — en cours' : k === 'bloque' ? ' — en vérification' : k === 'echec' ? ' — non abouti' : ' — à venir'}</span></div></li>`).join('')}</ol>
        </section>
      </section>
      <aside class="recap" aria-labelledby="t-recap-suivi">
        <h2 id="t-recap-suivi" class="titre-edito t-m">Récapitulatif</h2>
        <ul style="list-style:none;padding:0;margin:0;display:grid;gap:8px" class="petit">${c.lignes.map(([sku, q, m]) => { const { p, v } = N.varianteSku(sku); return `<li class="ligne-entre"><span>${q} × ${p.nom} <span class="texte-sourdine">${v.libelle}</span></span><span class="num">${N.prix(q * m)}</span></li>`; }).join('')}</ul>
        <dl>
          <div><dt>Livraison · ${N.zones.find(z => z.id === c.zone).libelle}</dt><dd class="num">${N.prix(c.frais)}</dd></div>
          <div class="total"><dt>Total</dt><dd class="num">${N.prix(c.total)}</dd></div>
        </dl>
        <p class="petit"><strong>Livraison :</strong> ${N.esc(c.quartier)}${c.repere ? `, ${N.esc(c.repere)}` : ''}<br><strong>Paiement :</strong> ${op}</p>
        <a class="btn--lien" href="#/aide">Besoin d’aide ? Service client</a>
      </aside>
    </div>
    ${B.annot('Suivi invité', 'Statuts identiques à l’app mobile (pending, paid, failed, expired, review). En attente : vérification automatique toutes les 10 s pendant 2 min puis bouton manuel. « review » = incohérence à rapprocher : aucune relance de paiement proposée.')}`);
};

/* ---------- Aide ---------- */
B.aide = () => B.page('', `
  <div class="pile" style="padding-top:24px;max-width:720px">
    <h1 class="titre-edito t-xl">Aide, livraison et retours</h1>
    <div class="avis avis--info">${ico('info')}<div><strong>Textes à valider localement</strong><p>CGV, politique de retours et de rétractation, confidentialité : contenus provisoires en attente de validation juridique.</p></div></div>
    <details class="accordeon" open><summary>Zones et frais de livraison</summary><div>${N.zones.map(z => `<p><strong>${z.libelle}</strong> — ${N.prix(z.frais)}, ${z.delai} : ${z.quartiers.join(', ')}.</p>`).join('')}</div></details>
    <details class="accordeon"><summary>Retours</summary><div>Demande via le service client avec la référence de commande. L’article revient en stock après inspection.</div></details>
    <details class="accordeon"><summary>Contacter le service client</summary><div>Téléphone et WhatsApp : +237 6•• •• •• •• (à définir). Accusé de réception systématique avec la référence.</div></details>
  </div>`);

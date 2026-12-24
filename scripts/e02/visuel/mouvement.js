// E02-F — recette navigateur du mouvement. Usage : node scripts/e02/visuel/mouvement.js [sortie.json]
// Niveaux, mouvement réduit, fenêtres réversibles, navigation non retardée, attente sans faux succès, onglet masqué, toucher.
const fs = require('fs');
const { chromium } = require('playwright');
const { BEAUTY, WORKSHOP, etat } = require('./session.js');

const R = {}; const note = (cle, ok, detail) => { R[cle] = { ok: Boolean(ok), detail }; };
const niveau = (p) => p.evaluate(() => document.body.dataset.nvMouvement);
const temoin = (v) => ({ name: 'nv_mouvement', value: v, url: BEAUTY });
// Durée la plus longue réellement calculée sur la page, tous éléments et pseudo-éléments confondus (ms).
const dureeMax = (p) => p.evaluate(() => {
  const ms = (v) => Math.max(...v.split(',').map((x) => parseFloat(x) * (x.includes('ms') ? 1 : 1000)));
  let m = 0;
  for (const e of document.querySelectorAll('*')) for (const q of [null, '::before', '::after', '::backdrop']) {
    const s = getComputedStyle(e, q); m = Math.max(m, ms(s.transitionDuration), s.animationName === 'none' ? 0 : ms(s.animationDuration));
  }
  return m;
});

(async () => {
  const nav = await chromium.launch();
  const page = async (options = {}, profil) => {
    const c = await nav.newContext({ viewport: { width: 1224, height: 900 }, storageState: await etat(nav, profil), ...options });
    const p = await c.newPage(); p.setDefaultTimeout(15000); return p;
  };
  const taches = {
    async niveaux() {
      const l = {}; const p = await page();
      await p.goto(`${BEAUTY}/`); l.beauty_auto = await niveau(p);
      await p.goto(`${BEAUTY}/panier/`); l.panier_auto = await niveau(p);
      await p.context().addCookies([temoin('immersif')]); await p.goto(`${BEAUTY}/affilies/connexion/`); l.affilier_immersif = await niveau(p);
      await p.context().addCookies([temoin('essentiel')]); await p.goto(`${BEAUTY}/`); l.beauty_essentiel = await niveau(p); l.essentiel_ms = await dureeMax(p);
      const w = await page({}, 'ws'); await w.goto(`${WORKSHOP}/`); l.workshop_auto = await niveau(w);
      const e = await page(); await e.addInitScript(() => Object.defineProperty(navigator, 'connection', { value: { saveData: true } })); await e.goto(`${BEAUTY}/`); l.economie = await niveau(e);
      const t = await page({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 } }); await t.goto(`${BEAUTY}/`); l.tactile = await niveau(t);
      note('niveaux', JSON.stringify(l) === JSON.stringify({ beauty_auto: 'immersif', panier_auto: 'standard', affilier_immersif: 'standard', beauty_essentiel: 'essentiel', essentiel_ms: 0, workshop_auto: 'standard', economie: 'essentiel', tactile: 'standard' }), l);
    },
    async reduit() {
      const l = {}; const o = { reducedMotion: 'reduce' };
      const p = await page(o); await p.context().addCookies([temoin('immersif')]);
      for (const u of ['/', '/boutique/', '/produit/kaly/', '/affilies/', '/composants/']) { await p.goto(BEAUTY + u); l[u] = [await niveau(p), await dureeMax(p), await p.evaluate(() => document.getAnimations().length)]; }
      const w = await page(o, 'ws'); await w.goto(`${WORKSHOP}/`); l.workshop = [await niveau(w), await dureeMax(w), await w.evaluate(() => document.getAnimations().length)];
      delete l['/composants/'][0];
      note('mouvement_reduit', Object.values(l).every(([n, d, a]) => (n || 'essentiel') === 'essentiel' && d <= 1 && a === 0), l);
    },
    async fenetres() {
      const l = {};
      const cas = { recherche: ['/', '[data-nb=recherche]'], filtres: ['/boutique/', '.nb-filtres-ouvre'], apercu: ['/boutique/', '[data-nb=apercu]'], sac: ['/boutique/', 'a[data-nb=sac]'] };
      for (const [nom, [u, sel]] of Object.entries(cas)) {
        const p = await page(); await p.goto(BEAUTY + u); const d = p.locator(sel).first(); await d.focus();
        const r = await p.evaluate(async (s) => {
          const b = document.querySelector(s); const attendre = (ms) => new Promise((f) => setTimeout(f, ms)); const op = (x) => Number(getComputedStyle(x).opacity);
          b.click(); let f; for (let i = 0; i < 120 && !(f = document.querySelector('dialog[open]')); i += 1) await new Promise(requestAnimationFrame); const dedans = f.contains(document.activeElement); // l'aperçu se charge avant de s'ouvrir
          // Horloge des animations fixée à la main : la mesure ne dépend pas de la charge de la machine.
          const image = () => new Promise(requestAnimationFrame); const fin = async () => { f.getAnimations().forEach((x) => x.play()); await Promise.all(f.getAnimations().map((x) => x.finished.catch(() => {}))); await attendre(60); };
          const figer = async (ms) => { for (let i = 0; i < 60; i += 1) { await image(); if (f.getAnimations().length && f.getAnimations().every((x) => x.currentTime > 0)) break; } f.getAnimations().forEach((x) => { x.pause(); x.currentTime = ms; }); return op(f); };
          // La fermeture passe par le bouton et par l'historique, comme pour une personne ; la mesure suit dans la même tâche.
          const clore = () => new Promise((fin_) => { addEventListener('popstate', fin_, { once: true }); f.querySelector('[data-nb-ferme]').click(); });
          const milieu = await figer(40); await clore(); const rendu = document.activeElement === b; const apres = op(f); await fin();
          const ferme = getComputedStyle(f).display === 'none';
          // L'aperçu ne s'ouvre qu'après avoir reçu sa fiche : on lit l'opacité à l'instant où l'attribut « open » revient.
          const rouvrir = () => new Promise((dit) => { new MutationObserver((_, o) => { if (f.open) { o.disconnect(); dit(op(f)); } }).observe(f, { attributes: true, attributeFilter: ['open'] }); b.click(); });
          await rouvrir(); await figer(120); await clore(); const v = await figer(90); const reprise = await rouvrir(); await fin();
          return { focus_dedans_immediat: dedans, milieu, apres, sans_saut: Math.abs(apres - milieu) < 0.02 && Math.abs(reprise - v) < 0.02, focus_rendu: rendu, ferme, reouverture_en_cours: [v, reprise, op(f)], ouvert: f.open };
        }, sel);
        await p.keyboard.press('Escape'); await p.waitForTimeout(250);
        r.echap = await p.evaluate((s) => !document.querySelector('dialog[open]') && document.activeElement === document.querySelector(s), sel);
        r.ok = r.focus_dedans_immediat && r.milieu > 0 && r.milieu < 1 && r.sans_saut && r.focus_rendu && r.ferme && r.ouvert && r.reouverture_en_cours[2] === 1 && r.echap; l[nom] = r;
        await p.context().close();
      }
      note('fenetres', Object.values(l).every((r) => r.ok), l);
    },
    async attente() {
      const l = {};
      for (const [nom, u, sel, chemin] of [['panier', '/produit/kaly/', 'form.nb-achat', '**/panier/ajouter/'], ['favori', '/boutique/', 'form.nb-coeur', '**/favoris/basculer/']]) {
        const p = await page({}, nom === 'favori' ? 'client' : undefined); await p.goto(BEAUTY + u);
        const action = await p.locator(sel).first().getAttribute('action'); let envois = 0; let mode = 'lent';
        await p.route(BEAUTY + action, async (r) => { envois += 1; await new Promise((f) => setTimeout(f, 900)); return mode === 'erreur' ? r.fulfill({ status: 503, contentType: 'text/html', body: '<!doctype html><title>Indisponible</title><p>Service indisponible.' }) : mode === 'coupure' ? r.abort('connectionreset') : r.continue(); });
        const succes = () => p.evaluate(() => /ajouté|enregistré/i.test([...document.querySelectorAll('.messages li')].map((x) => x.textContent).join(' ')));
        const b = p.locator(`${sel} button[type=submit]`).first();
        const reponse = p.waitForNavigation();
        const pendant = await b.evaluate(async (x) => { const avant = x.getAttribute('aria-pressed'); x.click(); x.click(); x.click(); await new Promise((f) => setTimeout(f, 350)); return { occupe: x.form.getAttribute('aria-busy'), succes: /ajouté|enregistré/i.test([...document.querySelectorAll('.messages li')].map((m) => m.textContent).join(' ')), etat: x.getAttribute('aria-pressed') === avant }; });
        pendant.envois = envois;
        await reponse; const apres = { envois, succes: await succes() };
        await p.goto(BEAUTY + u); mode = 'erreur'; const r2 = p.waitForNavigation(); await p.locator(`${sel} button[type=submit]`).first().evaluate((x) => x.click()); await r2; const erreur = { succes: await succes(), titre: await p.title() };
        await p.goto(BEAUTY + u); mode = 'coupure'; await p.locator(`${sel} button[type=submit]`).first().evaluate((x) => x.click()); await p.waitForTimeout(1300); const coupure = { succes: await succes().catch(() => false) };
        l[nom] = { pendant, apres, erreur, coupure, ok: pendant.envois === 1 && pendant.occupe === 'true' && !pendant.succes && pendant.etat && apres.envois === 1 && !erreur.succes && !coupure.succes };
        await p.context().close();
      }
      note('aucun_faux_succes', l.panier.ok && l.favori.ok && l.panier.apres.succes, l);
    },
    async onglet() {
      const p = await page(); await p.clock.install(); await p.addInitScript(() => { window.cache_ = false; Object.defineProperty(document, 'hidden', { get: () => window.cache_ }); });
      await p.goto(`${BEAUTY}/produit/kaly/`); await Promise.all([p.waitForNavigation(), p.evaluate(() => document.querySelector('form.nb-achat').submit())]);
      await p.mouse.move(2, 2); const n = () => p.locator('ul.messages li').count(); const l = { depart: await n() };
      await p.evaluate(() => { window.cache_ = true; }); await p.clock.runFor(20000); l.masque_20s = await n();
      await p.evaluate(() => { window.cache_ = false; }); await p.clock.runFor(3000); l.visible_3s = await n(); await p.clock.runFor(4000); await p.waitForTimeout(400); l.visible_7s = await n();
      note('onglet_masque', l.depart === 1 && l.masque_20s === 1 && l.visible_3s === 1 && l.visible_7s === 0, l);
    },
    async toucher() {
      const p = await page({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 } }); await p.goto(`${BEAUTY}/boutique/`); const l = {};
      await p.locator('[data-nb=apercu]').first().tap(); await p.locator('dialog[open]').waitFor({ timeout: 3000 }).catch(() => {}); l.ouvre = await p.locator('dialog[open]').count(); await p.locator('dialog[open] [data-nb-ferme]').first().tap(); await p.waitForTimeout(250); l.ferme = await p.locator('dialog[open]').count();
      note('toucher', l.ouvre === 1 && l.ferme === 0, l);
    },
    // Gestes rapides : la réponse d'une demande dépassée arrive après celle de la dernière et ne doit rien remplacer.
    async demandes_inversees() {
      const l = {}; const attendre = (ms) => new Promise((f) => setTimeout(f, ms));
      const fiche = (p) => p.locator('dialog#nb-apercu[open] .nb-apercu__contenu').getAttribute('data-adresse');
      { const p = await page(); await p.goto(`${BEAUTY}/boutique/`); const liens = p.locator('[data-nb=apercu]');
        const [a, b] = [await liens.nth(0).getAttribute('data-adresse'), await liens.nth(1).getAttribute('data-adresse')];
        await p.route((u) => u.pathname === a, async (r) => { await attendre(1200); await r.continue(); });
        await liens.nth(0).evaluate((x) => x.click()); await attendre(150); await liens.nth(1).evaluate((x) => x.click()); await attendre(2200);
        l.apercu = { demandee_en_dernier: b, affichee: await fiche(p) }; l.apercu.ok = l.apercu.affichee === b; await p.context().close(); }
      { const p = await page(); await p.goto(`${BEAUTY}/boutique/`); const liens = p.locator('[data-nb=apercu]'); let skus = [];
        for (let i = 0; i < await liens.count() && skus.length < 2; i += 1) {
          await liens.nth(i).evaluate((x) => x.click()); await p.locator('dialog#nb-apercu[open]').waitFor();
          skus = await p.locator('#nb-apercu input[name=variante]:not([disabled])').evaluateAll((x) => x.map((e) => [e.value, e.checked]));
          if (skus.length < 2) { await p.keyboard.press('Escape'); await p.locator('dialog#nb-apercu[open]').waitFor({ state: 'detached' }).catch(() => {}); await attendre(300); }
        }
        const depart = (skus.find((x) => x[1]) || [])[0]; const autre = (skus.find((x) => !x[1]) || [])[0];
        await p.route((u) => u.searchParams.get('variante') === autre, async (r) => { await attendre(1200); await r.continue(); });
        const choisir = (v) => p.locator(`#nb-apercu input[name=variante][value="${v}"]`).evaluate((x) => x.click());
        await choisir(autre); await attendre(150); await choisir(depart); await attendre(2200);
        l.variante = { demandee_en_dernier: depart, affichee: await p.locator('#nb-apercu input[name=variante]:checked').getAttribute('value') };
        l.variante.ok = Boolean(depart && autre) && l.variante.affichee === depart; await p.context().close(); }
      { const p = await page(); await p.goto(`${BEAUTY}/boutique/`); await p.locator('.nb-filtres-ouvre').click(); await p.locator('dialog[open] [data-nb-filtres]').waitFor(); let n = 0;
        await p.route((u) => u.searchParams.get('compte') === '1', async (r) => { n += 1; if (n === 1) { await attendre(900); await r.abort(); } else await r.continue(); });
        const saisir = () => p.locator('dialog[open] [data-nb-filtres]').evaluate((f) => f.dispatchEvent(new Event('input')));
        await saisir(); await attendre(450); await saisir(); await attendre(1500);
        l.compteur = { demandes: n, affiche: (await p.locator('dialog[open] [data-nb-nombre]').textContent()).trim() };
        l.compteur.ok = n === 2 && /^\(\d+\)$/.test(l.compteur.affiche); await p.context().close(); }
      note('demandes_inversees', l.apercu.ok && l.variante.ok && l.compteur.ok, l);
    },
    async profondeur() {
      const p = await page(); await p.goto(`${BEAUTY}/produit/kaly/`); const v = p.locator('.nv-incline').first(); const t = () => v.evaluate((x) => getComputedStyle(x).transform); const l = { repos: await t() };
      await v.scrollIntoViewIfNeeded(); const b = await v.boundingBox(); await p.mouse.move(b.x + b.width - 6, b.y + 20); await p.mouse.move(b.x + b.width - 4, b.y + 12); await p.waitForTimeout(300); l.survol = await v.evaluate((x) => [x.style.getPropertyValue('--nv-rx'), x.style.getPropertyValue('--nv-ry')].map(parseFloat)); l.niveau = await niveau(p);
      await p.mouse.move(2, 2); await p.waitForFunction(() => !document.querySelector('.nv-incline').getAnimations().length && !document.querySelector('.nv-incline--actif')); l.retour = (await t()) === l.repos;
      note('profondeur', l.survol.every((d) => Math.abs(d) > 0 && Math.abs(d) <= 8) && l.retour, l);
    },
    async sans_animation() {
      const l = {};
      for (const js of [true, false]) {
        const p = await page({ javaScriptEnabled: js });
        for (const u of ['/', '/boutique/', '/produit/kaly/']) {
          await p.goto(BEAUTY + u); await p.addStyleTag({ content: '' }).catch(() => {});
          const c = await p.context().newCDPSession(p); await c.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
          l[`${js ? 'avec' : 'sans'} JS ${u}`] = await p.evaluate(() => [...document.querySelectorAll('main *')].filter((e) => e.checkVisibility() && Number(getComputedStyle(e).opacity) < 0.05 && e.textContent.trim() && !e.closest('dialog,[role=tooltip],[data-nb=apercu]')).map((e) => e.className || e.tagName));
        }
        await p.context().close();
      }
      note('contenu_toujours_visible', Object.values(l).every((x) => x.length === 0), l);
    },
  };
  const choisies = process.env.ONLY ? process.env.ONLY.split(',') : Object.keys(taches);
  await Promise.all(choisies.filter((k) => taches[k]).map((k) => taches[k]().catch((e) => note(k, false, String(e).slice(0, 300)))));
  // Navigation : mesurée seule, après les autres, 40 paires alternées dans deux pages ouvertes. Le temps de réponse du serveur est retiré :
  // il ne dépend pas du mouvement et sa variation (dizaines de ms) masquait la mesure. Critère : borne haute de l'IC95 de l'écart ≤ 20 ms.
  if (!process.env.ONLY || choisies.includes('navigation')) {
    const N = 40; const t = { immersif: [], essentiel: [] }; const pages = {};
    const med = (l) => { const s = [...l].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
    for (const n of Object.keys(t)) { pages[n] = await page(); await pages[n].context().addCookies([temoin(n)]); }
    for (let i = 0; i < N + 2; i += 1) for (const n of i % 2 ? ['immersif', 'essentiel'] : ['essentiel', 'immersif']) {
      const p = pages[n]; await p.bringToFront(); await p.goto(`${BEAUTY}/`); await p.waitForTimeout(150);
      await p.evaluate(() => { sessionStorage.setItem('t0', String(performance.timeOrigin + performance.now())); document.querySelector('a[href$="/boutique/"]').click(); });
      await p.waitForURL('**/boutique/'); await p.waitForLoadState('domcontentloaded');
      const d = await p.evaluate(() => { const e = performance.getEntriesByType('navigation')[0], o = performance.timeOrigin - Number(sessionStorage.getItem('t0')); return { depart: o + e.requestStart, hors_serveur: o + e.domInteractive - (e.responseEnd - e.requestStart), total: o + e.domInteractive }; });
      if (i > 1) t[n].push(d); // deux premiers tours : mise en cache
    }
    const l = { n: N };
    for (const k of ['depart', 'hors_serveur', 'total']) {
      const d = t.immersif.map((x, i) => x[k] - t.essentiel[i][k]); const b = []; let g = 12345;
      const tirer = () => { g = (g * 1103515245 + 12345) % 2147483648; return Math.floor((g / 2147483648) * N); };
      for (let i = 0; i < 4000; i += 1) b.push(med(d.map(() => d[tirer()])));
      b.sort((x, y) => x - y); l[k] = { immersif: med(t.immersif.map((x) => x[k])), essentiel: med(t.essentiel.map((x) => x[k])), ecart_ms: med(d), ic95: [b[100], b[3899]] };
    }
    note('navigation', l.depart.ic95[1] <= 20 && l.hors_serveur.ic95[1] <= 20, l);
  }
  await nav.close();
  if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(R, null, 1));
  for (const [k, v] of Object.entries(R)) console.log(v.ok ? 'ok ' : 'NON', k, v.ok && !process.env.DETAIL ? '' : JSON.stringify(v.detail));
  process.exit(Object.values(R).every((v) => v.ok) ? 0 : 1);
})();

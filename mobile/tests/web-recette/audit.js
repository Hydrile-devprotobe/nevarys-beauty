// Contrôle d'un écran de l'application (export web) : axe, nom et rôle de chaque élément actif, cibles de 44 px, débordement,
// puis texte agrandi à 130 % (rien de coupé, rien qui déborde). Les appareils et lecteurs d'écran réels restent à tester (E03-D).
const fs = require('fs');
const AXE = process.env.AXE && fs.readFileSync(process.env.AXE, 'utf8');

module.exports = async function auditer(p, ecran, constats) {
  if (AXE && !(await p.evaluate(() => !!window.axe))) await p.evaluate(AXE);
  await p.evaluate(() => Promise.all(document.getAnimations().map(a => a.finished.catch(() => 0))));
  const r = await p.evaluate(async () => {
    const vu = e => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0 && e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && !e.closest('[aria-hidden=true]'); };
    const nom = e => (e.getAttribute('aria-label') || e.innerText || e.getAttribute('placeholder') || '').trim();
    const actifs = [...document.querySelectorAll('button,a[href],input,textarea,[role=button],[role=tab],[role=radio],[role=checkbox],[role=switch],[role=link],[role=search],[tabindex="0"]')].filter(vu);
    const defilants = e => { const s = getComputedStyle(e); return /auto|scroll/.test(s.overflowY + s.overflowX) || !!e.querySelector(':scope > * > *') && e.scrollHeight > e.clientHeight; };
    const d = { actifs: actifs.length, sansNom: [], sansRole: [], petites: [], deborde: 0, coupes: [], axe: [] };
    for (const e of actifs) {
      const role = e.getAttribute('role') || { BUTTON: 'button', A: 'link', INPUT: 'textbox', TEXTAREA: 'textbox' }[e.tagName];
      if (!role && defilants(e)) { d.actifs--; continue; } // zone de défilement focalisable, sans action
      const b = e.getBoundingClientRect();
      if (!nom(e)) d.sansNom.push(e.outerHTML.slice(0, 120));
      if (!role) d.sansRole.push(e.outerHTML.slice(0, 120));
      if (!/header-back/.test(e.dataset.testid || '') && !(e.tagName === 'A' && /back$/.test(e.getAttribute('aria-label') || '')) && (b.width < 43.5 || b.height < 43.5)) d.petites.push(`${nom(e).slice(0, 40)} ${Math.round(b.width)}×${Math.round(b.height)}`);
    }
    const debord = () => Math.max(0, document.documentElement.scrollWidth - innerWidth, ...[...document.querySelectorAll('body *')].filter(e => vu(e) && getComputedStyle(e).overflowX !== 'visible' && !/auto|scroll/.test(getComputedStyle(e).overflowX)).map(e => e.innerText ? e.scrollWidth - e.clientWidth : 0));
    d.deborde = Math.round(debord());
    if (window.axe) d.axe = (await axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] })).violations.map(v => `${v.id} ×${v.nodes.length} ${v.nodes[0].html.slice(0, 140)} ${(v.nodes[0].any[0] || {}).message || ''}`);
    const textes = [...document.querySelectorAll('[dir=auto],input,textarea')].filter(vu); const avant = textes.map(e => e.style.cssText);
    // Plafonds de l'application (maxFontSizeMultiplier) que le navigateur ignore : libellés de la barre d'onglets.
    const f = e => e.closest('[role=tab]') ? (innerWidth < 360 ? 1.05 : 1.25) : 1.3;
    for (const e of textes) { const s = getComputedStyle(e); e.style.fontSize = parseFloat(s.fontSize) * f(e) + 'px'; if (s.lineHeight !== 'normal') e.style.lineHeight = parseFloat(s.lineHeight) * f(e) + 'px'; }
    d.debordeAgrandi = Math.round(debord());
    d.fautifs = d.debordeAgrandi > 1 ? textes.filter(e => e.getBoundingClientRect().right > innerWidth + 1 || e.parentElement.scrollWidth > e.parentElement.clientWidth + 1).map(e => (e.innerText || e.getAttribute('aria-label') || '').slice(0, 40)).slice(0, 6) : [];
    for (const e of textes) { const b = e.getBoundingClientRect(); let o = e.parentElement; for (let i = 0; o && i < 4; i++, o = o.parentElement) { const s = getComputedStyle(o); if (s.overflowY === 'hidden' && o.scrollHeight - o.clientHeight > 2 && b.bottom > o.getBoundingClientRect().bottom + 2 && !/absolute/.test(s.position)) { d.coupes.push((e.innerText || '').slice(0, 40)); break; } } }
    textes.forEach((e, i) => { e.style.cssText = avant[i]; });
    return d;
  });
  constats.push({ ecran, ...r });
};

// PowerPoint « 09 — Wireframes » de NÉVARYS BEAUTY, construit depuis docs/09-wireframes/contenu.json.
// Usage : node scripts/wireframes/presentation.js <dossier_build> <sortie.pptx>
const path = require('path');
const fs = require('fs');
const pptxgen = require('pptxgenjs');
const SKILL = process.env.PPTX_SKILL;
const { applyTheme } = require(path.join(SKILL, 'scripts/apply_theme.js'));

const RACINE = path.resolve(__dirname, '../..');
const BUILD = process.argv[2];
const SORTIE = process.argv[3];
const { diapos } = JSON.parse(fs.readFileSync(path.join(RACINE, 'docs/09-wireframes/contenu.json'), 'utf8'));

const THEME = {
  name: 'NEVARYS Wireframes', headFontFace: 'Cambria', bodyFontFace: 'Calibri',
  colors: { dk1: '1F1A22', lt1: 'FFFFFF', dk2: '2A0F2E', lt2: 'F2F0F3', accent1: 'B8913E', accent2: '5E2A5A', accent3: '7A7A7A', accent4: 'D9D4DB', accent5: '3A3A3A', accent6: 'E9E4EC', hlink: '5E2A5A', folHlink: '7A7A7A' },
};
const pres = new pptxgen();
pres.layout = 'LAYOUT_WIDE'; // 13.333 × 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = 'NÉVARYS BEAUTY — 09 Wireframes';
pres.author = 'NÉVARYS';
pres.company = 'NÉVARYS';
const C = pres.SchemeColor;
const W = 13.333, H = 7.5, M = 0.5;

pres.defineSlideMaster({
  title: 'COUVERTURE', background: { color: THEME.colors.dk2 },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: M, y: 2.3, w: 7.2, h: 1.3, fontSize: 48, bold: true, color: C.background1, fontFace: THEME.headFontFace, valign: 'bottom', align: 'left', margin: 0 }, text: '' } },
    { placeholder: { options: { name: 'body', type: 'body', x: M, y: 3.7, w: 7.2, h: 0.7, fontSize: 22, color: C.accent1, valign: 'top', align: 'left', margin: 0 }, text: '' } },
  ],
});
pres.defineSlideMaster({
  title: 'INTERCALAIRE', background: { color: THEME.colors.dk2 },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: M, y: 3.0, w: 8.5, h: 1.1, fontSize: 40, bold: true, color: C.background1, fontFace: THEME.headFontFace, valign: 'top', align: 'left', margin: 0 }, text: '' } },
    { placeholder: { options: { name: 'body', type: 'body', x: M, y: 4.15, w: 8.5, h: 0.9, fontSize: 18, color: C.accent4, valign: 'top', align: 'left', margin: 0 }, text: '' } },
  ],
  slideNumber: { x: W - 1.1, y: H - 0.5, w: 0.6, h: 0.3, fontSize: 10, color: C.accent4 },
});
pres.defineSlideMaster({
  title: 'TITRE_SEUL', background: { color: THEME.colors.lt1 },
  objects: [
    { placeholder: { options: { name: 'title', type: 'title', x: M, y: 0.35, w: 9.6, h: 0.75, fontSize: 30, bold: true, color: C.text2, fontFace: THEME.headFontFace, valign: 'middle', align: 'left', margin: 0 }, text: '' } },
    { placeholder: { options: { name: 'body', type: 'body', x: 10.2, y: 0.42, w: 2.63, h: 0.6, fontSize: 11, color: C.accent3, align: 'right', valign: 'middle', margin: 0 }, text: '' } },
    { text: { text: 'NÉVARYS BEAUTY · 09 — Wireframes', options: { x: M, y: H - 0.42, w: 6, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
  ],
  slideNumber: { x: W - 1.1, y: H - 0.45, w: 0.6, h: 0.3, fontSize: 10, color: C.accent3, align: 'right' },
});

const img = rel => path.join(BUILD, rel);
let section = null;
function nouvelle(master, sec) {
  if (sec !== section) { pres.addSection({ title: sec }); section = sec; }
  return pres.addSlide({ masterName: master, sectionTitle: sec });
}
// Image ajustée dans une boîte, sans déformation
function imageDans(s, fichier, iw, ih, x, y, w, h, nom, align = 'gauche') {
  const r = Math.min(w / iw, h / ih);
  const ww = iw * r, hh = ih * r;
  const xx = align === 'centre' ? x + (w - ww) / 2 : x;
  s.addShape(pres.shapes.RECTANGLE, { x: xx - 0.02, y: y - 0.02, w: ww + 0.04, h: hh + 0.04, fill: { color: C.background2 }, line: { color: C.accent4, width: 0.75 }, objectName: `cadre ${nom}` });
  s.addImage({ path: img(fichier), x: xx, y, w: ww, h: hh, altText: nom, objectName: nom });
  return { ww, hh, xx };
}
function puce(s, n, x, y, d = 0.5, sombre = false) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: sombre ? C.accent1 : C.text2 }, line: { type: 'none' }, objectName: `pastille ${n}` });
  s.addText(n, { x, y, w: d, h: d, fontSize: d > 0.6 ? 20 : 12, bold: true, color: C.background1, align: 'center', valign: 'middle', margin: 0, isTextBox: true });
}
function texteBloc(s, titre, corps, x, y, w, h, taille = 14) {
  const runs = [{ text: titre, options: { bold: true, color: C.text2, fontSize: 13, breakLine: true } }];
  (Array.isArray(corps) ? corps : [corps]).forEach((t, i, a) => runs.push({ text: t, options: { fontSize: taille, color: C.text1, breakLine: i < a.length - 1 } }));
  s.addText(runs, { x, y, w, h, valign: 'top', margin: 0, paraSpaceAfter: 4, isTextBox: true });
}

for (const d of diapos) {
  const sec = d.section || ({ couverture: 'Couverture', sommaire: 'Couverture' }[d.type] || (d.num ? `${d.num} — ${d.titre}` : 'Couverture'));
  if (d.type === 'couverture') {
    const s = nouvelle('COUVERTURE', 'Couverture');
    s.addText(d.titre, { placeholder: 'title' });
    s.addText(d.soustitre, { placeholder: 'body' });
    s.addText(d.note, { x: M, y: 4.5, w: 7, h: 0.4, fontSize: 14, color: C.accent4, margin: 0, isTextBox: true });
    const ex = diapos.find(x => x.type === 'wireframe' && x.format === 'desktop');
    imageDans(s, ex.vignette, ex.vw, ex.vh, 8.6, 0.6, 4.2, 6.3, 'aperçu de la page d’accueil', 'centre');
    continue;
  }
  if (d.type === 'intercalaire') {
    const s = nouvelle('INTERCALAIRE', sec);
    s.addText(d.num, { x: M, y: 1.6, w: 2.5, h: 1.3, fontSize: 72, bold: true, color: C.accent1, fontFace: THEME.headFontFace, margin: 0, isTextBox: true });
    s.addText(d.titre, { placeholder: 'title' });
    s.addText(d.soustitre, { placeholder: 'body' });
    continue;
  }
  const s = nouvelle('TITRE_SEUL', sec);
  s.addText(d.titre, { placeholder: 'title' });
  if (d.section) s.addText(d.section, { placeholder: 'body' });

  if (d.type === 'sommaire') {
    d.items.forEach(([n, t, sous], i) => {
      const col = i % 3, lig = Math.floor(i / 3);
      const x = M + col * 4.17, y = 1.45 + lig * 1.85;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 3.95, h: 1.65, fill: { color: C.background2 }, line: { type: 'none' }, rectRadius: 0.12, objectName: `carte ${n}` });
      puce(s, n, x + 0.25, y + 0.25, 0.62, true);
      s.addText(t, { x: x + 1.05, y: y + 0.22, w: 2.75, h: 0.62, fontSize: 16, bold: true, color: C.text2, valign: 'middle', margin: 0, isTextBox: true });
      s.addText(sous, { x: x + 0.25, y: y + 0.95, w: 3.5, h: 0.6, fontSize: 11, color: C.text1, valign: 'top', margin: 0, isTextBox: true });
    });
  } else if (d.type === 'texte') {
    const largeur = 7.4;
    s.addText(d.points.map((p, i, a) => ({ text: p, options: { bullet: true, breakLine: i < a.length - 1 } })), { x: M, y: 1.45, w: largeur, h: 4.9, fontSize: 16, color: C.text1, valign: 'top', paraSpaceAfter: 10, margin: 0, isTextBox: true });
    const x2 = 8.4, w2 = W - M - x2;
    if (d.titre === 'Règles de lecture') {
      const lignes = [['btn', 'Action principale'], ['btn2', 'Action secondaire'], ['img', 'Image ou visuel'], ['carte', 'Carte, panneau'], ['zone', 'Zone numérotée']];
      lignes.forEach(([t, l], i) => {
        const y = 1.5 + i * 0.95;
        if (t === 'btn') s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x2, y, w: 1.5, h: 0.55, fill: { color: C.accent5 }, line: { type: 'none' }, rectRadius: 0.08, objectName: 'légende bouton principal' });
        if (t === 'btn2') s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x2, y, w: 1.5, h: 0.55, fill: { color: C.background1 }, line: { color: C.accent5, width: 1 }, rectRadius: 0.08, objectName: 'légende bouton secondaire' });
        if (t === 'img') { s.addShape(pres.shapes.RECTANGLE, { x: x2, y, w: 1.5, h: 0.7, fill: { color: 'E4E4E4' }, line: { color: '9A9A9A', width: 0.75 }, objectName: 'légende image' }); s.addShape(pres.shapes.LINE, { x: x2, y, w: 1.5, h: 0.7, line: { color: '9A9A9A', width: 0.75 } }); s.addShape(pres.shapes.LINE, { x: x2, y, w: 1.5, h: 0.7, flipV: true, line: { color: '9A9A9A', width: 0.75 } }); }
        if (t === 'carte') s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x2, y, w: 1.5, h: 0.7, fill: { color: 'F3F3F3' }, line: { color: 'A8A8A8', width: 0.75 }, rectRadius: 0.1, objectName: 'légende carte' });
        if (t === 'zone') puce(s, 'Z1', x2 + 0.5, y + 0.05, 0.5);
        s.addText(l, { x: x2 + 1.8, y, w: w2 - 1.8, h: 0.6, fontSize: 14, color: C.text1, valign: 'middle', margin: 0, isTextBox: true });
      });
    } else if (d.titre === 'Navigation') {
      const c = diapos.find(x => x.type === 'composants' && x.elements.some(e => /Header \(mobile\)/.test(e.titre))).elements.find(e => /Header \(mobile\)/.test(e.titre));
      const rh = imageDans(s, c.image, c.iw, c.ih, x2, 1.5, w2, 2.2, 'en-tête mobile', 'centre');
      s.addText('En-tête mobile (wireframe)', { x: x2, y: 1.5 + rh.hh + 0.1, w: w2, h: 0.3, fontSize: 11, color: C.accent3, margin: 0, isTextBox: true });
    } else {
      const ex = diapos.find(x => x.type === 'wireframe' && x.format === 'mobile');
      if (d.encadre) {
        s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x2, y: 1.45, w: w2, h: 2.4, fill: { color: C.background2 }, line: { type: 'none' }, rectRadius: 0.12, objectName: 'encadré méthode' });
        s.addText(d.encadre, { x: x2 + 0.25, y: 1.6, w: w2 - 0.5, h: 2.1, fontSize: 13, color: C.text1, valign: 'top', margin: 0, isTextBox: true });
      }
      const y0 = d.encadre ? 4.05 : 1.45;
      imageDans(s, ex.image, ex.iw, ex.ih, x2, y0, w2, H - 0.7 - y0, 'exemple de wireframe mobile', 'centre');
    }
  } else if (d.type === 'tableau') {
    const petit = d.petit || d.lignes.length > 9;
    const longs = d.lignes.some(l => l.some(t => t.length > 160));
    const taille = petit ? 10 : longs ? 11 : 13;
    const rows = [d.entetes.map(t => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text2 }, fontSize: taille + 1 } }))];
    d.lignes.forEach((l, i) => rows.push(l.map((t, j) => ({ text: t, options: { fontSize: taille, color: C.text1, bold: j === 0, fill: { color: i % 2 ? C.background1 : C.background2 } } }))));
    const ncol = d.entetes.length;
    const colW = ncol === 2 ? [3.6, 8.73] : ncol === 3 ? [4.6, 2.6, 5.13] : ncol === 4 ? [3.4, 2.98, 2.98, 2.97] : [4.33, 1.6, 2, 2.2, 2.2];
    s.addTable(rows, { x: M, y: 1.4, w: W - 2 * M, colW, border: { type: 'solid', color: THEME.colors.accent4, pt: 0.5 }, margin: [3, 6, 3, 6], valign: 'middle', autoPage: false });
    if (d.note) s.addText(d.note, { x: M, y: H - 0.95, w: W - 2 * M, h: 0.45, fontSize: 11, italic: true, color: C.accent3, margin: 0, isTextBox: true });
  } else if (d.type === 'wireframe' || d.type === 'variante') {
    if (d.format === 'mobile') {
      const zoneH = 4.35;
      imageDans(s, d.image, d.iw, d.ih, M, 1.3, W - 2 * M, zoneH, `wireframe ${d.titre}`, 'centre');
      const y = 1.3 + zoneH + 0.2, hb = H - 0.55 - y;
      texteBloc(s, 'Objectif', d.objectif, M, y, 4.4, hb, 12);
      texteBloc(s, 'Zones', d.zones.length ? d.zones.join('  ·  ') : 'Vue d’état (élément ouvert)', 5.1, y, 4.2, hb, 12);
      texteBloc(s, 'Repères', [`URL ${d.url}`, d.mesures, d.ecrans > d.segments ? `${d.segments} premiers écrans sur ${d.ecrans}` : `${d.segments} écran(s) de haut`], 9.5, y, W - M - 9.5, hb, 11);
    } else {
      const boiteW = d.format === 'tablet' ? 4.6 : 7.3;
      const r = imageDans(s, d.image, d.iw, d.ih, M, 1.3, boiteW, 5.55, `premier écran ${d.titre}`);
      s.addText('Premier écran', { x: M, y: 1.3 + r.hh + 0.05, w: 3, h: 0.25, fontSize: 10, color: C.accent3, margin: 0, isTextBox: true });
      const xv = M + r.ww + 0.35;
      const rv = imageDans(s, d.vignette, d.vw, d.vh, xv, 1.3, 2.3, 5.55, `page entière ${d.titre}`, 'centre');
      s.addText('Page entière', { x: xv, y: 1.3 + rv.hh + 0.05, w: 2.3, h: 0.25, fontSize: 10, color: C.accent3, align: 'center', margin: 0, isTextBox: true });
      const xt = xv + 2.3 + 0.35, wt = W - M - xt;
      if (d.type === 'variante') {
        texteBloc(s, 'Principe', d.texte, xt, 1.3, wt, 5.4, 13);
      } else {
        texteBloc(s, 'Objectif', d.objectif, xt, 1.3, wt, 1.6, 12);
        texteBloc(s, 'Zones', d.zones.length ? d.zones : ['Vue d’état'], xt, 2.95, wt, 2.4, 11);
        texteBloc(s, 'Repères', [d.url, d.mesures], xt, 5.4, wt, 1.4, 10);
      }
    }
  } else if (d.type === 'composants') {
    d.elements.forEach((e, i) => {
      const x = M + i * 6.27, w = 5.97;
      s.addText(e.titre, { x, y: 1.3, w, h: 0.4, fontSize: 16, bold: true, color: C.text2, margin: 0, isTextBox: true });
      s.addText(e.texte, { x, y: 1.72, w, h: 0.7, fontSize: 12, color: C.text1, valign: 'top', margin: 0, isTextBox: true });
      imageDans(s, e.image, e.iw, e.ih, x, 2.55, w, H - 0.75 - 2.55, e.titre, 'centre');
    });
  } else if (d.type === 'frise') {
    const n = d.etapes.length, larg = (W - 2 * M) / n;
    s.addShape(pres.shapes.LINE, { x: M + larg / 2, y: 2.05, w: larg * (n - 1), h: 0, line: { color: C.accent4, width: 2 } });
    d.etapes.forEach(([v, date, t, txt], i) => {
      const x = M + i * larg;
      puce(s, v, x + larg / 2 - 0.4, 1.65, 0.8, i === n - 1);
      s.addText(date, { x, y: 2.6, w: larg - 0.2, h: 0.3, fontSize: 11, color: C.accent3, align: 'center', margin: 0, isTextBox: true });
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.1, y: 3.0, w: larg - 0.3, h: 2.7, fill: { color: C.background2 }, line: { type: 'none' }, rectRadius: 0.1, objectName: `version ${v}` });
      s.addText([{ text: t, options: { bold: true, fontSize: 14, color: C.text2, breakLine: true } }, { text: txt, options: { fontSize: 12, color: C.text1 } }], { x: x + 0.3, y: 3.15, w: larg - 0.7, h: 2.4, valign: 'top', margin: 0, paraSpaceAfter: 6, isTextBox: true });
    });
    if (d.note) s.addText(d.note, { x: M, y: 6.1, w: W - 2 * M, h: 0.5, fontSize: 12, italic: true, color: C.accent2, margin: 0, isTextBox: true });
  }
}

(async () => {
  await pres.writeFile({ fileName: SORTIE });
  await applyTheme(SORTIE, THEME);
  console.log('ok', SORTIE);
})();

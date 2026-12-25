// Verdict des budgets (P03 V02, C07) : un écran n'est conforme que si CHAQUE passage attendu l'est. Un passage absent ou
// en erreur, une ressource non terminée ou une mesure manquante ne valent jamais un succès.
const IMPERATIVES = ['html', 'fcp']; // zéro = rien n'a été mesuré, quel que soit le budget

function evaluer(passages, seuils, { attendus, surcouche = false }) {
  const depasse = new Set(); const bloque = [];
  if (!passages.length || passages.length < attendus) bloque.push(`${Math.max(attendus - passages.length, 1)} passage(s) absent(s)`);
  passages.forEach((p, i) => {
    const rang = `passage ${i + 1}`;
    if (p.erreur) { bloque.push(`${rang} : ${p.erreur}`); return; }
    if (p.incompletes?.length) bloque.push(`${rang} : ressource(s) non terminée(s) ${p.incompletes.join(', ')}`);
    if (surcouche && !p.surcouche) bloque.push(`${rang} : surcouche non mesurée`);
    for (const k of IMPERATIVES) if (!(p[k] > 0)) bloque.push(`${rang} : ${k} non mesuré`);
    for (const [k, seuil] of Object.entries(seuils)) {
      if (!Number.isFinite(p[k]) || (k === 'lcp' && p[k] <= 0)) bloque.push(`${rang} : ${k} non mesuré`);
      else if (p[k] > seuil) depasse.add(k);
      if (p.surcouche?.[k] > seuil) depasse.add(k);
    }
  });
  return { conforme: !depasse.size && !bloque.length, depasse: [...depasse], bloque };
}

// Poids en Kio de requêtes (octets reçus) : jamais arrondi avant la comparaison, 61 441 octets dépassent 60 Kio.
const kio = (requetes) => requetes.reduce((s, r) => s + r.o, 0) / 1024;

module.exports = { evaluer, kio };

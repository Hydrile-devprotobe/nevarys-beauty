import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import { couleursImperial, jetonsMouvement } from '../src/jetons.ts';
import { CHOIX_MOUVEMENT, choixValide, niveauEffectif, reglageMouvement } from '../src/mouvement.ts';

const lire = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8');

test('couleurs du mobile identiques à la source partagée avec le web', () => {
  const source = JSON.parse(lire('../../jetons/themes.json'))['couleurs-mobile'] as Record<string, string>;
  assert.deepEqual({ ...couleursImperial }, source);
  assert.equal(couleursImperial.nocturne, '#120A18');
  assert.equal(couleursImperial.gold, '#E6C477');
});

test('durées du mobile issues des jetons de mouvement, « chart » compris', () => {
  assert.equal(jetonsMouvement['dur-micro'], 160);
  assert.equal(jetonsMouvement['dur-chart'], 550);
  const theme = lire('../src/theme.tsx');
  assert.match(theme, /from '\.\/jetons'/);
  const bloc = theme.slice(theme.indexOf('export const motion'), theme.indexOf('};', theme.indexOf('export const motion')));
  assert.doesNotMatch(bloc, /: *\d/); // aucune durée littérale
});

test('chaque animation du mobile suit les jetons et le réglage « réduire les animations »', () => {
  const dossier = new URL('../src/', import.meta.url);
  const fichiers = (readdirSync(dossier, { recursive: true }) as string[]).filter(f => f.endsWith('.tsx'));
  let animations = 0;
  for (const f of fichiers) {
    const code = readFileSync(new URL(f, dossier), 'utf8');
    for (const [appel] of code.matchAll(/Animated\.(?:timing|spring)\([^)]*\{[^}]*\}/g)) {
      animations += 1;
      assert.doesNotMatch(appel, /duration: *\d*[1-9]/, `${f} : durée écrite en dur`);
      assert.match(appel, /useNativeDriver: true/, f);
      assert.match(appel, /courbes\./, `${f} : courbe hors jetons`);
    }
    if (/Animated\.(timing|spring)|animationType=|[^-]animation: /.test(code)) assert.match(code, /useReduceMotion\(\)/, `${f} : réglage système ignoré`);
    assert.doesNotMatch(code, /animationType="/, f);
  }
  assert.ok(animations >= 6, String(animations));
});

test('mouvement : trois niveaux, réglage du téléphone prioritaire, « immersif » dans la boutique seulement', () => {
  for (const choix of ['auto', 'essentiel', 'standard', 'immersif'] as const) {
    assert.equal(niveauEffectif(choix, true, true), 'essentiel', `${choix} : le réglage du téléphone passe en premier`);
    assert.equal(niveauEffectif(choix, false), choix === 'essentiel' ? 'essentiel' : 'standard', `${choix} : hors boutique`);
  }
  assert.equal(niveauEffectif('immersif', false, true), 'immersif');
  assert.equal(niveauEffectif('auto', false, true), 'standard');
  for (const v of [null, undefined, 3, '', 'IMMERSIF', { valeur: 'immersif' }, 'x'.repeat(5000)]) assert.equal(choixValide(v), 'auto');
  assert.deepEqual(CHOIX_MOUVEMENT.map(c => c.valeur), ['auto', 'essentiel', 'standard', 'immersif']);
});

test('mouvement : le choix est suivi en direct, puis l’abonnement s’arrête', () => {
  let appels = 0;
  const arreter = reglageMouvement.suivre(() => { appels += 1; });
  reglageMouvement.changer('immersif'); assert.equal(reglageMouvement.lire(), 'immersif');
  arreter(); reglageMouvement.changer('auto'); assert.equal(appels, 1);
});

test('mouvement : « immersif » absent du sac, du paiement et de l’espace personnel', () => {
  const dossier = new URL('../src/', import.meta.url);
  const usages = (readdirSync(dossier, { recursive: true }) as string[]).filter(f => /\.tsx$/.test(f) && f !== 'theme.tsx')
    .filter(f => /<Scene\b|useNiveau\(true\)/.test(readFileSync(new URL(f, dossier), 'utf8')));
  assert.deepEqual(usages.sort(), ['screens/discover.tsx', 'screens/product.tsx']);
});

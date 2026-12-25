// E02-J : contrôles statiques sur la source de l'application (aucune valeur visuelle ou durée écrite dans un écran, pas de WebView).
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';

const SRC = join(import.meta.dirname, '../src');
const fichiers = (readdirSync(SRC, { recursive: true }) as string[]).filter(f => /\.tsx?$/.test(f) && f !== 'jetons.ts').map(f => ({ f, s: readFileSync(join(SRC, f), 'utf8') }));
const releve = (motif: RegExp, sauf: string[] = []) => fichiers.filter(x => !sauf.includes(x.f)).flatMap(({ f, s }) => s.split('\n').flatMap((l, i) => motif.test(l) ? [`${f}:${i + 1} ${l.trim().slice(0, 90)}`] : []));

test('aucune couleur écrite hors du thème', () => assert.deepEqual(releve(/#[0-9A-Fa-f]{3,8}\b|\brgba?\(/), []));
test('aucune taille de police écrite hors de l’échelle', () => assert.deepEqual(releve(/fontSize: *[0-9]/), []));
test('aucune durée littérale hors de delais.ts et des jetons', () => assert.deepEqual([
  ...releve(/\bduration: *(reduce \? 0 : )?[1-9]/), ...releve(/\bdelay: *[1-9]/),
  ...fichiers.filter(x => x.f !== 'delais.ts').flatMap(({ f, s }) => [...s.matchAll(/set(?:Timeout|Interval)\([\s\S]{0,400}?, *([0-9][0-9_]*)\)/g)].map(m => `${f} ${m[1]}`)),
], []));
test('aucune WebView de substitution', () => {
  assert.deepEqual(releve(/webview/i), []);
  const p = JSON.parse(readFileSync(join(SRC, '../package.json'), 'utf8')) as { dependencies: Record<string, string> };
  assert.ok(!Object.keys(p.dependencies).some(d => /webview|wap/i.test(d)));
});
// Le rôle « image » ne s'écrit que conditionné au libellé : un visuel sans nom reste décoratif.
test('aucune image annoncée sans nom', () => assert.deepEqual(releve(/accessibilityRole="image"/), []));
test('chaque zone tactile a un rôle',() => assert.deepEqual(fichiers.flatMap(({ f, s }) =>
  [...s.matchAll(/<Pressable\b[\s\S]*?(?=<Pressable\b|$)/g)].filter(m => !/accessibilityRole=/.test(m[0].slice(0, 700))).map(m => `${f} ${m[0].slice(0, 80)}`)), []));
test('les états sont donnés en aria-* : seule forme lue à la fois par Android, iOS et l’export web', () => assert.deepEqual(releve(/accessibility(State|Value)=/), []));
test('chaque animation native respecte « réduire les animations »', () => assert.deepEqual(
  fichiers.filter(({ s }) => /Animated\.(timing|loop|spring)/.test(s) && !/useReduceMotion/.test(s)).map(x => x.f), []));
test('le vocabulaire affiché est « sac », jamais « panier »', () => assert.deepEqual(releve(/^(?!\s*(\/\/|\*|\/\*)).*(["'`>][^"'`<]*\bpaniers?\b(?!'))/i, ['deepLinks.ts']).filter(l => !/catch \{|\/\//.test(l)), []));

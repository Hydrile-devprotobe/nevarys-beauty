import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { couleursImperial, jetonsMouvement } from '../src/jetons.ts';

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

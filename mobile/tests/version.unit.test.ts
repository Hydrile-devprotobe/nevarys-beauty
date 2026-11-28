import assert from 'node:assert/strict';
import { test } from 'node:test';
import { compareVersions, updateToOffer } from '../src/version.ts';

test('comparaison numérique des versions', () => {
  assert.equal(compareVersions('1.10.0', '1.9.9'), 1);
  assert.equal(compareVersions('1.0', '1.0.0'), 0);
  assert.equal(compareVersions('0.9.1', '1.0.0'), -1);
});

test('invitation non bloquante seulement si une version plus récente existe et n’a pas été écartée', () => {
  assert.equal(updateToOffer('1.0.0', '1.1.0', false, null), '1.1.0');
  assert.equal(updateToOffer('1.1.0', '1.1.0', false, null), null);
  assert.equal(updateToOffer('1.2.0', '1.1.0', false, null), null);
  assert.equal(updateToOffer('1.0.0', '1.1.0', false, '1.1.0'), null);
  assert.equal(updateToOffer('1.0.0', '1.2.0', false, '1.1.0'), '1.2.0');
  assert.equal(updateToOffer('1.0.0', '1.1.0', true, null), null); // bloquante : écran dédié
  assert.equal(updateToOffer('1.0.0', undefined, false, null), null);
});

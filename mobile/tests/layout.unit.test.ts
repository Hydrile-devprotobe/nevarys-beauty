import { test } from 'node:test';
import assert from 'node:assert/strict';
import { COQUILLE_MAX, miseEnPage } from '../src/layout.ts';

test('petit smartphone : deux colonnes qui tiennent dans la largeur', () => {
  for (const largeur of [320, 360, 375, 390, 412, 430]) {
    const m = miseEnPage(largeur, 800);
    assert.equal(m.colonnes, 2, `${largeur}`);
    assert.ok(m.carte * 2 + m.ecart <= largeur - 2 * m.gouttiere, `${largeur} : grille dans la largeur`);
    assert.ok(m.carte >= 120, `${largeur} : carte assez large (${m.carte})`);
    assert.equal(m.compact, false);
    assert.equal(m.large, false);
  }
});

test('tablette et grand écran : plus de colonnes, coquille bornée', () => {
  assert.equal(miseEnPage(768, 1024).colonnes, 3);
  assert.equal(miseEnPage(820, 1180).colonnes, 3);
  assert.equal(miseEnPage(1024, 768).colonnes, 4);
  assert.equal(miseEnPage(2560, 1440).coquille, COQUILLE_MAX);
  assert.ok(miseEnPage(1024, 768).large);
});

test('paysage smartphone : chrome compact et hauteurs bornées par la fenêtre', () => {
  const m = miseEnPage(844, 390);
  assert.equal(m.compact, true);
  assert.ok(m.ouverture <= 390 * 0.6, `ouverture ${m.ouverture}`);
  assert.ok(m.photo <= 390 * 0.7, `photo ${m.photo}`);
});

test('texte système agrandi : colonnes réduites, jamais zéro', () => {
  assert.equal(miseEnPage(390, 844, 1.6).colonnes, 1);
  assert.equal(miseEnPage(390, 844, 2).colonnes, 1);
  assert.equal(miseEnPage(1024, 768, 1.6).colonnes, 3);
  assert.equal(miseEnPage(200, 400).colonnes, 1);
  assert.ok(miseEnPage(0, 0).colonnes >= 1);
});

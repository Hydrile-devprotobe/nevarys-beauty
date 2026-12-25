// Message bref : horloge maîtrisée, fin d'animation déclenchée à la main (elle peut arriver en retard sur un téléphone).
import { test, type TestContext } from 'node:test';
import assert from 'node:assert/strict';
import { messageBref } from '../src/messageBref.ts';

function monter(t: TestContext) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const vus: (string | null)[] = [];
  const sorties: ((termine: boolean) => void)[] = [];
  const toast = messageBref<string>({ poser: (m) => vus.push(m), entrer: () => {}, sortir: (f) => sorties.push(f) });
  return { toast, sorties, affiche: () => vus.at(-1), tick: (ms: number) => t.mock.timers.tick(ms) };
}

test('un message disparaît après sa durée puis la fin de sa sortie', (t) => {
  const { toast, sorties, affiche, tick } = monter(t);
  toast.montrer('A', 3200); tick(3199); assert.equal(sorties.length, 0);
  tick(1); assert.equal(sorties.length, 1); assert.equal(affiche(), 'A');
  sorties[0](true); assert.equal(affiche(), null);
});

test('le rappel en retard du premier message n’efface pas le second', (t) => {
  const { toast, sorties, affiche, tick } = monter(t);
  toast.montrer('A', 3200); tick(3200); toast.montrer('B', 3200);
  sorties[0](true); assert.equal(affiche(), 'B');
});

test('une sortie interrompue ne retire rien', (t) => {
  const { toast, sorties, affiche, tick } = monter(t);
  toast.montrer('A', 3200); tick(3200); sorties[0](false); assert.equal(affiche(), 'A');
});

test('le second message dispose de sa durée entière et disparaît à son tour', (t) => {
  const { toast, sorties, affiche, tick } = monter(t);
  toast.montrer('A', 3200); tick(3000); toast.montrer('B', 5000); tick(4999); assert.equal(sorties.length, 0);
  tick(1); assert.equal(sorties.length, 1); sorties[0](true); assert.equal(affiche(), null);
});

test('après l’arrêt, aucune sortie ni aucun effacement', (t) => {
  const { toast, sorties, affiche, tick } = monter(t);
  toast.montrer('A', 3200); tick(3200); toast.arreter(); sorties[0](true); assert.equal(affiche(), 'A');
  toast.montrer('B', 3200); toast.arreter(); tick(10_000); assert.equal(sorties.length, 1);
});

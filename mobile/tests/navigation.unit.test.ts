// E02-J : cinq onglets exacts, Concierge contextuel, liens profonds validés, reprise au dernier écran public.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BUDGETS, contexteDe, servicesPour, SUGGESTIONS } from '../src/concierge.ts';
import { parseDeepLink } from '../src/deepLinks.ts';
import { stateForUrl } from '../src/navigation/linking.ts';
import { nomLu, ONGLETS } from '../src/navigation/onglets.ts';
import { placeActuelle, placeARendre } from '../src/navigation/reprise.ts';

test('cinq onglets, exactement et dans cet ordre : Accueil, Boutique, Univers, Sac, Mon espace', () => {
  assert.deepEqual(ONGLETS.map(o => o.libelle), ['Accueil', 'Boutique', 'Univers', 'Sac', 'Mon espace']);
  assert.deepEqual(ONGLETS.map(o => o.nom), ['Home', 'Shop', 'Universe', 'Cart', 'Account']);
});

test('le nombre d’articles du sac est lu avec l’onglet', () => {
  const sac = ONGLETS[3];
  assert.match(nomLu(sac, 0), /^Sac/);
  assert.match(nomLu(sac, 1), /1 article$/);
  assert.match(nomLu(sac, 3), /3 articles$/);
  assert.equal(nomLu(ONGLETS[0], 3), 'Accueil');
});

test('Concierge : l’aide dépend de l’écran d’origine et ne propose que des services réels', () => {
  assert.deepEqual(contexteDe('Product', { slug: 'riggs-london', autre: 1 }), { sujet: 'produit', slug: 'riggs-london' });
  assert.equal(contexteDe('Checkout').sujet, 'sac');
  assert.deepEqual(contexteDe('Order', { reference: 'NV-1' }), { sujet: 'commande', reference: 'NV-1' });
  assert.equal(contexteDe('Club').sujet, 'compte');
  assert.equal(contexteDe('Home').sujet, 'decouverte');
  assert.equal(servicesPour({ sujet: 'produit', nom: 'Riggs' })[0].cle, 'ecrire');
  assert.equal(servicesPour({ sujet: 'commande', reference: 'NV-1' })[0].cle, 'signaler');
  assert.equal(servicesPour({ sujet: 'decouverte' })[0].cle, 'rechercher');
  const ecrans = new Set(['Catalog', 'Articles', 'Orders', 'Help', 'Club', 'NewMessage', 'Support', 'Collections']);
  for (const sujet of ['decouverte', 'produit', 'sac', 'commande', 'compte'] as const) {
    const s = servicesPour({ sujet, reference: 'NV-1', nom: 'X'.repeat(300) });
    assert.ok(s.length >= 5 && new Set(s.map(x => x.cle)).size === s.length, sujet);
    for (const x of s) assert.ok(ecrans.has(x.ecran), `${sujet} → ${x.ecran}`);
  }
  for (const x of SUGGESTIONS) assert.ok(ecrans.has(x.ecran));
  for (const b of BUDGETS) for (const v of [b.minPrice, b.maxPrice]) assert.ok(v === undefined || Number.isInteger(v), 'FCFA entiers');
});

const HOTES = ['beauty.nevarys.cm'];
test('liens profonds : nouvelles entrées, pile de retour cohérente', () => {
  const chemin = (u: string) => (stateForUrl(u, HOTES)?.routes ?? []).map(r => (r.params as { screen?: string } | undefined)?.screen ?? (r.name === 'Tabs' ? 'Home' : r.name)).join('>');
  assert.equal(chemin('https://beauty.nevarys.cm/univers/'), 'Universe');
  assert.equal(chemin('https://beauty.nevarys.cm/panier/'), 'Cart');
  assert.equal(chemin('nevarys://assistant'), 'Home>Concierge');
  assert.equal(chemin('nevarys://suivi'), 'Account>Orders');
  assert.equal(chemin('nevarys://compte'), 'Account');
  assert.equal(chemin('nevarys://conseils'), 'Universe>Articles');
  assert.equal(chemin('nevarys://conseils/bien-choisir'), 'Universe>Articles>Article');
  assert.equal(chemin('nevarys://compte/fidelite'), 'Account>Club');
});

test('liens profonds hostiles ou mal formés : jamais d’exception, retour à l’accueil', () => {
  for (const u of ['nevarys://%E0%A4%A', 'https://beauty.nevarys.cm/%', 'https://beauty.nevarys.cm/conseils/../../compte', 'nevarys://conseils/%3Cscript%3E',
    'nevarys://produit/a%00b', 'javascript:alert(1)', 'https://attaquant.example/panier/', 'nevarys://compte/autre', '', 'nevarys://', '\u0000']) {
    assert.doesNotThrow(() => stateForUrl(u, HOTES), u);
    const lien = parseDeepLink(u, HOTES);
    assert.ok(lien === null || !('slug' in lien) || /^[a-z0-9-]+$/.test(lien.slug), `${u} → ${JSON.stringify(lien)}`);
  }
  assert.equal(parseDeepLink('https://attaquant.example/panier/', HOTES), null);
  assert.equal(parseDeepLink('nevarys://compte/autre'), null);
});

const T = 1_800_000_000_000;
test('reprise : on retrouve l’onglet et les écrans publics ouverts', () => {
  const p = placeActuelle({ index: 1, routes: [{ name: 'Tabs', state: { index: 1, routes: [{ name: 'Home' }, { name: 'Shop' }] } }, { name: 'Product', params: { slug: 'riggs-london', jeton: 'x' } }] }, T);
  assert.deepEqual(p?.routes, [{ name: 'Tabs', params: { screen: 'Shop' } }, { name: 'Product', params: { slug: 'riggs-london' } }]);
  assert.deepEqual(placeARendre(JSON.stringify(p), T + 60_000)?.routes, p?.routes);
});

test('reprise : rien de privé n’est mémorisé, une place ancienne ou altérée est ignorée', () => {
  const p = placeActuelle({ index: 2, routes: [{ name: 'Tabs', state: { index: 4, routes: ONGLETS.map(o => ({ name: o.nom })) } }, { name: 'Order', params: { reference: 'NV-SECRET' } }, { name: 'Product', params: { slug: 'a' } }] }, T);
  assert.ok(!JSON.stringify(p).includes('NV-SECRET'));
  assert.deepEqual(p?.routes.map(r => r.name), ['Tabs']);
  for (const nom of ['Payment', 'Order', 'Login', 'Reset', 'Verify', 'Profile', 'GiftCard', 'Subscribe', 'Conversation'])
    assert.equal(placeARendre(JSON.stringify({ a: T, routes: [{ name: 'Tabs' }, { name: nom, params: { x: 1 } }] }), T), undefined, nom);
  const bonne = JSON.stringify({ a: T, routes: [{ name: 'Tabs', params: { screen: 'Shop' } }] });
  assert.ok(placeARendre(bonne, T));
  assert.equal(placeARendre(bonne, T + 31 * 60_000), undefined, 'trop ancienne');
  assert.equal(placeARendre(bonne, T - 1), undefined, 'horloge reculée');
  for (const brut of [null, '', '{', '[]', '{"a":1}', JSON.stringify({ a: T, routes: [{ name: 'Product', params: { slug: 'a' } }] }), JSON.stringify({ a: T, routes: [{ name: 'Tabs' }, { name: 'Product', params: { slug: '../x' } }] })])
    assert.equal(placeARendre(brut, T), undefined, String(brut));
});

// Tests unitaires : panier, liens profonds, messages d'erreur, formats.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { addLine, applyQuotePrices, emptyCart, indicativeSubtotal, itemCount, lineKey, QUANTITE_MAX, removeLine, restoreCart, setQuantity, toQuoteLines } from '../src/cartLogic.ts';
import { parseDeepLink, productShareUrl } from '../src/deepLinks.ts';
import { errorMessage, fieldErrors } from '../src/errors.ts';
import { dateFr, emailValide, fcfa, motDePasseAcceptable, phoneE164, pluriel } from '../src/format.ts';
import { ApiError } from '../src/http.ts';
import { routesForLink, stateForUrl } from '../src/navigation/linking.ts';

const ligne = { sku: 'A-1', productSlug: 'a', name: 'A', label: '30 ml', imageUrl: null, unitPrice: 1000 };

test('panier : ajout, cumul plafonné, suppression et quantité nulle', () => {
  let s = addLine(emptyCart, { ...ligne, quantity: 2 });
  s = addLine(s, { ...ligne, quantity: 9 });
  assert.equal(s.lines[0].quantity, QUANTITE_MAX);
  assert.equal(itemCount(s), QUANTITE_MAX);
  assert.equal(indicativeSubtotal(s), 10000);
  assert.equal(setQuantity(s, 'A-1', 3).lines[0].quantity, 3);
  assert.equal(setQuantity(s, 'A-1', 0).lines.length, 0);
  assert.equal(removeLine(s, 'A-1').lines.length, 0);
  assert.equal(setQuantity(s, 'A-1', 99).lines[0].quantity, QUANTITE_MAX);
});

test('Box configurée : une seule unité, clé dépendante de la sélection, ordre indifférent', () => {
  const a = addLine(emptyCart, { ...ligne, sku: 'BX', quantity: 3, selection: ['B', 'A'] });
  assert.equal(a.lines[0].quantity, 1);
  assert.equal(lineKey('BX', ['B', 'A']), lineKey('BX', ['A', 'B']));
  const b = addLine(a, { ...ligne, sku: 'BX', selection: ['A', 'C'] });
  assert.equal(b.lines.length, 2);
  assert.equal(setQuantity(b, b.lines[0].key, 5).lines[0].quantity, 1);
  assert.deepEqual(toQuoteLines(a)[0].selection, ['B', 'A']);
});

test('panier relu depuis le stockage : le contenu invalide est ignoré et la carte cadeau jamais conservée', () => {
  const r = restoreCart({ lines: [{ sku: 'X', name: 'X', unitPrice: 5, quantity: 99, selection: [], imageUrl: 'http://x/i.jpg' }, { sku: 3 }, null], promoCode: 'DIX', giftCardCode: 'SECRET' });
  assert.equal(r.lines.length, 1);
  assert.equal(r.lines[0].quantity, QUANTITE_MAX);
  assert.equal(r.lines[0].imageUrl, null);
  assert.equal(r.giftCardCode, '');
  assert.equal(restoreCart('n’importe quoi').lines.length, 0);
});

test('liens profonds : schéma nevarys et pages de la boutique reconnus', () => {
  const h = ['boutique.cm'];
  assert.deepEqual(parseDeepLink('nevarys://produit/serum-eclat', h), { screen: 'Product', slug: 'serum-eclat' });
  assert.deepEqual(parseDeepLink('https://boutique.cm/produit/serum-eclat/', h), { screen: 'Product', slug: 'serum-eclat' });
  assert.deepEqual(parseDeepLink('https://boutique.cm/collection/rituel/', h), { screen: 'Collection', slug: 'rituel' });
  assert.deepEqual(parseDeepLink('https://boutique.cm/compte/commandes/NV-AB12CD', h), { screen: 'Order', reference: 'NV-AB12CD' });
  assert.deepEqual(parseDeepLink('https://boutique.cm/compte/abonnements/12/', h), { screen: 'Subscription', id: 12 });
  assert.deepEqual(parseDeepLink('https://boutique.cm/parrainage/abc123/', h), { screen: 'Referral', code: 'ABC123' });
  assert.deepEqual(parseDeepLink('https://boutique.cm/box/box-mensuelle/', h), { screen: 'Box', slug: 'box-mensuelle' });
});

test('liens profonds : hôtes étrangers, ports, identifiants et adresses mal formées sont ignorés', () => {
  const h = ['boutique.cm'];
  for (const u of ['https://evil.cm/produit/x/', 'https://boutique.cm:8443/produit/x/', 'https://u:p@boutique.cm/produit/x/', 'http://boutique.cm/produit/x/',
    'javascript:alert(1)', 'pas une url', 'nevarys://produit/Slug Invalide', 'https://boutique.cm/inconnu/x', 'nevarys://compte/commandes/%00']) {
    assert.equal(parseDeepLink(u, h), null, u);
  }
});

test('une tentative de remontée de répertoire est normalisée en simple identifiant, jamais en chemin', () => {
  assert.deepEqual(parseDeepLink('nevarys://produit/../../etc', []), { screen: 'Product', slug: 'etc' });
});

test('un lien ouvre l’écran cible précédé de l’accueil ; une URL inconnue est ignorée', () => {
  const s = stateForUrl('nevarys://produit/serum', []);
  assert.deepEqual(s?.routes.map(r => r.name), ['Tabs', 'Product']);
  assert.deepEqual(routesForLink({ screen: 'Order', reference: 'NV-1234' }).map(r => r.name), ['Tabs', 'Orders', 'Order']);
  assert.equal(stateForUrl('https://x.cm/rien', ['x.cm']), null);
  assert.equal(productShareUrl('https://b.cm/', 'a b'), 'https://b.cm/produit/a%20b/');
});

test('messages d’erreur lisibles, sans code technique', () => {
  assert.match(errorMessage(new ApiError(401, 'invalid_credentials')), /incorrect/);
  assert.match(errorMessage(new ApiError(0, 'offline', '', { offline: true })), /Connexion interrompue/);
  assert.equal(errorMessage(new ApiError(409, 'subscription_refused', 'Seul un abonnement actif peut être suspendu.')), 'Seul un abonnement actif peut être suspendu.');
  assert.match(errorMessage(new ApiError(503, 'error')), /momentanément indisponible/);
  assert.equal(errorMessage(new Error('boom')), 'Un souci est survenu. Réessayez dans un instant.');
  assert.deepEqual(fieldErrors(new ApiError(422, 'invalid_address', '', { fields: ['phone'], details: { phone: 'invalid' } })), { phone: 'Vérifiez l’adresse : ville livrable, quartier desservi et téléphone valide.' });
});

test('formats : FCFA entier, dates, téléphone, e-mail, mot de passe', () => {
  assert.equal(fcfa(1234567), '1 234 567 FCFA');
  assert.equal(fcfa(null), '—');
  assert.equal(dateFr('2026-11-28T09:05:00Z').includes('nov.'), true);
  assert.equal(dateFr('n’importe quoi'), '—');
  assert.equal(phoneE164('6 99 00 00 00'), '+237699000000');
  assert.equal(phoneE164('+237 699-000-000'), '+237699000000');
  assert.equal(phoneE164('12345'), undefined);
  assert.equal(emailValide('a@b.cm'), true);
  assert.equal(emailValide('a@b'), false);
  assert.equal(motDePasseAcceptable('Prune-et-Or-2026!'), true);
  assert.equal(motDePasseAcceptable('123456789012'), false);
  assert.equal(motDePasseAcceptable('court1'), false);
  assert.equal(pluriel(2, 'point'), '2 points');
});

test('prix alignés sur le devis serveur après un refus « prix modifié »', () => {
  const s = addLine(emptyCart, { ...ligne, quantity: 1 });
  const r = applyQuotePrices(s, [{ sku: 'A-1', unitPrice: 1500, available: true }, { sku: 'Z', unitPrice: 1, available: true }]);
  assert.equal(r.lines[0].unitPrice, 1500);
  assert.equal(applyQuotePrices(s, [{ sku: 'A-1', unitPrice: 1, available: false }]).lines[0].unitPrice, 1000);
});

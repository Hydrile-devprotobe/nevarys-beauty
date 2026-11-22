// Tests unitaires du client API (sans serveur) : node --experimental-strip-types --test tests/
import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  approvedPaymentUrl, CheckoutRejected, createClient, deliverableZones, parseCatalog, parseOrder, Uncertain,
} from '../src/api.ts';

const hosts = ['pay.notchpay.co', 'boutique.recette.nevarys.cm'];

test('seules les pages HTTPS des hôtes approuvés s’ouvrent', () => {
  assert.equal(approvedPaymentUrl('https://pay.notchpay.co/pay_1', hosts), 'https://pay.notchpay.co/pay_1');
  for (const url of [
    'http://pay.notchpay.co/pay_1', 'https://pay.notchpay.co:8443/x', 'https://u:p@pay.notchpay.co/x',
    'https://pay.notchpay.co.evil.cm/x', 'https://evil.cm/?https://pay.notchpay.co', 'javascript:alert(1)', 'pas une url',
  ]) assert.equal(approvedPaymentUrl(url, hosts), undefined, url);
});

test('catalogue : XAF entier exigé, images HTTPS seulement, quartiers et zones autorisées lus', () => {
  const catalog = parseCatalog({
    currency: 'XAF',
    products: [{ id: 'ambre', name: 'Ambre', category: 'Parfums', description: '', imageUrl: 'http://x/a.webp',
      variants: [{ sku: 'AMBRE-30', label: '30 ml', amount: 22000, available: true }], zoneIds: ['douala-pilote'], demo: true }],
    zones: [{ id: 'douala-pilote', label: 'Douala', fee: 1500, delay: '24 h', areas: ['Akwa'] },
      { id: 'yaounde-pilote', label: 'Yaoundé', fee: 2000, areas: [] }, { id: 'x', label: 'X', fee: 12.5 }],
  });
  assert.equal(catalog.products[0].imageUrl, undefined);
  assert.deepEqual(catalog.zones.map(z => z.id), ['douala-pilote', 'yaounde-pilote']);
  assert.deepEqual(deliverableZones(catalog.zones, catalog.products).map(z => z.id), ['douala-pilote']);
  assert.throws(() => parseCatalog({ currency: 'EUR', products: [], zones: [] }));
  assert.throws(() => parseCatalog({ currency: 'XAF', zones: [], products: [{ id: 'a', name: 'A', variants: [{ sku: 'A', amount: 10.5, available: true }] }] }));
});

test('statut : URL de paiement non approuvée retirée, statut inconnu refusé', () => {
  const order = parseOrder({ id: '1', reference: 'NV-1', token: 't', amount: 16000, currency: 'XAF', status: 'pending',
    paymentUrl: 'https://autre.cm/pay' }, hosts);
  assert.equal(order.paymentUrl, undefined);
  assert.throws(() => parseOrder({ id: '1', reference: 'NV-1', amount: 1, currency: 'XAF', status: 'complete' }, hosts), Uncertain);
});

test('API en HTTP refusée, coupure réseau signalée comme incertaine', async () => {
  await assert.rejects(createClient({ baseUrl: 'http://boutique.cm/api' }).catalog());
  const coupe = createClient({ baseUrl: 'https://boutique.cm/api', fetchImpl: async () => { throw new TypeError('network'); } });
  await assert.rejects(coupe.order({ id: '1', reference: 'NV-1', token: 't', amount: 1, status: 'pending' }), Uncertain);
});

test('409 et 422 deviennent des refus corrigibles avec le message serveur', async () => {
  const reponse = (status: number, body: object) => async () => new Response(JSON.stringify(body), { status });
  const input = { lines: [], customer: { name: '', phone: '', area: '', landmark: '', email: '' }, country: 'CM' as const,
    currency: 'XAF' as const, zoneId: 'z', operator: 'mtn' as const, expectedAmount: 0, acceptedTerms: true as const };
  const prix = createClient({ baseUrl: 'https://b.cm/api', fetchImpl: reponse(409, { error: 'prix', message: 'Le prix a changé.' }) });
  await assert.rejects(prix.checkout(input, 'cle-00000001'), (e: unknown) => e instanceof CheckoutRejected && e.kind === 'changed' && e.message === 'Le prix a changé.');
  const zone = createClient({ baseUrl: 'https://b.cm/api', fetchImpl: reponse(422, { error: 'quartier', message: 'Quartier non livré.', fields: ['quartier'] }) });
  await assert.rejects(zone.checkout(input, 'cle-00000001'), (e: unknown) => e instanceof CheckoutRejected && e.kind === 'invalid' && (e as CheckoutRejected).fields[0] === 'quartier');
  const panne = createClient({ baseUrl: 'https://b.cm/api', fetchImpl: reponse(502, {}) });
  await assert.rejects(panne.checkout(input, 'cle-00000001'), Uncertain);
  await assert.rejects(panne.checkout(input, 'court'));
});

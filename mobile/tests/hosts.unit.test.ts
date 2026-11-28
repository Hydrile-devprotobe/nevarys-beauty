// Hôtes de paiement approuvés : seules les pages HTTPS des hôtes autorisés s'ouvrent.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { approvedPaymentUrl, parseHosts } from '../src/hosts.ts';

const hosts = ['pay.notchpay.co', 'boutique.recette.nevarys.cm'];

test('seules les pages HTTPS des hôtes approuvés s’ouvrent', () => {
  assert.equal(approvedPaymentUrl('https://pay.notchpay.co/pay_1', hosts), 'https://pay.notchpay.co/pay_1');
  for (const url of [
    'http://pay.notchpay.co/pay_1', 'https://pay.notchpay.co:8443/x', 'https://u:p@pay.notchpay.co/x',
    'https://pay.notchpay.co.evil.cm/x', 'https://evil.cm/?https://pay.notchpay.co', 'javascript:alert(1)', 'pas une url', '', undefined, 42,
  ]) assert.equal(approvedPaymentUrl(url, hosts), undefined, String(url));
});

test('la liste d’hôtes est normalisée', () => {
  assert.deepEqual(parseHosts(' Pay.NotchPay.co , ,boutique.cm '), ['pay.notchpay.co', 'boutique.cm']);
  assert.deepEqual(parseHosts(undefined), []);
});

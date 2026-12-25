// Tests unitaires du client HTTP et de l'API typée (faux fetch, sans serveur).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createApi } from '../src/client.ts';
import { ApiError, createHttp, withQuery } from '../src/http.ts';
import { errorMessage } from '../src/errors.ts';

type Appel = { url: string; init: RequestInit };
function faux(reponses: Record<string, { status: number; body?: unknown }>, appels: Appel[] = []) {
  const impl = (async (url: string, init: RequestInit) => {
    appels.push({ url, init });
    const u = new URL(url);
    const r = reponses[`${init?.method ?? 'GET'} ${u.pathname}`] ?? { status: 404, body: { error: 'not_found' } };
    return { ok: r.status < 400, status: r.status, json: async () => { if (r.body === undefined) throw new Error('vide'); return r.body; } } as Response;
  }) as unknown as typeof fetch;
  return { impl, appels };
}
const en = (appel: Appel) => appel.init.headers as Record<string, string>;
const http = (impl: typeof fetch, token: string | null = 't', extra: Partial<Parameters<typeof createHttp>[0]> = {}) =>
  createHttp({ baseUrl: 'https://beauty.example/', token: () => token, appVersion: '1.2.3', fetchImpl: impl, ...extra });

test('le jeton part en Bearer, jamais dans l’URL, avec la version de l’application', async () => {
  const { impl, appels } = faux({ 'GET /api/loyalty': { status: 200, body: { balance: 10 } } });
  await createApi(http(impl, 'secret')).loyalty();
  assert.equal(appels[0].url, 'https://beauty.example/api/loyalty');
  assert.equal(en(appels[0]).Authorization, 'Bearer secret');
  assert.equal(en(appels[0])['X-App-Version'], '1.2.3');
  assert.ok(!appels[0].url.includes('secret'));
});

test('une route publique n’envoie pas le jeton du compte', async () => {
  const { impl, appels } = faux({ 'GET /api/home': { status: 200, body: {} } });
  await createApi(http(impl, 'secret')).home();
  assert.equal(en(appels[0]).Authorization, undefined);
});

test('suivi d’une commande : le jeton de commande remplace celui du compte', async () => {
  const { impl, appels } = faux({ 'GET /api/checkouts/abc': { status: 200, body: { id: 'abc' } } });
  await createApi(http(impl, 'compte')).trackOrder('abc', 'jeton-commande');
  assert.equal(en(appels[0]).Authorization, 'Bearer jeton-commande');
});

test('401 : erreur reconnaissable et rappel de déconnexion seulement si un jeton était envoyé', async () => {
  let rappels = 0;
  const { impl } = faux({ 'GET /api/loyalty': { status: 401, body: { error: 'unauthorized' } }, 'GET /api/home': { status: 401, body: { error: 'unauthorized' } } });
  const avec = createApi(http(impl, 't', { onUnauthorized: () => { rappels++; } }));
  await assert.rejects(avec.loyalty(), (e: unknown) => e instanceof ApiError && e.unauthorized && e.code === 'unauthorized');
  assert.equal(rappels, 1);
  await assert.rejects(avec.home());
  assert.equal(rappels, 1, 'une route anonyme ne déconnecte jamais');
});

test('refus métier : code, message, champs et détails du serveur conservés', async () => {
  const { impl } = faux({ 'POST /api/account/addresses': { status: 422, body: { error: 'invalid_address', fields: ['phone', 'area'], details: { phone: 'invalid', area: 'not_served' } } } });
  await assert.rejects(createApi(http(impl)).addAddress({ label: 'x', fullName: 'x', phone: '1', zoneId: 'z', area: 'a' }), (e: unknown) =>
    e instanceof ApiError && e.status === 422 && e.fields.join() === 'phone,area' && e.details.area === 'not_served');
});

test('coupure réseau : erreur hors connexion distincte d’une erreur serveur', async () => {
  const impl = (async () => { throw new TypeError('Network request failed'); }) as unknown as typeof fetch;
  await assert.rejects(createApi(http(impl)).home(), (e: unknown) => e instanceof ApiError && e.offline && e.unreachable && e.code === 'offline');
});

test('204 sans corps et corps illisible', async () => {
  const { impl } = faux({ 'POST /api/notifications': { status: 204 }, 'GET /api/referral': { status: 500 }, 'GET /api/faq': { status: 200 } });
  const api = createApi(http(impl));
  assert.equal(await api.markNotificationsRead(), undefined);
  await assert.rejects(api.referral(), (e: unknown) => e instanceof ApiError && e.status === 500 && e.code === 'error');
});

test('une racine non sécurisée est refusée sans appel réseau', async () => {
  const { impl, appels } = faux({});
  await assert.rejects(createApi(createHttp({ baseUrl: 'http://boutique.example', fetchImpl: impl })).home(), (e: unknown) => e instanceof ApiError && e.code === 'insecure_base');
  assert.equal(appels.length, 0);
});

test('la racine accepte une adresse terminée par /api et reconstruit les routes', async () => {
  const { impl, appels } = faux({ 'GET /api/products': { status: 200, body: { items: [] } } });
  await createApi(createHttp({ baseUrl: 'https://beauty.example/api/', fetchImpl: impl })).products({ q: 'rose', inStock: true, sort: 'prix-asc', page: 2 });
  assert.equal(appels[0].url, 'https://beauty.example/api/products?q=rose&inStock=1&sort=prix-asc&page=2');
});

test('withQuery ignore les valeurs vides et encode', () => {
  assert.equal(withQuery('/p', { q: 'a b&c', x: undefined, y: '', z: false, n: 0 }), '/p?q=a%20b%26c&n=0');
  assert.equal(withQuery('/p'), '/p');
});

test('paiement : clé d’idempotence en en-tête et corps typé', async () => {
  const { impl, appels } = faux({ 'POST /api/checkouts': { status: 201, body: { id: '1', reference: 'R', token: 't', status: 'pending', amount: 1, currency: 'XAF' } } });
  const r = await createApi(http(impl)).checkout({ lines: [{ sku: 'A', quantity: 1, expectedUnitAmount: 10 }], customer: { name: 'n', phone: '+237699000000', area: 'a', landmark: '', email: 'e@e.cm' },
    country: 'CM', currency: 'XAF', zoneId: 'z', operator: 'mtn', expectedAmount: 10, acceptedTerms: true, promoCode: 'DIX' }, 'cle-12345678');
  assert.equal(r.reference, 'R');
  assert.equal(en(appels[0])['Idempotency-Key'], 'cle-12345678');
  assert.equal(JSON.parse(String(appels[0].init.body)).promoCode, 'DIX');
});

test('achat de carte cadeau : clé d’idempotence en en-tête', async () => {
  const { impl, appels } = faux({ 'POST /api/gift-cards/purchase': { status: 201, body: { id: '1', reference: 'R' } } });
  await createApi(http(impl)).buyGiftCard({ amount: 10000, operator: 'mtn', phone: '+237699000000' }, 'cle-carte-12345678');
  assert.equal(en(appels[0])['Idempotency-Key'], 'cle-carte-12345678');
  assert.deepEqual(JSON.parse(String(appels[0].init.body)), { amount: 10000, operator: 'mtn', phone: '+237699000000', acceptedTerms: true });
});

test('les actions de compte sérialisent exactement ce que le serveur attend', async () => {
  const { impl, appels } = faux({
    'POST /api/account/register': { status: 202, body: { status: 'verification_required', email: 'a@b.cm' } },
    'POST /api/account/password': { status: 200, body: { token: 'n' } },
    'POST /api/loyalty/redeem': { status: 201, body: { code: 'ABC', value: 2000, expiresAt: null } },
  });
  const api = createApi(http(impl));
  await api.register({ email: 'a@b.cm', password: 'x'.repeat(12), acceptedTerms: true });
  await api.changePassword('ancien', 'nouveau');
  await api.redeemReward(7);
  assert.equal(JSON.parse(String(appels[1].init.body)).new, 'nouveau');
  assert.deepEqual(JSON.parse(String(appels[2].init.body)), { rewardId: 7 });
  assert.equal(en(appels[0]).Authorization, undefined, 'inscription anonyme');
});

test('429 et 503 de la limitation : code et message du serveur, jamais « hors ligne » (E02-A V02, COR-11)', async () => {
  const { impl } = faux({
    'POST /api/cart/quote': { status: 429, body: { error: 'rate_limited', retryAfter: 120, message: 'Trop de demandes. Réessayez dans 2 minute(s).' } },
    'POST /api/checkouts': { status: 503, body: { error: 'limit_unavailable', retryAfter: 30, message: 'Service momentanément indisponible. Réessayez dans quelques instants.' } },
  });
  const h = http(impl);
  const quota = await h.post('/cart/quote', {}).then(() => null, (e: unknown) => e as ApiError);
  assert.ok(quota instanceof ApiError);
  assert.equal(quota.status, 429);
  assert.equal(quota.code, 'rate_limited');
  assert.equal(quota.unreachable, false);
  assert.equal(errorMessage(quota), 'Trop de demandes. Réessayez dans 2 minute(s).');
  const panne = await h.post('/checkouts', {}).then(() => null, (e: unknown) => e as ApiError);
  assert.ok(panne instanceof ApiError);
  assert.equal(panne.status, 503);
  assert.equal(panne.unreachable, false, 'un 503 de protection n’est pas une coupure réseau');
  assert.equal(errorMessage(panne), 'Service momentanément indisponible. Réessayez dans quelques instants.');
});

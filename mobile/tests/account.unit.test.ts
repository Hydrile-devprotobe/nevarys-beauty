import assert from 'node:assert/strict';
import test from 'node:test';
import { AccountError, createAccountClient } from '../src/account.ts';

function faux(reponses: Record<string, { status: number; body?: unknown }>, appels: { url: string; init: RequestInit }[] = []) {
  const impl = (async (url: string, init: RequestInit) => {
    appels.push({ url, init });
    const r = reponses[`${init?.method ?? 'GET'} ${new URL(url).pathname}`] ?? { status: 404, body: { error: 'not_found' } };
    return { ok: r.status < 400, status: r.status, json: async () => { if (r.body === undefined) throw new Error('vide'); return r.body; } } as Response;
  }) as unknown as typeof fetch;
  return { impl, appels };
}

test('le jeton est envoyé en Bearer, jamais dans l’URL', async () => {
  const { impl, appels } = faux({ 'GET /api/loyalty': { status: 200, body: { balance: 10 } } });
  const api = createAccountClient('https://beauty.example/', () => 'secret', impl);
  await api.loyalty();
  assert.equal(appels[0].url, 'https://beauty.example/api/loyalty');
  assert.equal((appels[0].init.headers as Record<string, string>).Authorization, 'Bearer secret');
  assert.ok(!appels[0].url.includes('secret'));
});

test('sans jeton aucun en-tête Authorization n’est envoyé', async () => {
  const { impl, appels } = faux({ 'GET /api/content/faq': { status: 200, body: { items: [] } } });
  await createAccountClient('https://x', () => null, impl).faq();
  assert.equal((appels[0].init.headers as Record<string, string>).Authorization, undefined);
});

test('401 devient une erreur reconnaissable (reconnexion)', async () => {
  const { impl } = faux({ 'GET /api/loyalty': { status: 401, body: { error: 'unauthorized' } } });
  await assert.rejects(createAccountClient('https://x', () => 't', impl).loyalty(), (e: unknown) => e instanceof AccountError && e.unauthorized && e.code === 'unauthorized');
});

test('refus métier : code et message du serveur conservés', async () => {
  const { impl } = faux({ 'POST /api/loyalty/redeem': { status: 409, body: { error: 'refused', message: 'Solde de points insuffisant.' } } });
  await assert.rejects(createAccountClient('https://x', () => 't', impl).redeemPoints(5000), (e: unknown) => e instanceof AccountError && e.status === 409 && e.message === 'Solde de points insuffisant.');
});

test('204 sans corps et corps illisible ne plantent pas', async () => {
  const { impl } = faux({ 'POST /api/notifications': { status: 204 }, 'GET /api/referral': { status: 500 } });
  const api = createAccountClient('https://x', () => 't', impl);
  assert.equal(await api.markNotificationsRead(), undefined);
  await assert.rejects(api.referral(), (e: unknown) => e instanceof AccountError && e.status === 500 && e.code === 'error');
});

test('le corps d’un échange est typé et sérialisé', async () => {
  const { impl, appels } = faux({ 'POST /api/loyalty/redeem': { status: 201, body: { code: 'ABC', value: 2000, expiresAt: null } } });
  const r = await createAccountClient('https://x', () => 't', impl).redeemReward(7);
  assert.equal(r.value, 2000);
  assert.deepEqual(JSON.parse(String(appels[0].init.body)), { rewardId: 7 });
});

// E02-J : états d'erreur (401, 403, 429, 503, réseau coupé), session refusée, clavier.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createApi } from '../src/client.ts';
import { defilementUtile, recouvrement } from '../src/clavier.ts';
import { etatErreur } from '../src/errors.ts';
import { ApiError, createHttp } from '../src/http.ts';

const reponse = (status: number, body: unknown, entetes: Record<string, string> = {}) => new Response(body === null ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...entetes } });
function client(f: typeof fetch) {
  let refus = 0;
  const http = createHttp({ baseUrl: 'https://beauty.example', token: () => 'jeton-fictif', appVersion: '1.0.0', onUnauthorized: () => { refus++; }, fetchImpl: f });
  return { api: createApi(http), refus: () => refus };
}
const erreurDe = async (p: Promise<unknown>) => { try { await p; } catch (e) { return e as ApiError; } throw new Error('une erreur était attendue'); };

test('401 : session signalée une fois, écran « Session expirée » avec reconnexion', async () => {
  const c = client(async () => reponse(401, { error: { code: 'unauthorized' } }));
  const etat = etatErreur(await erreurDe(c.api.orders()));
  assert.equal(c.refus(), 1);
  assert.equal(etat.titre, 'Session expirée');
  assert.equal(etat.action, 'connexion');
});
test('401 sur le justificatif PDF : la session est signalée comme partout ailleurs', async () => {
  const c = client(async () => reponse(401, { error: { code: 'unauthorized' } }));
  const e = await erreurDe(c.api.receipt('NV-1'));
  assert.equal(e.status, 401);
  assert.equal(c.refus(), 1);
});
test('403 : accès refusé, sans bouton qui ne servirait à rien', async () => {
  const c = client(async () => reponse(403, { error: { code: 'forbidden' } }));
  const etat = etatErreur(await erreurDe(c.api.order('NV-1')));
  assert.equal(etat.titre, 'Accès refusé');
  assert.equal(etat.action, null);
  assert.equal(c.refus(), 0);
});
test('429 : le délai annoncé est celui du serveur, borné', async () => {
  const essai = async (retry?: string) => etatErreur(await erreurDe(client(async () => reponse(429, { error: { code: 'too_many_attempts' } }, retry ? { 'Retry-After': retry } : {})).api.orders()));
  assert.match((await essai('45')).texte, /45 secondes/);
  assert.match((await essai('120')).texte, /2 minutes/);
  assert.match((await essai()).texte, /quelques minutes/);
  assert.match((await essai('abc')).texte, /quelques minutes/);
  assert.match((await essai('999999')).texte, /60 minutes/);
});
test('503 : service indisponible, réessai proposé, jamais présenté comme une coupure réseau', async () => {
  const etat = etatErreur(await erreurDe(client(async () => reponse(503, { error: { code: 'limit_unavailable' } }, { 'Retry-After': '30' })).api.home()));
  assert.equal(etat.titre, 'Service indisponible');
  assert.match(etat.texte, /30 secondes/);
  assert.equal(etat.action, 'reessayer');
});
test('réseau coupé : hors ligne, sac conservé, réessai', async () => {
  const etat = etatErreur(await erreurDe(client(async () => { throw new TypeError('Network request failed'); }).api.home()));
  assert.equal(etat.titre, 'Connexion interrompue');
  assert.match(etat.texte, /sac est conservé/);
  assert.equal(etat.action, 'reessayer');
});
test('aucun code technique dans les textes d’erreur', () => {
  for (const [s, c] of [[401, 'unauthorized'], [403, 'x_y'], [404, 'not_found'], [429, 'z'], [500, 'boom_trace'], [503, 'limit_unavailable'], [422, 'inconnu_code']] as const) {
    const e = etatErreur(new ApiError(s, c));
    assert.ok(!/_|undefined|null|\d{3}\b/.test(`${e.titre} ${e.texte}`), `${s} ${c} : ${e.texte}`);
  }
});
test('clavier : seule la partie réellement recouverte est libérée, le champ remonte juste ce qu’il faut', () => {
  assert.equal(recouvrement(800, 500), 300);
  assert.equal(recouvrement(480, 500), 0);
  assert.equal(recouvrement(Number.NaN, 500), 0);
  assert.equal(defilementUtile({ haut: 100, bas: 150 }, { haut: 0, limite: 500 }), 0);
  assert.equal(defilementUtile({ haut: 480, bas: 540 }, { haut: 0, limite: 500 }), 56);
  assert.equal(defilementUtile({ haut: 100, bas: 900 }, { haut: 0, limite: 500 }), 84, 'le libellé reste visible');
});

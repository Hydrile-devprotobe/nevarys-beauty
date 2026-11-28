// Recette du client mobile contre le serveur NÉVARYS (prestataire simulé) : le MÊME client typé que l'application
// (src/client.ts, src/http.ts) appelle les routes réelles. Un adaptateur fetch joue le rôle de Caddy (HTTPS → serveur
// local), car l'application refuse toute API en HTTP.
//
//   NEVARYS_BEAUTY_URL=https://beauty.localhost uv run python manage.py runserver 127.0.0.1:8000
//   cd mobile && npm run test:recette
// Contre l'image de production (CI) : NEVARYS_RECETTE_API=https://<hôte BEAUTY>/api
//   NEVARYS_RECETTE_MANAGE="docker exec web python manage.py" npm run test:recette
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { request as httpRequest } from 'node:http';
import { test } from 'node:test';
import { createApi } from '../src/client.ts';
import { ApiError, createHttp } from '../src/http.ts';
import type { CheckoutRequest, OrderRef } from '../src/types.ts';

const API = process.env.NEVARYS_RECETTE_API ?? 'https://beauty.localhost/api';
const ORIGINE = new URL(process.env.NEVARYS_RECETTE_ORIGINE ?? 'http://127.0.0.1:8000');
const HOTE = new URL(API).host;
const RACINE = new URL('../..', import.meta.url).pathname;

/** Caddy de test : https://<hôte BEAUTY>/… → serveur local, en-tête Host conservé. */
async function versServeur(url: string | URL | Request, init: RequestInit = {}): Promise<Response> {
  const cible = new URL(String(url));
  const corps = typeof init.body === 'string' ? init.body : undefined;
  return new Promise((resolve, reject) => {
    const req = httpRequest({
      host: ORIGINE.hostname, port: ORIGINE.port, path: cible.pathname + cible.search, method: init.method ?? 'GET',
      headers: {
        ...(init.headers as Record<string, string>), Host: HOTE, 'X-Forwarded-Proto': 'https',
        ...(corps ? { 'Content-Length': String(Buffer.byteLength(corps)) } : {}),
      },
    }, res => {
      const morceaux: Buffer[] = [];
      res.on('data', m => morceaux.push(m));
      res.on('end', () => resolve(new Response(Buffer.concat(morceaux), { status: res.statusCode ?? 500 })));
    });
    req.on('error', reject);
    if (corps) req.write(corps);
    req.end();
  });
}

const http = createHttp({ baseUrl: API, fetchImpl: versServeur, appVersion: '1.0.0' });
const api = createApi(http);

// Commande d'administration du serveur visé : « uv run python manage.py » en local,
// « docker exec web python manage.py » contre l'image de production (CI).
const MANAGE = (process.env.NEVARYS_RECETTE_MANAGE ?? 'uv run python manage.py').split(' ');
function manage(...args: string[]) {
  return execFileSync(MANAGE[0], [...MANAGE.slice(1), ...args], { cwd: RACINE, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
}
function shell(code: string) {
  return manage('shell', '-c', code).trim().split('\n').pop() ?? '';
}

/** Fixe le disponible d'un SKU de démonstration (mouvement de stock motivé, comme dans WORKSHOP). */
function disponible(sku: string, cible: number) {
  shell(`from catalog.models import Variante; from inventory.services import ajuster; from inventory.models import TypeMouvement
v = Variante.objects.get(sku="${sku}"); d = ${cible} - v.disponible
d and ajuster(v.pk, d, TypeMouvement.CORRECTION, "Recette mobile", auteur_libelle="recette mobile")
print(Variante.objects.get(sku="${sku}").disponible)`);
}
function commandeServeur(reference: string) {
  return JSON.parse(shell(`import json; from orders.models import Commande
c = Commande.objects.get(reference="${reference}")
print(json.dumps({"canal": c.canal, "paiement": c.statut_paiement, "logistique": c.statut_logistique,
  "nb": Commande.objects.filter(cle_idempotence=c.cle_idempotence).count()}))`));
}
function prestataire(order: OrderRef, statut: string) {
  manage('nevarys_simuler_paiement', `${order.reference}-P1`, statut, '--sans-notification');
}

let n = 0;
const cle = () => `recette-mobile-${Date.now()}-${++n}`;

function panier(sku: string, montant: number, options: { phone?: string; area?: string; quantite?: number; operator?: 'mtn' | 'orange' } = {}): CheckoutRequest {
  const quantite = options.quantite ?? 1;
  return {
    country: 'CM', currency: 'XAF', zoneId: 'douala-pilote', operator: options.operator ?? 'mtn', acceptedTerms: true,
    expectedAmount: montant * quantite + 1500,
    customer: { name: 'Client Recette App', phone: options.phone ?? '699000000', area: options.area ?? 'Akwa', landmark: '', email: 'recette@example.com' },
    lines: [{ sku, quantity: quantite, expectedUnitAmount: montant }],
  };
}
const refus = (status: number, code?: string) => (e: unknown) => e instanceof ApiError && e.status === status && (!code || e.code === code);

test('catalogue commun : zones, quartiers, délais, accueil et liste paginée', async () => {
  const zones = await api.zones();
  assert.equal(zones.currency, 'XAF');
  const douala = zones.zones.find(z => z.id === 'douala-pilote');
  assert.ok(douala && douala.areas.includes('Akwa') && douala.delay);
  const liste = await api.products({ q: 'éclat' });
  assert.ok(liste.items.some(p => p.priceFrom === 14500), 'ECLAT-30 à 14 500 FCFA, prix entier');
  assert.ok((await api.home()).categories.length > 0);
  assert.equal((await api.config()).apiVersion, 1);
});

test('achat MTN confirmé : idempotence, jeton limité, statut serveur, même règle de stock que le web', async () => {
  disponible('ECLAT-30', 3);
  const entree = panier('ECLAT-30', 14500);
  const k = cle();
  const order = await api.checkout(entree, k);
  assert.equal(order.status, 'pending');
  assert.ok(order.paymentUrl?.startsWith(`https://${HOTE.split(':')[0]}/paiement-simule/`), 'page du prestataire sur un hôte approuvé');
  const rejeu = await api.checkout(entree, k); // double appui ou réponse perdue
  assert.deepEqual([rejeu.id, rejeu.token], [order.id, order.token]);
  await assert.rejects(api.checkout(panier('ECLAT-30', 14500, { quantite: 2 }), k), refus(422, 'idempotency_key_reused'));
  await assert.rejects(api.trackOrder(order.id, 'jeton-invente'), refus(404));
  prestataire(order, 'complete'); // paiement sans notification : le GET relit le prestataire
  const payee = await api.trackOrder(order.id, order.token);
  assert.deepEqual([payee.status, payee.fulfillment, payee.paymentUrl], ['paid', 'preparing', undefined]);
  assert.deepEqual(commandeServeur(order.reference), { canal: 'app', paiement: 'paye', logistique: 'a_preparer', nb: 1 });
});

test('devis serveur : total identique à la commande créée ensuite', async () => {
  disponible('ECLAT-30', 3);
  const devis = await api.quote({ lines: [{ sku: 'ECLAT-30', quantity: 1 }], zoneId: 'douala-pilote' });
  assert.equal(devis.blocking, false);
  const order = await api.checkout({ ...panier('ECLAT-30', 14500), expectedAmount: devis.total }, cle());
  assert.equal(order.amount, devis.total);
});

test('refus Orange Money : réservation libérée', async () => {
  disponible('ECLAT-30', 1);
  const order = await api.checkout(panier('ECLAT-30', 14500, { operator: 'orange' }), cle());
  const stock = async () => (await api.quote({ lines: [{ sku: 'ECLAT-30', quantity: 1 }] })).lines[0].available;
  assert.equal(await stock(), false, 'dernier article réservé pendant le paiement');
  prestataire(order, 'failed');
  assert.equal((await api.trackOrder(order.id, order.token)).status, 'failed');
  assert.equal(await stock(), true, 'réservation libérée après le refus');
});

test('rupture, prix modifié, quartier non livré, conditions : refus sans opération financière', async () => {
  disponible('ECLAT-30', 1);
  await assert.rejects(api.checkout(panier('ECLAT-30', 14500, { quantite: 2 }), cle()), refus(409));
  await assert.rejects(api.checkout(panier('ECLAT-30', 13000), cle()), refus(409, 'prix'));
  await assert.rejects(api.checkout(panier('ECLAT-30', 14500, { area: 'Kribi' }), cle()), refus(422));
  await assert.rejects(api.checkout({ ...panier('ECLAT-30', 14500), acceptedTerms: false as unknown as true }, cle()),
    (e: unknown) => e instanceof ApiError && e.status === 422 && e.fields.includes('acceptedTerms'));
});

test('interruption réseau après l’envoi : rejeu avec la même clé, une seule commande', async () => {
  disponible('ECLAT-30', 2);
  let coupures = 1;
  const instable = createApi(createHttp({
    baseUrl: API,
    fetchImpl: async (url, init) => {
      const reponse = await versServeur(url, init); // le serveur a bien traité la requête…
      if (coupures-- > 0) throw new TypeError('Network request failed'); // …mais la réponse est perdue
      return reponse;
    },
  }));
  const entree = panier('ECLAT-30', 14500);
  const k = cle();
  await assert.rejects(instable.checkout(entree, k), (e: unknown) => e instanceof ApiError && e.offline);
  const order = await instable.checkout(entree, k); // tentative persistée, rejouée au retour du réseau
  assert.equal(commandeServeur(order.reference).nb, 1);
});

test('redémarrage en cours de paiement : le suivi est restauré avec le jeton conservé', async () => {
  disponible('ECLAT-30', 2);
  const order = await api.checkout(panier('ECLAT-30', 14500, { phone: '699000003' }), cle());
  assert.equal(order.status, 'pending');
  const sauvegarde = JSON.parse(JSON.stringify(order)) as OrderRef; // ce que garde le magasin sécurisé
  prestataire(order, 'complete');
  const apresRedemarrage = createApi(createHttp({ baseUrl: API, fetchImpl: versServeur }));
  assert.equal((await apresRedemarrage.trackOrder(sauvegarde.id, sauvegarde.token)).status, 'paid');
});

test('routes du compte : refus sans jeton, jamais d’accès à un autre client', async () => {
  for (const appel of [() => api.profile(), () => api.orders(), () => api.loyalty(), () => api.subscriptions(), () => api.conversations()]) {
    await assert.rejects(appel(), refus(401));
  }
  await assert.rejects(api.login('inconnu@example.com', 'mauvais-mot-de-passe'), refus(401, 'invalid_credentials'));
});

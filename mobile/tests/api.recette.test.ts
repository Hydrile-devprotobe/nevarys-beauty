// Recette du client mobile contre le serveur NÉVARYS (prestataire simulé).
// Le même code que l'application (src/api.ts) appelle GET /catalog, POST /checkouts
// et GET /checkouts/{id}. Un adaptateur fetch joue le rôle de Caddy (HTTPS → serveur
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
import { CheckoutRejected, createClient, type CheckoutInput, type Order, Uncertain } from '../src/api.ts';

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

const client = createClient({ baseUrl: API, paymentHosts: [HOTE.split(':')[0], 'pay.notchpay.co'], fetchImpl: versServeur });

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

function prestataire(order: Order, statut: string) {
  manage('nevarys_simuler_paiement', `${order.reference}-P1`, statut, '--sans-notification');
}

let n = 0;
function cle() { n += 1; return `recette-mobile-${Date.now()}-${n}`; }

function panier(sku: string, montant: number, options: Partial<CheckoutInput['customer']> & { quantite?: number; operator?: 'mtn' | 'orange' } = {}): CheckoutInput {
  const quantite = options.quantite ?? 1;
  return {
    country: 'CM', currency: 'XAF', zoneId: 'douala-pilote', operator: options.operator ?? 'mtn', acceptedTerms: true,
    expectedAmount: montant * quantite + 1500,
    customer: { name: 'Client Recette App', phone: options.phone ?? '699000000', area: options.area ?? 'Akwa', landmark: '', email: 'recette@example.com' },
    lines: [{ sku, quantity: quantite, expectedUnitAmount: montant }],
  };
}

test('catalogue commun : prix XAF entiers, zones, quartiers et délais', async () => {
  const catalog = await client.catalog();
  const eclat = catalog.products.find(p => p.variants.some(v => v.sku === 'ECLAT-30'));
  assert.ok(eclat, 'ECLAT-30 publié (nevarys_seed_demo)');
  assert.equal(eclat.demo, true);
  const douala = catalog.zones.find(z => z.id === 'douala-pilote');
  assert.ok(douala && douala.areas.includes('Akwa') && douala.delay);
  const ambre = catalog.products.find(p => p.id === 'ambre-de-nuit');
  assert.ok(ambre?.zoneIds?.length, 'parfum limité aux zones autorisées');
});

test('achat MTN confirmé : idempotence, jeton limité, statut serveur, même règle de stock que le web', async () => {
  disponible('ECLAT-30', 3);
  const entree = panier('ECLAT-30', 14500);
  const k = cle();
  const order = await client.checkout(entree, k);
  assert.equal(order.status, 'pending');
  assert.ok(order.paymentUrl?.startsWith(`https://${HOTE.split(':')[0]}/paiement-simule/`), 'page du prestataire sur un hôte approuvé');
  const rejeu = await client.checkout(entree, k); // double appui ou réponse perdue
  assert.deepEqual([rejeu.id, rejeu.token], [order.id, order.token]);
  await assert.rejects(client.checkout(panier('ECLAT-30', 14500, { quantite: 2 }), k), CheckoutRejected); // même clé, autres données
  await assert.rejects(client.order({ ...order, token: 'jeton-invente' }), /introuvable/);
  const reserve = (await client.catalog()).products.flatMap(p => p.variants).find(v => v.sku === 'ECLAT-30');
  assert.equal(reserve?.available, true);
  prestataire(order, 'complete'); // paiement sans notification : le GET relit le prestataire
  const payee = await client.order(order);
  assert.deepEqual([payee.status, payee.fulfillment, payee.paymentUrl], ['paid', 'preparing', undefined]);
  assert.deepEqual([payee.delivery?.zone, payee.delivery?.area, payee.delivery?.fee], ['Douala', 'Akwa', 1500]);
  assert.deepEqual(commandeServeur(order.reference), { canal: 'app', paiement: 'paye', logistique: 'a_preparer', nb: 1 });
});

test('refus Orange Money : réservation libérée', async () => {
  disponible('ECLAT-30', 1);
  const order = await client.checkout(panier('ECLAT-30', 14500, { operator: 'orange' }), cle());
  let eclat = (await client.catalog()).products.flatMap(p => p.variants).find(v => v.sku === 'ECLAT-30');
  assert.equal(eclat?.available, false, 'dernier article réservé pendant le paiement');
  prestataire(order, 'failed');
  assert.equal((await client.order(order)).status, 'failed');
  eclat = (await client.catalog()).products.flatMap(p => p.variants).find(v => v.sku === 'ECLAT-30');
  assert.equal(eclat?.available, true, 'réservation libérée après le refus');
});

test('rupture et modification de prix : refus sans opération financière', async () => {
  disponible('ECLAT-30', 1);
  await assert.rejects(client.checkout(panier('ECLAT-30', 14500, { quantite: 2 }), cle()),
    (e: unknown) => e instanceof CheckoutRejected && e.kind === 'changed');
  await assert.rejects(client.checkout(panier('ECLAT-30', 13000), cle()),
    (e: unknown) => e instanceof CheckoutRejected && e.kind === 'changed' && /prix/i.test(e.message));
  await assert.rejects(client.checkout(panier('ECLAT-30', 14500, { area: 'Kribi' }), cle()),
    (e: unknown) => e instanceof CheckoutRejected && e.kind === 'invalid');
  await assert.rejects(client.checkout({ ...panier('ECLAT-30', 14500), acceptedTerms: false as unknown as true }, cle()),
    (e: unknown) => e instanceof CheckoutRejected && e.fields.includes('acceptedTerms'));
});

test('interruption réseau après l’envoi : rejeu avec la même clé, une seule commande', async () => {
  disponible('ECLAT-30', 2);
  let coupures = 1;
  const instable = createClient({
    baseUrl: API, paymentHosts: [HOTE.split(':')[0]],
    fetchImpl: async (url, init) => {
      const reponse = await versServeur(url, init); // le serveur a bien traité la requête…
      if (coupures-- > 0) throw new TypeError('Network request failed'); // …mais la réponse est perdue
      return reponse;
    },
  });
  const entree = panier('ECLAT-30', 14500);
  const k = cle();
  await assert.rejects(instable.checkout(entree, k), Uncertain);
  const order = await instable.checkout(entree, k); // tentative persistée, rejouée au retour du réseau
  assert.equal(commandeServeur(order.reference).nb, 1);
});

test('redémarrage en cours de paiement et délai dépassé chez le prestataire', async () => {
  disponible('ECLAT-30', 2);
  const order = await client.checkout(panier('ECLAT-30', 14500, { phone: '699000003' }), cle()); // délai dépassé simulé
  assert.equal(order.status, 'pending');
  const sauvegarde = JSON.parse(JSON.stringify(order)) as Order; // ce que garde le magasin sécurisé
  prestataire(order, 'complete');
  const apresRedemarrage = createClient({ baseUrl: API, paymentHosts: [HOTE.split(':')[0]], fetchImpl: versServeur });
  assert.equal((await apresRedemarrage.order(sauvegarde)).status, 'paid');
});

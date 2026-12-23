// E02-B — passkeys WORKSHOP dans un vrai Chromium, avec un authentificateur virtuel (protocole DevTools).
// Serveur local, base jetable, comptes fictifs. Éprouve le JavaScript, la CSP, les cookies et le serveur ensemble.
const { chromium } = require("playwright");
const { createHmac } = require("crypto");
const fs = require("fs");

const BASE = process.env.WBASE;
const MDP = process.env.MDP;
const SORTIE = process.env.SORTIE;
let echecs = 0;
const verif = (libelle, ok, detail = "") => {
  if (!ok) echecs += 1;
  console.log(`${ok ? "OK   " : "ÉCHEC"} ${libelle}${ok ? "" : ` — ${detail}`}`);
};

const totp = (secret) => {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secret.replace(/\s/g, "")].map((c) => alphabet.indexOf(c).toString(2).padStart(5, "0")).join("");
  const cle = Buffer.from(bits.match(/.{8}/g).map((o) => parseInt(o, 2)));
  const compteur = Buffer.alloc(8);
  compteur.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const h = createHmac("sha1", cle).update(compteur).digest();
  return String((h.readUInt32BE(h[19] & 15) & 0x7fffffff) % 1e6).padStart(6, "0");
};

(async () => {
  const navigateur = await chromium.launch();
  const consoles = [];
  const ouvrir = async (largeur = 1280) => {
    const contexte = await navigateur.newContext({ viewport: { width: largeur, height: 900 }, locale: "fr-FR",
      reducedMotion: "reduce" });
    const page = await contexte.newPage();
    page.on("console", (m) => m.type() === "error" && consoles.push(m.text()));
    page.on("pageerror", (e) => consoles.push(String(e)));
    const cdp = await contexte.newCDPSession(page);
    await cdp.send("WebAuthn.enable");
    const { authenticatorId } = await cdp.send("WebAuthn.addVirtualAuthenticator", {
      options: { protocol: "ctap2", transport: "internal", hasResidentKey: true, hasUserVerification: true,
        isUserVerified: true, automaticPresenceSimulation: true },
    });
    return { contexte, page, cdp, authenticatorId };
  };
  const connexion = async (page, email) => {
    await page.goto(`${BASE}/comptes/connexion/`);
    await page.fill("input[name=username]", email);
    await page.fill("input[name=password]", MDP);
    await Promise.all([page.waitForNavigation(), page.click("main form button[type=submit]")]);
  };
  const chemin = (page) => new URL(page.url()).pathname;
  const capture = async (page, nom) => {
    if (!SORTIE) return;
    fs.mkdirSync(SORTIE, { recursive: true });
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(700); // fin de la transition de page
    await page.screenshot({ path: `${SORTIE}/${nom}.png`, fullPage: true });
  };
  const debordement = (page) => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);

  // 1. Premier accès de la Direction : TOTP puis passkey obligatoire.
  const a = await ouvrir();
  const email = "passkey-direction@example.com";
  await connexion(a.page, email);
  verif("premier accès : enrôlement TOTP", chemin(a.page) === "/comptes/enrolement/", a.page.url());
  const secret = await a.page.textContent(".secret-mfa");
  await capture(a.page, "reference_enrolement_totp_1280"); // page antérieure à E02-B, pour comparaison
  await a.page.fill("input[name=jeton]", totp(secret));
  await Promise.all([a.page.waitForNavigation(), a.page.click("main form button[type=submit]")]);
  const codes = await a.page.locator(".codes-secours li").allTextContents();
  verif("codes de secours remis", codes.length === 10, String(codes.length));
  await a.page.goto(`${BASE}/commandes/`);
  verif("WORKSHOP fermé tant que la passkey manque", chemin(a.page) === "/comptes/passkeys/", a.page.url());
  await capture(a.page, "passkey_enrolement_1280");
  await a.page.fill("#passkey-nom", "Ordinateur du bureau");
  await Promise.all([a.page.waitForNavigation(), a.page.click("form[data-passkey] button[type=submit]")]);
  verif("passkey enregistrée", (await a.page.textContent("main")).includes("Ordinateur du bureau"));
  await capture(a.page, "passkey_liste_1280");
  verif("WORKSHOP ouvert", (await a.page.goto(`${BASE}/commandes/`)).status() === 200 && chemin(a.page) === "/commandes/");

  // 2. Reconnexion par passkey, puis refus de la vérification de l'utilisateur.
  await a.contexte.clearCookies();
  await connexion(a.page, email);
  verif("reconnexion : passkey demandée", chemin(a.page) === "/comptes/verification/", a.page.url());
  await a.cdp.send("WebAuthn.setUserVerified", { authenticatorId: a.authenticatorId, isUserVerified: false });
  await a.page.click("form[data-passkey] button[type=submit]");
  await a.page.waitForFunction(() => /annulée|refusée/.test(document.querySelector("[data-passkey-etat]").textContent));
  verif("empreinte non reconnue : refus expliqué, page conservée", chemin(a.page) === "/comptes/verification/");
  await a.cdp.send("WebAuthn.setUserVerified", { authenticatorId: a.authenticatorId, isUserVerified: true });
  await Promise.all([a.page.waitForNavigation(), a.page.click("form[data-passkey] button[type=submit]")]);
  verif("connexion par passkey", chemin(a.page) === "/", a.page.url());

  // 3. Appareil perdu : le code TOTP seul est refusé, un code de secours ne mène qu'à l'enrôlement.
  const b = await ouvrir(375);
  await connexion(b.page, email);
  await capture(b.page, "passkey_verification_375");
  verif("375 px : aucun débordement", (await debordement(b.page)) <= 0, String(await debordement(b.page)));
  const code = "form:not([data-passkey]):has(input[name=jeton])";
  await b.page.fill("input[name=jeton]", codes[0]);
  await Promise.all([b.page.waitForNavigation(), b.page.click(`${code} button`)]);
  await b.page.goto(`${BASE}/commandes/`);
  verif("code de secours : seulement l'enrôlement", chemin(b.page) === "/comptes/passkeys/", b.page.url());
  await Promise.all([b.page.waitForNavigation(), b.page.click("form[data-passkey] button[type=submit]")]);
  await b.page.goto(`${BASE}/commandes/`);
  verif("nouvelle passkey : accès rétabli", chemin(b.page) === "/commandes/", b.page.url());
  await b.page.goto(`${BASE}/comptes/passkeys/`);
  await capture(b.page, "passkey_liste_375");
  await Promise.all([b.page.waitForNavigation(), b.page.locator("li form button").first().click()]);
  verif("passkey perdue révoquée", (await b.page.locator("main li form").count()) === 1);
  await a.page.goto(`${BASE}/commandes/`);
  verif("session de la passkey révoquée fermée", chemin(a.page) === "/comptes/verification/", a.page.url());

  verif("aucune erreur de console ni de CSP", consoles.length === 0, consoles.join(" | ").slice(0, 300));
  await navigateur.close();
  console.log(`BILAN : ${echecs} échec(s)`);
  process.exit(echecs ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });

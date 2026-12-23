// Passkeys WORKSHOP : lance la cérémonie WebAuthn du navigateur puis remet la réponse au formulaire (CSRF Django).
// Aucune donnée n'est conservée ; toutes les vérifications sont faites par le serveur.
const versOctets = (texte) => {
  const base64 = texte.replace(/-/g, "+").replace(/_/g, "/");
  return Uint8Array.from(atob(base64.padEnd(Math.ceil(base64.length / 4) * 4, "=")), (c) => c.charCodeAt(0));
};
const versTexte = (tampon) =>
  btoa(String.fromCharCode(...new Uint8Array(tampon))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");

const executer = async (options, creation) => {
  const cle = { ...options, challenge: versOctets(options.challenge) };
  const liste = creation ? "excludeCredentials" : "allowCredentials";
  cle[liste] = (options[liste] || []).map((c) => ({ ...c, id: versOctets(c.id) }));
  if (creation) cle.user = { ...options.user, id: versOctets(options.user.id) };
  const obtenue = await navigator.credentials[creation ? "create" : "get"]({ publicKey: cle });
  const r = obtenue.response;
  const response = { clientDataJSON: versTexte(r.clientDataJSON) };
  if (creation) {
    response.attestationObject = versTexte(r.attestationObject);
  } else {
    response.authenticatorData = versTexte(r.authenticatorData);
    response.signature = versTexte(r.signature);
    if (r.userHandle) response.userHandle = versTexte(r.userHandle);
  }
  return { id: obtenue.id, rawId: versTexte(obtenue.rawId), type: obtenue.type, clientExtensionResults: {}, response };
};

document.querySelectorAll("form[data-passkey]").forEach((form) => {
  const bouton = form.querySelector("button[type=submit]");
  const etat = form.querySelector("[data-passkey-etat]");
  if (!window.PublicKeyCredential) {
    bouton.disabled = true;
    etat.textContent = form.dataset.indisponible;
    return;
  }
  form.addEventListener("submit", async (evenement) => {
    evenement.preventDefault();
    bouton.disabled = true;
    etat.textContent = form.dataset.attente;
    try {
      const reponse = await executer(JSON.parse(form.dataset.options), form.dataset.passkey === "enrolement");
      form.querySelector("input[name=passkey]").value = JSON.stringify(reponse);
      form.submit();
    } catch (erreur) {
      bouton.disabled = false;
      etat.textContent = erreur.name === "InvalidStateError" ? form.dataset.doublon : form.dataset.echec;
    }
  });
});

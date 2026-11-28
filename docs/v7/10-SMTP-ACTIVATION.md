# SMTP transactionnel — préparation et procédure d'activation (D13)

**État : préparé, NON activé.** Aucun fournisseur réel n'est branché ; aucun e-mail ne quitte le serveur de recette (mode console). Les 6 éléments D01 qui dépendent d'un code reçu par e-mail (B008, B009, B010, B011, B012, B086) restent « partiel » jusqu'à la preuve réelle décrite ci-dessous.

## Ce qui est déjà en place (code)

| Élément | Où |
|---|---|
| File de messages sortants idempotente, 5 reprises, échec tracé, code OTP purgé après envoi | `operations/outbox.py` |
| Gabarits d'e-mail : code de vérification, mot de passe modifié, compte existant, compte supprimé, reçu, expédition, livraison, accusé SAV | `customers/templates/emails/`, `orders/templates/emails/` |
| Configuration SMTP par variables d'environnement | `nevarys/settings/production.py` (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`) et `NEVARYS_EMAIL_EXPEDITEUR` |
| Page de contrôle en lecture seule (mode, expéditeur, contrôles, file) | WORKSHOP › Réglages › Configuration des e-mails (`/reglages/emails/`, Direction) |
| Diagnostic hors ligne et essai contrôlé | `manage.py nevarys_smtp_diagnostic` |

Sans `EMAIL_HOST`, le backend reste `console` : c'est le garde-fou d'activation. Rien ne s'envoie tant que ce paramètre est vide.

## Choix à faire par le propriétaire (non faits)

1. Fournisseur ou relais SMTP (candidats à évaluer : Brevo, Mailjet, Amazon SES, Mailgun, Postmark — tarifs, localisation des données et délivrabilité vers le Cameroun à vérifier directement).
2. Domaine d'envoi dédié (par exemple `mail.<domaine>`) et adresse d'expédition (`NEVARYS_EMAIL_EXPEDITEUR`).
3. Accord explicite d'activation, **distinct** de la validation de D13.

## Procédure d'activation (à exécuter seulement après accord)

1. **DNS du domaine d'envoi** : SPF (inclure le fournisseur), DKIM (clé publique fournie par le fournisseur), DMARC (`p=none` d'abord, puis durcir après observation).
2. **Secrets** : renseigner `EMAIL_HOST`, `EMAIL_PORT` (587 pour STARTTLS), `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS=1` dans `deploy/web.env` sur la VM (mode 600), alimenté par les secrets GitHub comme les clés Notch Pay. **Jamais dans le dépôt.** Aucune modification d'infrastructure n'est requise (le service `taches` envoie déjà la file).
3. **Réseau** : autoriser l'hôte SMTP sortant dans la configuration réseau Compose (changement d'infrastructure : autorisation distincte).
4. **Diagnostic sans envoi** : `manage.py nevarys_smtp_diagnostic` — tous les contrôles doivent être « OK » (serveur, port, TLS, identifiants fournis, expéditeur sur un vrai domaine).
5. **Essai contrôlé** : `manage.py nevarys_smtp_diagnostic --envoyer-a <adresse du propriétaire> --oui-envoi-reel` (refuse d'envoyer si le mode n'est pas SMTP ou si les contrôles échouent).
6. **Preuve réelle** : créer un compte de recette, vérifier que le code à 6 chiffres arrive (boîte principale, pas les indésirables), le saisir, réinitialiser un mot de passe, supprimer le compte. Conserver captures et en-têtes (SPF/DKIM « pass »).
7. **Clôture** : passer B008, B009, B010, B011, B012 et B086 de « partiel » à « complet testé » avec cette preuve ; lever le blocage de W167 ; mettre à jour `ETAT.md`.

## Retour arrière

Vider `EMAIL_HOST` et redémarrer les services `web` et `taches` : retour immédiat au mode console. Les messages en file reprennent à l'activation suivante.

## Sécurité

- Le code OTP n'est jamais stocké en clair (empreinte HMAC) ni conservé dans la file après envoi.
- Aucun secret n'est affiché dans WORKSHOP ni écrit dans les journaux.
- Les messages de sécurité (code, mot de passe modifié) ne contiennent aucun lien d'authentification, seulement le code ou un lien de réinitialisation sans jeton.

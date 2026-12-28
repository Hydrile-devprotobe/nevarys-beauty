# Déployer la recette sur la VM GCP et publier l'application Android

Guide pas à pas pour la VM `34.163.44.179` (utilisateur `mbiakophydrile02`). Le déploiement passe **uniquement par GitHub Actions** : aucun secret ne transite par une conversation ni par le dépôt.

**Ce que vous obtenez.** Un environnement de **recette** : paiement **simulé** (aucun débit réel), données fictives, HTTPS automatique sur des noms gratuits `sslip.io` :

- boutique : `https://boutique.34-163-44-179.sslip.io/`
- atelier (WORKSHOP) : `https://nevarys.34-163-44-179.sslip.io/`
- API de l'application : `https://boutique.34-163-44-179.sslip.io/api`

Le passage en production (vrai domaine, clés Notch Pay réelles, Cloud Storage, SMTP) suit [`RUNBOOK.md`](../RUNBOOK.md) § 3 et § 14.

## 1. Préparer la VM dans la console GCP

1. **Type de VM** : au moins `e2-medium` (2 vCPU, 4 Go) ; Debian 12 ou Ubuntu 22.04/24.04 ; disque de 30 Go.
2. **Pare-feu** : dans *Compute Engine › Instances de VM › nevarys › Modifier*, cocher **« Autoriser le trafic HTTP »** et **« Autoriser le trafic HTTPS »** (ports 80 et 443). Le port 22 doit être ouvert pour GitHub Actions ; c'est le cas de la règle `default-allow-ssh` du réseau par défaut.
3. **IP** : vérifier qu'elle est **statique** (*Réseau VPC › Adresses IP › Réserver*). Sinon elle change au redémarrage, et les noms `sslip.io` avec elle.

## 2. Clé SSH dédiée au déploiement

Sur votre ordinateur, pas sur la VM :

```bash
ssh-keygen -t ed25519 -C "mbiakophydrile02" -f nevarys-deploiement -N ""
```

- **Clé publique** (`nevarys-deploiement.pub`) : console GCP › VM › *Modifier* › *Sécurité et accès › Clés SSH* › *Ajouter un élément*, puis coller le contenu du fichier. La ligne se termine par `mbiakophydrile02`. Enregistrer. GCP accorde `sudo` sans mot de passe à cet utilisateur.
- **Clé privée** (`nevarys-deploiement`) : GitHub, étape suivante. Ne l'envoyez à personne.

Facultatif, mais recommandé : relever l'empreinte réelle de la VM pour éviter toute usurpation au premier contact.

```bash
ssh-keyscan 34.163.44.179
```

## 3. Paramètres GitHub

Dépôt GitHub › *Settings › Secrets and variables › Actions*.

| Type | Nom | Valeur |
|---|---|---|
| Secret | `VM_SSH_KEY` | contenu complet de `nevarys-deploiement` (clé privée) |
| Secret (facultatif) | `VM_SSH_KNOWN_HOSTS` | sortie de `ssh-keyscan 34.163.44.179` |
| Variable | `VM_HOTE` | `34.163.44.179` |
| Variable | `VM_UTILISATEUR` | `mbiakophydrile02` |
| Variable (facultative) | `NEVARYS_MFA_OBLIGATOIRE` | `1` pour exiger le second facteur sur WORKSHOP. Par défaut `0` en recette : le mot de passe suffit. La production l'exige toujours |
| Variable (facultative) | `NEVARYS_ACME_EMAIL` | adresse recevant les avis d'expiration de Let's Encrypt. Le certificat public est émis même sans elle |

## 4. Déployer

Une seule chaîne : le workflow **« Déploiement sur la VM (recette) »**. Rien à lancer sur la VM.

**Automatique (usage normal)** — avancer la branche `release` sur le commit voulu, déjà poussé et vérifié par la CI :

```bash
git push origin <branche-ou-commit>:release
```

**À la demande** — GitHub › *Actions* › « Déploiement sur la VM (recette) » › *Run workflow*.

Étapes, identiques dans les deux cas :

1. **CI complète**, réutilisée si elle est déjà verte sur ce commit exact ; sinon elle est exécutée ici. Sans CI verte, rien n'est publié ;
2. images de l'application et de Caddy construites et publiées sur GHCR, désignées par digest : rien n'est compilé sur la VM ;
3. contrôle de l'accès SSH et de `sudo`, puis archive vérifiée de la version en service ;
4. configuration complétée sur la VM (`initialiser-recette.sh`) : les secrets y sont générés et n'en sortent jamais ;
5. release (`deployer.sh`) : sauvegarde, réseau et base alignés, migrations, bascule, contrôles. En cas d'échec, la version précédente est remise en service ;
6. données fictives si le catalogue est vide, catalogue de départ, comptes de recette ;
7. vérification depuis Internet de la boutique, de l'API, des affiliés et de WORKSHOP.

Le mode d'accès (`ouvert` ou `restreint`) déjà choisi sur la VM est conservé par le déploiement automatique ; le bouton permet de le changer.

Revenir en arrière : workflow « Retour à une version antérieure (VM de recette) ».

Répéter une release en local, sans VM : `scripts/e02/exercice_mise_a_niveau.sh <image>` (également joué par la CI).

Comptes de recette (mots de passe renouvelés à chaque déploiement), à lire sur la VM :

```bash
sudo cat /var/lib/nevarys/acces/comptes-recette.txt
```

### Après le premier déploiement

Créer votre compte Direction (MFA obligatoire) depuis la VM :

```bash
gcloud compute ssh mbiakophydrile02@nevarys --zone <zone>
```

```bash
sudo docker compose -p nevarys -f /opt/nevarys/deploy/compose.prod.yml --env-file /etc/nevarys/compose.env exec web python manage.py nevarys_bootstrap_direction
```

Ensuite, chaque nouveau déploiement se relance depuis *Actions* ; état de la VM : `sudo /opt/nevarys/deploy/scripts/etat-vm.sh`.

## 5. Application Android

### APK de recette (installation directe)

GitHub › *Actions* › **« Android (APK et Play Store, recette) »** › *Run workflow*. L'API proposée par défaut est celle de la VM. À la fin, télécharger l'artefact `nevarys-recette-<n>-apk` et l'installer sur un téléphone Android, après avoir autorisé les sources inconnues.

L'application s'appelle « Névarys Beauty » (`com.nevarys.beauty.recette`) et s'installe à côté d'une future version de production. Elle ne fonctionne que si la recette de la VM est en ligne.

### Play Store, piste de test interne

Google n'accepte que des fichiers signés par **votre** compte développeur. Ces étapes ne peuvent donc être faites que par vous, une fois.

1. **Compte** : [Google Play Console](https://play.google.com/console), compte **organisation** au nom de NÉVARYS (25 USD une fois, vérification d'identité de quelques jours).
2. **Application** : *Créer une application*, nommée « Névarys Beauty », par défaut en français ; application gratuite.
3. **Clé d'importation**, sur votre ordinateur. Conservez le fichier et les mots de passe dans un coffre-fort : sans eux, plus aucune mise à jour possible.

   ```bash
   keytool -genkeypair -v -keystore nevarys-import.keystore -alias nevarys -keyalg RSA -keysize 2048 -validity 10000
   ```

4. **Secrets GitHub** :
   - `ANDROID_KEYSTORE_BASE64` : sortie de `base64 -w0 nevarys-import.keystore` ;
   - `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (`nevarys`), `ANDROID_KEY_PASSWORD`.
5. **Premier AAB, à la main** : relancer le workflow Android. Télécharger l'artefact `…-aab`. Dans Play Console › *Tests › Tests internes › Créer une release*, accepter **Play App Signing** et importer le fichier `.aab`. Ajouter les testeurs (adresses Gmail) et publier la release interne.
6. **Envois automatiques suivants** :
   - Google Cloud › *IAM › Comptes de service* › créer `play-publication` et une clé JSON ;
   - Play Console › *Utilisateurs et autorisations* › inviter l'adresse du compte de service avec le droit « Publier sur les pistes de test » ;
   - mettre le JSON dans le secret `PLAY_SERVICE_ACCOUNT_JSON` ;
   - relancer le workflow Android en cochant **« Envoyer l'AAB signé sur la piste interne »**.

La **publication publique** (fiche, captures avec le vrai catalogue, questionnaires, revue Google) concerne l'application de **production**, pointée sur l'API réelle avec paiements réels : [`mobile/STORES.md`](../mobile/STORES.md). Une application branchée sur un paiement simulé ne doit pas être publiée en production.

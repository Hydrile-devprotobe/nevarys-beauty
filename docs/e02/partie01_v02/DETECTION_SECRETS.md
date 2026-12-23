# Détection des secrets par deux méthodes (E02 V02) — relevé du 2026-12-23

Script : `scripts/e02/secrets.sh`. Les deux outils ont tourné sur place, sans réseau pour gitleaks et sans vérification
en ligne pour detect-secrets (1.5.0). Périmètre : fichiers suivis du commit et 275 commits atteignables de ce clone.

| Méthode | Fichiers | Historique |
|---|---|---|
| gitleaks v8.28.0 (image épinglée par empreinte) | 2 détections | 6 détections |
| detect-secrets 1.5.0 | 214 détections, 29 fichiers | 911 détections, 36 fichiers |

## Tri : aucun secret réel trouvé

| Détection | Nature |
|---|---|
| `.env.example` | clé vide suivie du nom de la variable suivante ; identifiants locaux fictifs |
| `mobile/src/state/checkoutStore.ts` | nom d'une clé de stockage sur le téléphone |
| Workflows VM et Android (historique) | ancien nom d'utilisateur par défaut de la VM : retiré des fichiers en V02, pas un moyen d'accès |
| `PREUVES_MANIFESTE.json` | empreintes SHA-256 de preuves |
| `package-lock.json` (historique) | empreintes d'intégrité npm |
| Tests, réglages de test et de construction, compose, CI | identifiants fictifs |
| Modules de codes (affiliés, cartes, parrainage, commandes) | alphabets de génération |
| `parcours.json` (historique) | adresses de suivi à jeton d'une base locale jetable (données fictives) |

## Limites

Un faux négatif reste possible (R-110). L'historique reste tel quel : les anciennes valeurs par défaut (adresse et
utilisateur de la VM) y sont toujours lisibles par quiconque a accès au dépôt privé ; aucune réécriture n'a été faite.
Les branches distantes absentes de ce clone et les artefacts de la CI ne sont pas couverts.

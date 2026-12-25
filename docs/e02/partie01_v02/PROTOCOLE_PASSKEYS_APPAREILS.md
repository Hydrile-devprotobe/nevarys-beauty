# Protocole d'essais des passkeys sur appareils physiques (E02 V02)

**Statut : NON EXÉCUTÉ.** Aucun essai sur appareil réel n'a été fait. Les tests automatisés utilisent un
authentificateur logiciel et un authentificateur virtuel Chromium : ils ne remplacent pas ce protocole.

## Conditions préalables

| Condition | Pourquoi |
|---|---|
| Environnement de recette en HTTPS avec un nom de domaine stable pour WORKSHOP | WebAuthn exige un contexte sécurisé ; l'identifiant de partie de confiance est `NEVARYS_WORKSHOP_HOST` (une adresse IP ne convient pas) |
| `NEVARYS_PASSKEY_OBLIGATOIRE=1` | Sans lui, les scénarios d'exigence ne s'observent pas |
| Comptes fictifs : deux Direction, un Finance, un Catalogue | La récupération exige deux personnes distinctes |
| Aucune donnée réelle ; aucun code de secours ni clé recopié dans le relevé | Les preuves ne contiennent pas de secrets |

L'hébergement de recette relève d'une autorisation distincte : ce protocole n'en déclenche aucune.

## Matériel à couvrir

| Réf. | Appareil et navigateur | Authentificateur |
|---|---|---|
| M1 | iPhone, Safari | Face ID ou Touch ID, trousseau iCloud |
| M2 | Téléphone Android, Chrome | empreinte, gestionnaire de mots de passe Google |
| M3 | PC Windows, Edge ou Chrome | Windows Hello |
| M4 | Mac, Safari et Chrome | Touch ID |
| M5 | Clé de sécurité FIDO2 (USB ou NFC) | code PIN de la clé |
| M6 | Ordinateur sans authentificateur, téléphone à côté | code QR (parcours « autre appareil ») |

Un matériel absent est noté « non couvert » : il ne compte pas comme réussi.

## Scénarios

| N° | Action | Résultat attendu |
|---|---|---|
| S1 | Direction : première connexion, enrôlement TOTP puis « Mes passkeys », enregistrer | WORKSHOP reste fermé avant la passkey, ouvert après |
| S2 | Se déconnecter, se reconnecter avec la passkey | Accès au tableau de bord ; journal « connexion, moyen passkey » |
| S3 | Saisir un code TOTP valide à la place de la passkey | Refus : « Votre rôle exige votre passkey » |
| S4 | Annuler la fenêtre de l'appareil ; puis réessayer | Message d'annulation, aucun accès, nouvel essai possible |
| S5 | Refuser ou rater la vérification (mauvais doigt, mauvais PIN) | Aucun accès |
| S6 | Enregistrer deux fois le même appareil | « Cet appareil possède déjà une passkey » |
| S7 | Enregistrer une seconde passkey sur un autre matériel | Les deux ouvrent le compte |
| S8 | Révoquer la seconde pendant qu'une session ouverte avec elle est active | La session de la clé révoquée redemande la vérification |
| S9 | Tenter de révoquer la dernière passkey | Refus explicite |
| S10 | Passkey « perdue » : code de secours, puis nouvel enrôlement | Le code n'ouvre que l'enrôlement et ne sert qu'une fois |
| S11 | Récupération à deux personnes (M1 perdu) | Rien ne change après la première demande ; après la seconde, sessions fermées et enrôlement rouvert |
| S12 | Ouvrir la page sous un autre nom d'hôte ou depuis un site tiers | L'appareil ne propose pas la passkey ; aucun accès |
| S13 | Passkey synchronisée (M1 → second appareil du même trousseau) | Connexion admise ; aucune alerte « compteur » |
| S14 | Deux onglets : se déconnecter dans l'un pendant la cérémonie dans l'autre | Refus « Demande expirée », aucune erreur serveur visible autre qu'un refus |
| S15 | Attendre plus de 5 minutes avant de valider | « Demande expirée ou déjà utilisée » |
| S16 | Lecteur d'écran (VoiceOver, TalkBack) sur S1 et S2 | Boutons et état annoncés |

## Relevé (une ligne par couple matériel × scénario)

| Date | Testeur (personne physique) | Matériel | Système et version | Navigateur et version | Scénario | Résultat | Anomalie |
|---|---|---|---|---|---|---|---|
| | | | | | | NON TESTÉ | |

## Critère d'acceptation

S1 à S11 réussis sur au moins M1, M2 et M3, plus M5 pour un compte Direction ; toute anomalie de sécurité
(accès obtenu alors qu'il devait être refusé) bloque la recette, quel que soit le reste.

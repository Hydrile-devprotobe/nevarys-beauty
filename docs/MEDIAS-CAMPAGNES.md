# Médias et campagnes (lot 4)

État au 22 novembre 2026. Le code et la recette automatisée sont livrés ; aucun bucket, aucune VM ni aucune régie n'a été touché.

## 1. Médiathèque

| Étape | Règle | Code |
|---|---|---|
| Dépôt | JPEG, PNG ou WebP fixe ; 10 Mo et 6000 px au plus, 320 px au moins, 40 Mpx au plus. Le fichier est réellement décodé : l'extension et le type annoncé ne comptent pas. SVG, HTML, GIF, PNG et WebP animés sont refusés. | `media/traitement.py` |
| Conversion | Réencodage, métadonnées retirées (EXIF, GPS, XMP), orientation appliquée, dérivés WebP 4:5 de 320, 640 et 1200 px. Une seule conversion à la fois pour toute l'application, grâce à un verrou consultatif PostgreSQL partagé par les workers Gunicorn et le processus de tâches. L'attente est bornée à `NEVARYS_MEDIA_VERROU_SECONDES` ; au-delà, un message demande de réessayer. | `importer`, `_verrouiller_conversion` |
| Documentation | Texte alternatif, auteur ou source, titulaire et conditions des droits, fin des droits facultative, usages autorisés (site BEAUTY, réseaux et campagnes). | `Media.manques_publication` |
| Publication | Elle exige la documentation complète et des droits non expirés. Seuls les dérivés WebP sont copiés dans l'espace public, sous `derives/<uuid>/<version>/<largeur>.webp`. L'original n'en sort jamais. Publier une fiche, une collection ou une campagne publie aussi son visuel documenté. | `media/services.py` |
| Retrait | Un motif est obligatoire. Les objets publics sont supprimés et la version change : une URL déjà diffusée ne redevient jamais valide, même après republication. Le retrait est refusé tant qu'un contenu en ligne utilise le visuel, sauf retrait exceptionnel réservé à la Direction. | `retirer` |
| Diffusion BEAUTY | La route `/medias/<uuid>/<version>/<largeur>.webp` lit l'espace public. Elle ne sert un visuel que s'il est publié, encore documenté et rattaché à un produit vendu, une collection publiée ou la campagne en cours ; sinon elle répond 404. Réponse `public, max-age=NEVARYS_MEDIA_CACHE_SECONDES, immutable` (7 jours par défaut). | `media/views.py`, `media/acces.py` |
| Aperçus WORKSHOP | Lecture de l'espace privé, `private, no-store`, réservée aux rôles `gerer_catalogue` ou `gerer_medias`. La Logistique reçoit 404 et l'anonyme est renvoyé à la connexion. | idem |

Toutes les actions sont journalisées : `media_ajoute`, `media_modifie`, `media_publie`, `media_retire` (avec le motif, l'indicateur exceptionnel et la version retirée) et `media_nettoye`.

## 2. Stockage : local ou Cloud Storage

| Adaptateur | Privé (originaux, tous les dérivés) | Public (dérivés publiés seulement) |
|---|---|---|
| `media.stockage.StockageLocal` (défaut, recette) | `NEVARYS_MEDIA_ROOT` (`/data/medias` dans l'image) | `NEVARYS_MEDIA_PUBLIC_ROOT` (`/data/medias-public`) |
| `media.stockage.StockageGCS` (obligatoire en production) | `NEVARYS_GCS_BUCKET_PRIVE` | `NEVARYS_GCS_BUCKET_PUBLIC` |

La configuration de production refuse le stockage local, l'absence d'un des deux buckets, ou un même bucket utilisé pour les deux espaces.

### Mise en place (instruction distincte, non exécutée)

1. Créer deux buckets dans la région retenue, avec accès uniforme au niveau du bucket et prévention de l'accès public appliquée. Le bucket public sert d'espace « publié », pas de site public.
2. Donner au compte de service dédié de la VM le rôle `roles/storage.objectAdmin` sur ces deux buckets seulement. Aucune clé JSON n'est créée ni stockée. L'adaptateur obtient un jeton court auprès du serveur de métadonnées (`metadata.google.internal`) et appelle l'API JSON de Cloud Storage en HTTPS. La VM doit avoir l'étendue d'accès `cloud-platform` (ou `devstorage.read_write`).
3. Renseigner dans `/etc/nevarys/web.env` :

   ```
   NEVARYS_MEDIA_STOCKAGE=media.stockage.StockageGCS
   NEVARYS_GCS_BUCKET_PRIVE=<bucket privé>
   NEVARYS_GCS_BUCKET_PUBLIC=<bucket publié>
   ```

4. Sur une base antérieure au lot 4, publier les visuels déjà utilisés en ligne :

   ```bash
   docker compose run --rm web python manage.py nevarys_medias_rattraper
   ```

   ```bash
   docker compose run --rm web python manage.py nevarys_medias_rattraper --executer
   ```

### Pourquoi une route Django plutôt qu'une lecture publique du bucket

La prévention de l'accès public est souvent imposée par la politique d'organisation GCP. Les dérivés publiés sont donc servis par Caddy, puis par la route Django dédiée :

- le chemin ne sert que des objets autorisés ;
- l'URL est versionnée ;
- la réponse est cacheable par le navigateur.

Le surcoût, soit un aller-retour vers Cloud Storage par image non encore en cache navigateur, est à mesurer en recette. Si l'organisation autorise plus tard un bucket public ou Cloud CDN, les URL versionnées restent valides et seules les adresses générées changent.

## 3. Invalidation et suppression effectives (demande exceptionnelle)

Exemples de demande exceptionnelle : contestation de droits, image erronée ou demande d'un tiers.

1. **Retirer le visuel** dans WORKSHOP (Médias, détail, « Retirer »), avec le motif. Si le visuel est encore en ligne, la Direction coche « Retrait exceptionnel ». La fiche ou la campagne s'affiche alors sans ce visuel, ou revient au contenu permanent, jusqu'au remplacement. Effet immédiat :
   - les objets publics sont supprimés ;
   - la route répond 404 ;
   - la version change.
2. **Caches**. Sans CDN (cas actuel), seuls les navigateurs ayant déjà affiché l'image peuvent en garder une copie, au plus `NEVARYS_MEDIA_CACHE_SECONDES` (7 jours par défaut ; à réduire si le juriste l'exige). Caddy ne met rien en cache. Avec Cloud CDN, il faut ajouter une invalidation du chemin :

   ```bash
   gcloud compute url-maps invalidate-cdn-cache <url-map> --path "/medias/<uuid>/*"
   ```

3. **Suppression de l'original**, si la demande l'exige. Le retrait conserve l'original privé pour la traçabilité. Pour l'effacer réellement :
   - remplacer le visuel dans chaque contenu ;
   - faire supprimer la fiche média par le référent technique (`Media.objects.get(cle="<uuid>").delete()` dans `manage.py shell`, refusé par `PROTECT` tant qu'un contenu la référence) ;
   - lancer `nevarys_medias_orphelins`, qui liste alors les objets privés devenus orphelins ;
   - les supprimer nommément (voir § 4) ;
   - consigner la demande et la date.

   Avec la gestion des versions d'objets activée sur le bucket, supprimer aussi les versions non courantes, ou appliquer une règle de cycle de vie.

## 4. Références orphelines

```bash
uv run python manage.py nevarys_medias_orphelins
```

```bash
uv run python manage.py nevarys_medias_orphelins --json
```

Le rapport présente quatre catégories :

- objets privés sans fiche ;
- objets publics orphelins ou d'une ancienne version ;
- fiches dont un fichier manque ;
- visuels inutilisés (pour information).

La commande ne supprime rien par défaut. Une suppression vise des objets nommés, dans un espace désigné, et seulement s'ils sont encore orphelins au moment de l'exécution :

```bash
uv run python manage.py nevarys_medias_orphelins --espace public --supprimer derives/<uuid>/<ancienne-version>/640.webp
```

Un objet encore référencé est refusé, et l'exécution est journalisée (`media_nettoye`).

## 5. Campagnes d'accueil

| Règle | Mise en œuvre |
|---|---|
| Contenu | Visuel documenté et autorisé « réseaux et campagnes », titre court (60 caractères au plus), accroche facultative, destination interne (une collection **ou** un produit), canal prévu, angle, UTM facultatifs. Le lien de campagne est généré à partir du canal et du nom (`utm_source`, `utm_medium`, `utm_campaign`) et se copie pour une diffusion manuelle. Aucun appel aux régies. |
| Cycle | Brouillon → programmée (à venir, puis en cours) → terminée, ou retirée. Seul un brouillon se modifie ; une campagne à venir se déprogramme. « Publier maintenant » avance le début à l'instant présent. |
| Contrôles à la programmation | Visuel conforme ; collection publiée avec au moins un produit en vente, ou produit vendu au Cameroun ; période valide et non terminée ; aucun chevauchement. |
| Chevauchement | Message explicite côté application. Contrainte d'exclusion PostgreSQL `campagnes_sans_chevauchement` (`tstzrange [début, fin)` et emplacement, extension `btree_gist`) : deux programmations simultanées ne peuvent pas passer toutes les deux. Des périodes contiguës sont admises. |
| Dates | Saisie `datetime-local` en Africa/Douala, stockage en UTC, affichage en Douala. La fin est exclue : à l'heure de fin, l'accueil revient au contenu permanent. |
| Repli | Si la collection est retirée, si ses produits ne sont plus en vente, si le produit est archivé ou si les droits du visuel expirent, BEAUTY affiche le contenu permanent (collection mise en avant, sinon ouverture sobre) et le visuel n'est plus servi. WORKSHOP signale la campagne « en période mais non affichée ». |
| Cache | Aucun cache serveur. La requête est indexée et unique. Un cache en mémoire propre à chaque worker Gunicorn ne pourrait pas être invalidé dans les autres workers à la publication ou au retrait : la bascule a donc lieu exactement à l'heure prévue. `campaigns.services.prochaine_transition` donne la borne à utiliser si un cache partagé est ajouté plus tard. |
| Traçabilité | `campagne_creee`, `campagne_modifiee`, `campagne_programmee`, `campagne_publiee`, `campagne_retiree` (avec le motif), ainsi que `media_publie` pour le visuel. |
| Aperçu privé | Dans WORKSHOP, `/campagnes/<id>/apercu/` affiche l'accueil BEAUTY complet tel qu'il apparaîtra, même pour un brouillon. Cette route n'existe pas sur BEAUTY. |

## 6. Recette automatisée

| Critère demandé | Tests |
|---|---|
| Image corrompue refusée | `media.tests.test_mediatheque.FichiersRefusesTests` (JPEG tronqué, PNG invalide, SVG avec script, HTML déguisé, WebP et PNG animés ; rien n'est écrit) |
| Brouillon inaccessible sur BEAUTY | `campaigns…ProgrammationEtRetraitTests.test_brouillon_jamais_visible_sur_beauty`, `…test_programmee_affichee_a_l_heure_puis_retiree` (avant le début), `media…test_publie_mais_non_utilise_reste_inaccessible`, `DroitsCampagnesTests` (aperçu seulement dans WORKSHOP) |
| Droits média contrôlés | `media…DroitsMediasTests` (Logistique 403/404, anonyme, BEAUTY 404 sur l'aperçu privé, retrait exceptionnel réservé à la Direction), `PublicationTests` (documentation exigée, droits expirés, espace public sans original) |
| Campagne programmée puis retirée | `…test_programmee_affichee_a_l_heure_puis_retiree`, `…test_fin_prevue_retour_au_contenu_permanent`, `DroitsCampagnesTests.test_actions_workshop_tracees` |
| Heures de changement de date | `HeuresDeChangementDeDateTests` (minuit à Douala = 23:00 UTC la veille, réveillon, saisie WORKSHOP stockée en UTC) |
| Chevauchements | `ChevauchementsTests` (empiètement d'une minute, inclusion, englobement, périodes contiguës, créneau libéré par un retrait, contrainte en base), `ProgrammationsSimultaneesTests` (deux threads) |
| Repli si collection retirée | `RepliTests` (collection repassée en brouillon, produits archivés, droits expirés, campagne produit) |
| Tableau WORKSHOP | `workshop.tests.test_tableau` |
| Orphelins | `media…OrphelinsTests` (rapport, refus sans espace, refus d'un objet référencé, suppression nommée) |
| Adaptateur GCS | `media…StockageGCSTests` (jeton de la VM, buckets distincts, 404, pagination ; réponses simulées, aucun appel réel) |
| Une conversion à la fois | `media…VerrouConversionTests` |

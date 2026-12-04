# R1 — Paiement à la livraison (COD) et rapprochement — NÉVARYS BEAUTY

> Version 2, qui remplace la version 1 (0 source lue). **15 sources internet distinctes ont été réellement ouvertes et lues.**
> Ce document est une synthèse de recherche. Ce n'est **pas un avis juridique, fiscal ou comptable**. Aucun prestataire n'est recommandé et aucun tarif n'est avancé.

## 1. Mission et méthode

- **Date :** 2026-12-04.
- **Mission :** décrire les pratiques établies et les risques de l'encaissement à la livraison (espèces, MTN MoMo, Orange Money remis au livreur) : montant dû vs collecté, remise de caisse, rapprochement, écarts, refus, retours, contrôles anti-fraude, ampleur du COD en Afrique subsaharienne et au Cameroun.
- **Méthode :**
  1. Recherche limitée aux domaines autorisés par l'environnement.
  2. Ouverture réelle de chaque page (WebFetch). Pour les PDF, le fichier téléchargé par WebFetch a été converti en texte (`pdftotext`), puis les passages pertinents ont été lus dans le texte.
  3. Aucun extrait de résultat de recherche n'est compté ni cité comme preuve.
  4. Aucun contournement réseau : un hôte bloqué ou muet est noté en section 3.
- **Indépendance :** plusieurs documents d'un même organisme sont signalés comme dépendants. Pour la triangulation, ils comptent comme **une seule voix**.
- **Codes d'étiquetage :** **[FAIT]** = sourcé ; **[HYP]** = hypothèse locale ; **[INC]** = inconnue.

## 2. Tableau des sources lues

| N° | URL | Titre | Auteur / organisme | Date | Type |
|---|---|---|---|---|---|
| S1 | https://www.mincommerce.gov.cm/sites/default/files/documents/strategie-nationale-du-commerce-electronique-cameroun.pdf | Stratégie Nationale de Commerce Électronique pour le Cameroun | Secrétariat du Commonwealth (éditeur), publié sur le site du MINCOMMERCE | Septembre 2019 | Officiel (stratégie nationale) |
| S2 | https://unctad.org/system/files/official-document/dtlecdc2023d7_en.pdf | Ghana: eTrade Readiness Assessment | CNUCED | 2023 (Genève) | Officiel / organisation internationale |
| S3 | https://unctad.org/system/files/official-document/dtlecdc2022d2_en.pdf | Kenya eTrade Readiness Assessment | CNUCED | 2022 (Genève) | Officiel / organisation internationale |
| S4 | https://unctad.org/system/files/non-official-document/ige7_ecde_c10_Uganda_en.pdf | Statement of the Republic of Uganda (IGE e-commerce, 7e session) | République d'Ouganda (Chris Matsiko), document hébergé par la CNUCED | 7 mai 2024 | Déclaration gouvernementale |
| S5 | https://www.upu.int/UPU/media/upu/publications/202408finalPublicationDopDevelopmentoOfPhysicalPostalServices-2023_EN.pdf | Development of physical postal services to better reflect e-commerce customer needs | Union postale universelle (UPU) | Publication 2024 (étude 2023) | Organisation internationale |
| S6 | https://www.worldbank.org/en/publication/globalfindex/brief/financial-inclusion-in-sub-saharan-Africa-data-from-the-global-findex | Financial Inclusion in Sub-Saharan Africa: Data from the Global Findex | Banque mondiale | 17 avril 2024 | Organisation internationale |
| S7 | https://thedocs.worldbank.org/en/doc/946651534193735629-0290022012/original/PforRInternalGuidanceNotes.pdf | Program-for-Results Financing — Interim Guidance Notes to Staff on Assessments | Banque mondiale (OPCS) | 18 juin 2012 | Organisation internationale (guide interne) |
| S8 | https://www.gsma.com/newsroom/press-release/mobile-money-accounted-for-2-trillion-in-transactions-in-2025-doubling-since-2021-as-active-accounts-continue-to-grow/ | Mobile Money accounted for $2 trillion in transactions in 2025… | GSMA (association des opérateurs mobiles) | 24 mars 2026 | Communiqué d'une association professionnelle |
| S9 | https://datareportal.com/reports/digital-2026-cameroon | Digital 2026: Cameroon | Simon Kemp, DataReportal / Kepios | 8 novembre 2025 | Agrégateur statistique privé |
| S10 | https://www.ohada.org/en/uniform-act-relating-to-accounting-law-and-financial-information-audcif/ | Acte uniforme relatif au droit comptable et à l'information financière (AUDCIF) | OHADA | Page non datée ; acte adopté le 26 janvier 2017 | Officiel (droit communautaire) |
| S11 | https://docs.stripe.com/payouts/reconciliation | Payout reconciliation | Stripe | Non indiquée | Documentation d'un prestataire commercial |
| S12 | https://docs.commercetools.com/api/projects/payments | Payments (API) | commercetools | Non indiquée | Documentation d'un prestataire commercial |
| S13 | https://docs.commercetools.com/checkout/payments-lifecycle | Payment lifecycle | commercetools | Non indiquée | Documentation d'un prestataire commercial |
| S14 | https://notchpay.co/ | Notch Pay (page d'accueil) | Notch Pay | Non indiquée | Prestataire commercial camerounais (**cité, non recommandé**) |
| S15 | https://au.int/sites/default/files/documents/38507-doc-dts-english.pdf | The Digital Transformation Strategy for Africa (2020-2030) | Union africaine | Non indiquée dans le passage lu (stratégie 2020-2030) | Officiel (organisation continentale) |

### Détail par source : passages lus, limites et indépendance, application

**S1 — Stratégie nationale de commerce électronique du Cameroun (2019)**
- **Passages lus :**
  - Les cartes de crédit et de débit sont « très peu utilisées au Cameroun » et beaucoup n'ont pas de compte bancaire (§3.8).
  - Historique de l'argent mobile : Express Union Mobile (2008), MTN Mobile Money (2010), Orange Money (2011). Environ 6,8 millions d'abonnés, dont environ 1,5 million d'utilisateurs actifs, selon des données de Media Intelligence.
  - Sur la logistique : faut-il que le consommateur qui « refuse la livraison » sans raison justifiée « assume les coûts de logistique » ? Le document le présente comme une question à encadrer par la loi.
  - Le dernier kilomètre représente plus de la moitié du coût logistique total.
- **Limites et indépendance :** données anciennes (2015-2016). Rédigée par un consultant pour le Commonwealth. Aucun chiffre sur la part du COD au Cameroun. Indépendante de la CNUCED.
- **Application au projet :** cadre local. Le refus à la porte est reconnu comme un problème non tranché au Cameroun, et la carte bancaire est marginale.

**S2 — CNUCED, Ghana eTrade Readiness Assessment (2023)**
- **Passages lus :**
  - L'espèce reste le moyen le plus utilisé, « notably “cash on delivery” », pour l'e-commerce.
  - Cela pose des « security problems related to the transport of cash ».
  - Les marchands font face à des clients qui ne se présentent pas ou qui « renegotiate the amount of the transaction once the delivery is made ».
- **Limites et indépendance :** concerne le Ghana, pas le Cameroun. Même organisme que S3. Organisation sans intérêt commercial.
- **Application au projet :** identifie trois risques à modéliser : la sécurité des fonds transportés, l'absence du client, et un montant collecté inférieur au montant dû (renégociation).

**S3 — CNUCED, Kenya eTrade Readiness Assessment (2022)**
- **Passages lus :**
  - Le COD domine depuis les débuts de l'e-commerce, « mainly because of the trust deficit among customers ».
  - Les plateformes laissent le client examiner l'article avant de payer en espèces ou en mobile money.
  - Les entreprises ont ensuite préféré le mobile money aux espèces « to stem the loss of revenue ».
  - Le mobile money représente plus de 70 % des transactions sur Jumia au Kenya (Jumia, 2019, cité).
- **Limites et indépendance :** concerne le Kenya, marché atypique (M-Pesa). Même organisme que S2. Le chiffre Jumia est de seconde main.
- **Application au projet :** paiement mobile money remis à la porte ; motif de confiance ; perte de revenus associée aux espèces.

**S4 — Déclaration de l'Ouganda à l'IGE de la CNUCED (2024)**
- **Passage lu :** « the main e-commerce payment solutions are cash on delivery and mobile payments ». Le pays comptait près de 34 millions de comptes mobile money en 2023.
- **Limites et indépendance :** déclaration d'un gouvernement, sans méthodologie. La CNUCED précise que les vues sont celles de l'auteur. Voix distincte de S2 et S3.
- **Application au projet :** confirme le couple COD + mobile money en Afrique subsaharienne.

**S5 — UPU, Development of physical postal services (2024)**
- **Passages lus :**
  - En Égypte, « 57% of Egyptians opt for cash on delivery », 22 % utilisent la carte et 14 % un portefeuille électronique.
  - Tableau des volumes de retours par transporteur : Aramex Afrique du Sud 3 %, Namibia Post « No returns – volumes too low », et de 0,6 % à 7,2 % ailleurs.
- **Limites et indépendance :** l'Égypte n'appartient pas à l'Afrique subsaharienne. Les taux de retour sont ceux de transporteurs, sans distinction COD / prépayé et sans le Cameroun. Indépendante de la CNUCED.
- **Application au projet :** ordre de grandeur du COD dans un grand marché africain. Les retours doivent être un flux à part entière, mais leur taux local reste inconnu.

**S6 — Banque mondiale, Global Findex, brève Afrique subsaharienne (2024)**
- **Passages lus :**
  - « As of 2022, 28 percent of adults on average across Sub-Saharan Africa had a mobile money account », contre 13 % en moyenne dans les économies en développement.
  - 140 millions de producteurs agricoles sont payés uniquement en espèces.
- **Limites et indépendance :** rien sur l'e-commerce ni sur le Cameroun dans la page lue ; données de 2022.
- **Application au projet :** contexte de diffusion du mobile money en Afrique subsaharienne.

**S7 — Banque mondiale, PforR Interim Guidance Notes (2012)**
- **Passages lus :**
  - Parmi les signaux d'alerte : « Large cash payments made with no audit trail and documentation » et « Unexplained, incomplete, or irregular items on reconciliations ».
  - Le contrôle interne repose sur la « clear definition and segregation of functions ».
  - L'indicateur PI-22 porte sur la « Regularity of bank reconciliations and clearance of advances and suspense accounts ».
- **Limites et indépendance :** contexte des finances publiques, pas du e-commerce ; document de 2012. Organisation sans intérêt commercial.
- **Application au projet :** justifie la séparation des fonctions, la piste d'audit, et le traitement des écarts non expliqués comme alertes. Il s'agit d'une transposition par analogie.

**S8 — GSMA, communiqué State of the Industry 2026**
- **Passages lus :**
  - Plus de 2 000 milliards USD de transactions en 2025.
  - 2,3 milliards de comptes enregistrés et 593 millions de comptes actifs à 30 jours.
  - La majorité des nouveaux comptes enregistrés et actifs viennent d'Afrique subsaharienne.
- **Limites et indépendance :** association des opérateurs mobiles (MTN et Orange en sont membres), donc intérêt sectoriel. Aucun chiffre sur le Cameroun ni sur les paiements marchands dans la page lue.
- **Application au projet :** tendance de fond, à laquelle le Cameroun n'est pas spécifiquement rattaché.

**S9 — DataReportal, Digital 2026: Cameroon**
- **Passages lus :**
  - 30,1 millions d'habitants ; 12,6 millions d'internautes (41,9 %).
  - 29,0 millions de connexions mobiles cellulaires (GSMA Intelligence), soit 96,4 % de la population.
  - La page avertit que certaines connexions peuvent se limiter à la voix et aux SMS.
- **Limites et indépendance :** agrégateur privé, qui compile partiellement des données GSMA. La page **ne contient aucune donnée** sur le paiement ou le mobile money.
- **Application au projet :** contexte : forte couverture mobile, accès internet minoritaire.

**S10 — OHADA, page AUDCIF**
- **Passages lus :**
  - L'acte a été adopté le 26 janvier 2017 et s'applique depuis le 1er janvier 2018 aux comptes personnels des entités.
  - Il « établit les normes comptables, le plan des comptes, les règles de tenue des comptes ».
  - Le système minimal de trésorerie est conservé.
- **Limites et indépendance :** la page ne dit **rien** de la caisse, des pièces justificatives ni du contrôle interne, et ne cite pas le Cameroun dans le passage lu. Source officielle.
- **Application au projet :** indique le référentiel comptable à faire valider par un expert-comptable. Aucune règle de caisse n'en est tirée ici.

**S11 — Stripe, Payout reconciliation**
- **Passages lus :**
  - Chaque mouvement de fonds crée une « BalanceTransaction », typée `charge`, `refund`, `stripe_fee` ou `payout`.
  - Un versement est rapproché en listant ses transactions.
  - Pour les versements manuels : « You’re responsible for reconciling payouts you create against your transaction history ».
- **Limites et indépendance :** prestataire commercial ; concerne les cartes, pas le COD. La source est citée pour un concept, sans recommandation.
- **Application au projet :** modèle de rapprochement par ligne. Chaque remise du livreur doit pouvoir se décomposer en commandes.

**S12 — commercetools, Payments API**
- **Passages lus :** un paiement porte des transactions. Il existe des actions séparées « Add Transaction », « Change TransactionState » et « Add InterfaceInteraction », qui servent à tracer chaque échange avec le système de paiement.
- **Limites et indépendance :** commercial. La page ne liste pas les valeurs des états. Même organisme que S13.
- **Application au projet :** séparer le paiement, ses transactions et le journal des interactions.

**S13 — commercetools, Payment lifecycle**
- **Passages lus :**
  - États d'une transaction : `Initial`, `Pending`, `Success`, `Failure`.
  - Types de transaction : `Authorization`, `Charge`, `CancelAuthorization`, `Refund`.
  - Une première réponse ne suffit pas : il faut attendre la notification de confirmation avant de considérer le paiement réussi.
  - Les remboursements partiels ne peuvent pas dépasser le montant capturé.
- **Limites et indépendance :** commercial ; concerne le paiement en ligne. Dépendant de S12.
- **Application au projet :** analogie directe avec la règle « une déclaration du livreur n'est pas une confirmation ». Il faut un état intermédiaire avant la vérification.

**S14 — Notch Pay, page d'accueil**
- **Passages lus :**
  - « Get paid by MTN MoMo and Orange Money » ; le service vise le Cameroun, en XAF.
  - Les webhooks « confirm every status change ».
  - Export CSV « for your accountant ».
- **Limites et indépendance :** **prestataire commercial, auto-déclaratif, cité uniquement comme exemple et non recommandé.** La documentation développeur (docs.notchpay.co) a renvoyé une erreur 503 et n'a pas été lue.
- **Application au projet :** montre que des passerelles locales exposent des statuts de transaction et des exports. Une telle passerelle pourrait servir à vérifier une référence MoMo ou OM ; c'est une hypothèse, non testée.

**S15 — Union africaine, Digital Transformation Strategy 2020-2030**
- **Passages lus :**
  - Sur plus de 395,7 millions de comptes mobile money enregistrés en Afrique, plus de 145,8 millions sont actifs (rapport GSMA 2018, cité).
  - Les banques centrales travaillent vers des « cashless economies ».
- **Limites et indépendance :** chiffres anciens et de seconde main (GSMA). Rien sur le COD.
- **Application au projet :** contexte politique continental favorable au paiement électronique.

## 3. Sources tentées non lues et hôtes bloqués

| URL / hôte | Raison |
|---|---|
| www.beac.int : rapport 2024 sur les services de paiement dans la CEMAC (`…/2026/04/RAPPORT-SUR-LES-SERVICES-DE-PAIEMENT-DANS-LA-CEMAC-2024-.pdf`) | Délai dépassé (« No data for 30s ») sur WebFetch, puis curl expiré après 90 s sans données |
| www.beac.int : « État des systèmes de paiement par monnaie électronique dans la CEMAC 2018 » | Délai dépassé |
| www.beac.int : « Rapport sur les services de paiement dans la CEMAC » (version antérieure) | Délai dépassé |
| www.gsma.com : interview MTN Cameroon (programme Mobile for Development) | HTTP 403 |
| docs.notchpay.co | HTTP 503 |
| docs.commercetools.com/api/types | Page lue, mais elle ne contenait pas l'information recherchée. Non comptée. |
| www.trade.gov, qz.com, techcentral.co.za, easysellapp.com, www.shipsy.ai | Hôtes non résolus (`ENOTFOUND`), hors des domaines autorisés (tentative de la version 1) |

**Hôtes bloqués ou injoignables pendant cette mission :**
- www.beac.int : délais dépassés, alors que le domaine est déclaré autorisé.
- www.gsma.com, page M4D : 403 (le communiqué du même hôte a pu être lu).
- docs.notchpay.co : 503.
- trade.gov, qz.com, techcentral.co.za, easysellapp.com, shipsy.ai : DNS bloqué.

**Conséquence :** **aucune donnée officielle BEAC sur la monnaie électronique au Cameroun n'a pu être lue.** C'est la principale lacune.

## 4. Conclusions avec triangulation

| # | Conclusion | Statut | Sources (voix indépendantes) |
|---|---|---|---|
| C1 | Le COD est un mode de paiement dominant ou prévalent de l'e-commerce dans plusieurs pays africains, souvent combiné au mobile money. | **[FAIT] triangulé** | S2 + S3 (CNUCED, une voix), S4 (gouvernement ougandais), S5 (UPU, Égypte 57 %). **3 voix.** |
| C2 | Le motif principal du COD est le déficit de confiance des clients envers le paiement anticipé. | [FAIT], triangulation partielle | S3 (CNUCED) ; S1 (Commonwealth) le signale indirectement à propos de la confiance et des cartes peu utilisées ; S2 (CNUCED, même voix que S3) évoque des « trust issues ». **2 voix.** |
| C3 | Risques opérationnels du COD : sécurité des espèces transportées, client absent, renégociation du montant à la livraison (montant collecté inférieur au montant dû), perte de revenus liée aux espèces. | [FAIT], 2 voix | S2 et S3 (CNUCED). S1 pose la question du coût des refus au Cameroun. **CNUCED + Commonwealth = 2 voix.** |
| C4 | Au Cameroun, la carte bancaire est marginale et le mobile money (MTN, Orange) est l'alternative électronique principale. | [FAIT], **données anciennes** | S1 (2019, données 2015-2016) ; S14 (commercial, auto-déclaratif). Les sources BEAC n'ont pas pu être lues. **Une voix indépendante seulement : à confirmer.** |
| C5 | Le mobile money progresse fortement en Afrique subsaharienne. | **[FAIT] triangulé** | S6 (Banque mondiale), S8 (GSMA), S15 (UA, chiffres GSMA). **2 voix pleinement indépendantes (Banque mondiale, GSMA)**, plus l'UA qui reprend la GSMA. |
| C6 | Un bon rapprochement se fait par ligne : chaque remise globale se décompose en transactions élémentaires. Un paiement n'est réputé acquis qu'après confirmation, pas sur une première déclaration. | [FAIT] par analogie | S11 (Stripe), S13 (commercetools), S7 (Banque mondiale : écarts non expliqués = alerte). **3 voix**, dont 2 commerciales et aucune propre au COD. |
| C7 | La séparation des fonctions et la piste d'audit sont des contrôles internes reconnus. Les espèces sans piste d'audit et les écarts non expliqués sont des signaux d'alerte. | [FAIT], **source unique lue** | S7 seule (secteur public). Principe général du contrôle interne, sans autre source lue dans cette mission. |
| C8 | Ampleur du COD au Cameroun : part dans les commandes, taux de refus, délais de remise. | **[INC]** | Aucune source lue ne la chiffre. |
| C9 | Taux de retour des colis : de 0,6 % à 7,2 % selon les transporteurs étudiés par l'UPU. | [FAIT], **source unique**, non transposable | S5. Ces taux ne distinguent pas le COD et n'incluent pas le Cameroun. |
| C10 | Référentiel comptable : l'AUDCIF / SYSCOHADA révisé s'applique depuis 2018 aux entités dans l'espace OHADA. | [FAIT] (autorité unique justifiée) | S10. Les règles de caisse ne sont pas traitées sur la page lue. L'appartenance du Cameroun à l'OHADA est de notoriété générale mais n'est pas citée dans le passage lu : **à faire confirmer par un juriste**. |

## 5. Hypothèses locales et inconnues

**Hypothèses locales [HYP] (à valider sur le terrain, non sourcées) :**
- H1. À Douala et Yaoundé, une part importante des clients préfère payer à la réception. Plausible au vu de C1 et C2, mais non mesuré au Cameroun.
- H2. À la porte, le client paie en espèces ou par transfert MoMo ou OM, parfois vers le numéro personnel du livreur. Ce risque de détournement ou d'erreur d'imputation est déduit, non sourcé.
- H3. Le livreur détient les fonds entre la collecte et la remise, ce qui crée une fenêtre d'exposition (cohérent avec la « sécurité du transport d'espèces » de S2).
- H4. La renégociation à la porte (S2) peut créer des écarts volontaires : remise accordée sans autorisation.
- H5. Le manque de petite monnaie peut créer de petits écarts.
- H6. Pour des cosmétiques, un retour exige un contrôle d'intégrité (scellé, péremption) avant la remise en stock.

**Inconnues [INC] :**
- I1. Part du COD et du mobile money dans l'e-commerce camerounais : les données BEAC n'ont pas pu être lues.
- I2. Taux de refus et de retours en COD au Cameroun.
- I3. Cadre applicable à la collecte de fonds par un livreur tiers et à l'usage de comptes mobile money personnels (BEAC/COBAC, opérateurs). **Question pour un juriste.**
- I4. Règles de caisse et de pièces justificatives (SYSCOHADA) pour les encaissements en espèces. **Question pour un expert-comptable.**
- I5. Réponse à la question soulevée par S1 sur le coût des refus injustifiés à la charge du consommateur : la législation actuelle n'a pas été vérifiée. **Question pour un juriste.**

## 6. Recommandations de conception pour un module COD SIMULÉ

> Ce module est **simulé** : aucun encaissement réel, aucun prestataire choisi, aucun tarif. Chaque règle renvoie à la conclusion qui la motive.

### 6.1 Montants (entiers XAF)
- `montant_du` : figé à la confirmation de commande, en entier FCFA.
- `montant_declare` : saisi par le livreur, ventilé par moyen (`especes`, `mtn_momo`, `orange_money`), avec une référence obligatoire pour le mobile money.
- `montant_verifie` : saisi par un vérificateur à partir de la caisse comptée ou de la transaction constatée.
- `ecart = montant_verifie − montant_du` : toujours calculé, jamais saisi (C3, renégociation).

### 6.2 États

| État | Signification | Acteur | Transitions autorisées |
|---|---|---|---|
| `DU` | Commande COD expédiée, montant figé | Système | `COLLECTE_DECLAREE`, `REFUS` |
| `COLLECTE_DECLAREE` | Déclaration du livreur. Ce n'est **pas** une confirmation (C6, analogie avec `Pending` dans S13). | Livreur (déclarant) | `VERIFIEE`, `ECART` |
| `VERIFIEE` | Fonds comptés ou transaction constatée | Vérificateur ≠ déclarant (C7) | `RAPPROCHEE`, `ECART` |
| `RAPPROCHEE` | Montant vérifié = montant dû, rattaché à une remise | Rapprocheur ≠ vérificateur ≠ déclarant (C7) | État final (sortie seulement par `CORRECTION_MOTIVEE`) |
| `ECART` | Différence entre dû, déclaré et vérifié (C3, C7) | Système | `CORRECTION_MOTIVEE`, `RAPPROCHEE` (si justificatif) |
| `REFUS` | Refus ou absence du client, motif codifié (C3, S1) | Livreur | `RETOUR` |
| `RETOUR` | Colis réintégré après contrôle d'intégrité (H6) | Magasinier ≠ livreur | État final, montant attendu 0 |
| `CORRECTION_MOTIVEE` | Ajustement avec motif et pièce, en écriture nouvelle | Rapprocheur ou responsable, jamais le déclarant | `RAPPROCHEE` |

### 6.3 Règles
1. **Séparation des tâches imposée par le code** (C7) : une même personne ne peut pas cumuler deux rôles sur une commande ; le système rejette la transition.
2. **Journal d'audit en ajout seul**, sur le modèle des actions et interactions de S12 et de la piste d'audit de S7 : acteur, horodatage, ancienne et nouvelle valeur, motif.
3. **Rapprochement par ligne** (C6, S11) : chaque remise du livreur (une « remise » au sens d'un versement) liste les commandes qui la composent. On ne rapproche jamais sur un total.
4. **Référence mobile money unique** : un même paiement ne peut pas servir à deux commandes. Un drapeau signale un paiement reçu sur un numéro qui n'appartient pas à la boutique (H2).
5. **Âge des fonds non remis** : un délai paramétrable, sans valeur imposée (H3, C3), au-delà duquel une alerte est levée.
6. **Seuil d'écart par défaut de 0 FCFA** : toute tolérance éventuelle (H5) est une décision de gestion explicite et journalisée.
7. **Remise accordée à la porte** : interdite sans autorisation tracée (H4, C3).
8. **Motifs codifiés** pour les refus et les corrections, avec un commentaire obligatoire.
9. **Indicateurs par livreur** : taux de collecte, taux d'écart, délai de remise, taux de refus. Ce sont des signaux à investiguer, pas des sanctions automatiques.
10. **Écarts non expliqués** rendus visibles dans une clôture quotidienne simulée (C7, signal d'alerte S7).

### 6.4 Tests à prévoir
- Un cumul de rôles est rejeté.
- Une référence mobile money réutilisée est rejetée.
- Les calculs se font en entiers.
- `REFUS` puis `RETOUR` donne un montant attendu de 0.
- Une correction sans motif est rejetée.
- Un écart de 1 FCFA déclenche l'état `ECART`.

## 7. Limites

- **15 sources lues**, mais **aucune source BEAC/COBAC** (hôte muet). Les données camerounaises sur le paiement sont anciennes (S1, 2019) ou commerciales (S14).
- Aucune source lue ne chiffre le COD, les refus ou les délais de remise **au Cameroun**.
- Les sources sur le rapprochement (S11, S12, S13) sont commerciales et portent sur les paiements en ligne : elles sont transposées par analogie.
- La séparation des tâches ne repose que sur une source lue (S7, secteur public).
- Plusieurs sources dépendent les unes des autres : S2 et S3 (CNUCED) ; S12 et S13 (commercetools) ; S15 et S9 reprennent partiellement des chiffres GSMA.
- Aucun conseil juridique, fiscal ou comptable. I3, I4 et I5 sont à soumettre à un juriste et à un expert-comptable camerounais.
- Les prestataires cités (Stripe, commercetools, Notch Pay) ne sont **pas recommandés** ; aucun tarif n'est avancé.

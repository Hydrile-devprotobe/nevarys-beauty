# R2 — Droit et fiscalité camerounais appliqués à l'affiliation (LOT 04)

> **AVERTISSEMENT.** Ce document n'est **pas un avis juridique ni fiscal**. Il rassemble des textes réellement ouverts, ce qu'on en a lu, et des **questions** pour un avocat et un expert-comptable camerounais. Il ne conclut à aucune conformité. Beaucoup de textes sont des **scans** lus à l'œil, page par page, sans OCR fiable : un numéro d'article ou un chiffre doit être revérifié sur l'exemplaire du Journal officiel avant usage. Aucun numéro d'article n'est inventé : quand le scan n'est pas lisible, le document le dit.
>
> **Contexte produit retenu** : affiliation à **un seul niveau** ; **aucune commission sur le recrutement** ; **aucun droit d'entrée** ; commission future (LOT 05) sur vente **nette encaissée / livrée / validée** ; **retraits Mobile Money futurs** (LOT 06). Prérequis ouvert : **P-03** (statut des affiliés, fiscalité des commissions, conditions de rémunération) et **P-01** (données personnelles) de `docs/production/BLOCAGES.txt`. Tout versement réel reste **bloqué**.

---

## 1. Méthode, règle de comptage, hôtes bloqués

**Date de la recherche** : 2026-12-08 et 2026-12-09. **Rôle** : sous-spécialiste documentaire, lecture seule sur le dépôt (aucun fichier existant modifié, aucun commit).

**Recherches du dépôt lues d'abord, pour éviter les doublons** (elles **ne comptent pas** dans mes sources) : `docs/lot03/recherches/R6_JURIDIQUE.md` (L1 à L12), `docs/production/REGISTRE_SOURCES.txt`, `docs/production/rapports/LOT_00_BIS/RECHERCHE_BIS_S1` (loi 2024/017), `S2` (paiements), `S6` (consommation, loi 2015/018, décret 2011/1521), `LOT_00_CLOTURE/RAPPORT_C6` (questions Q17 à Q26), `DECISIONS.txt`, `BLOCAGES.txt`.

**Règle de comptage.** Une source = **un document distinct réellement ouvert**, avec un contenu exploitable lu. Un extrait de moteur de recherche n'est **jamais** compté. Une page vide, bloquée ou illisible = « non lue ». Un texte vu sur deux sites compte une fois. Je distingue trois modes de lecture :
- **[T]** texte copié par moi depuis un PDF avec couche OCR (`pdftotext`), lu directement ;
- **[S]** scan converti en images (`pdftoppm`) et **lu à l'œil par moi**, page par page ;
- **[W]** page HTML lue via l'outil WebFetch, qui renvoie une extraction faite par un petit modèle : les citations sont celles renvoyées par l'outil, non relues sur la page brute.

**Résultat honnête : 15 documents nouveaux lus** (seuil de 10 atteint), venant de **6 émetteurs** (CNIL ; Présidence de la République ; Comité ministériel UMAC ; COBAC ; BEAC ; Premier ministre) et de **4 hôtes** (cnil.fr, prc.cm, beac.int, antic.cm). Voir les limites d'indépendance au §6.

**Textes déjà comptés ailleurs mais relus ici pour citer des articles exacts** (non comptés) : AUDCG du 15/12/2010, édition Droit-Afrique hébergée par MINCOMMERCE (R6 L3) ; loi n° 2015/018 du 21/12/2015, scan MINCOMMERCE (S6 S10), pages 31 à 35 relues.

### Hôtes bloqués ou non joignables (échec de résolution DNS depuis la session, sans contournement)

| Hôte | Document visé | Conséquence |
|---|---|---|
| www.impots.cm, impots.cm (DGI) | Code général des impôts, fiches « Tout savoir sur l'IRPP », arrêté RTS 2026, circulaire d'application LF 2026 | **Aucune source DGI lue.** Compensé par les lois de finances sur prc.cm (N4, N5). |
| www.dgb.cm | Exposé des motifs LF 2026 | Non lu |
| lefisk.cm, blog.avocats.deloitte.fr, taxsummaries.pwc.com | Doctrine fiscale 2026 | Non lue (aucune doctrine fiscale lue) |
| www.minfi.gov.cm, www.dgtcfm.cm | Textes MINFI | Non lus |
| www.ftc.gov, consumer.ftc.gov | Endorsement Guides, Disclosures 101, MLM et pyramides | **Référence comparative FTC non lue** |
| www.arpp.org, www.asa.org.uk, www.gov.uk, iccwbo.org | Influence et transparence publicitaire | **ARPP, ASA, CMA, CCI non lus** |
| eur-lex.europa.eu, commission.europa.eu, www.edpb.europa.eu | ePrivacy, directive pratiques déloyales, lignes directrices EDPB | Non lus |
| www.fatf-gafi.org, www.gabac.org | GAFI, GABAC | Non lus |
| www.economie.gouv.fr (DGCCRF), ico.org.uk | Ventes pyramidales (France), PECR | Non lus |
| (déjà connus, R6) biblio.ohada.org, ohada.com, droit-afrique.com, juriafrica.com, worldbank, imf, wipo, etc. | Texte AUDCG officiel, doctrine | Non lus |

Autres limites de lecture :
- **Loi de finances 2026** (loi n° 2025/012 du 17/12/2025) : la page de la Présidence existe, mais son PDF est un fichier d'environ 107 Mo (indiqué par la page) ; il n'a **pas** été lu. **Le texte fiscal en vigueur en décembre 2026 n'est donc pas connu**, seulement ceux de 2024 et 2025 (N4, N5).
- Un premier appel CNIL a échoué sur une limite d'API (pas un hôte bloqué) ; il a été relancé avec succès.
- **Pistes issues d'extraits de moteur, NON lues, NON comptées** : arrêté du 5 janvier 2026 fixant la liste des entités habilitées à retenir TVA et AIR ; circulaire n° 008/MINFI/DGI du 2 mars 2026 ; affirmation d'un blog selon laquelle l'IGS aurait remplacé l'impôt libératoire et le régime simplifié ; Règlement CEMAC n° 01/CEMAC/UMAC/CM d'avril 2016 (anti-blanchiment, daté du 11 ou du 16 avril selon les extraits) ; Directive CEMAC 02/19-UEAC-639-CM-33 (consommateurs). À vérifier par l'expert-comptable ou l'avocat.

---

## 2. Tableau des sources lues (15 documents nouveaux)

Colonnes : **Mode** = [T], [S] ou [W] (voir §1). **Lu** = portion réellement lue. **Nature** : TO = texte officiel primaire ; DE = doctrine ou page d'autorité étrangère (comparaison seulement).

| # | Document | Émetteur / hôte | Date | Mode | Lu | Nature |
|---|---|---|---|---|---|---|
| N1 | « Cookies : solutions pour les outils de mesure d'audience » | CNIL (France) | mise à jour 04/07/2025 | W | page entière | DE |
| N2 | « Cookies et traceurs : FAQ » | CNIL | mise à jour 29/04/2026 | W | page entière (questions 9, 13, 14, 16, 17, 21) | DE |
| N3 | « Cookies et traceurs : que dit la loi ? » | CNIL | 29/09/2020 | W | page entière | DE |
| N4 | **Loi de finances 2025** (exemplaire de la Présidence, tampon « 2024/013 » et « 23 DEC 2024 », en-tête « LOI N° ____ ») | Présidence, hébergé prc.cm | 23/12/2024 (tampon) | T | extraits : art. 56, 69-70, 74 bis, 87, 92 bis, 228 ter et suivants | TO |
| N5 | **Finance Law 2024**, version anglaise certifiée (loi n° 2023/019 du 19/12/2023) | Présidence, prc.cm | 19/12/2023 | T | extraits : sections 56, 70, 92 a, 92 b, 93 a A, 93 h, 101 | TO |
| N6 | **Règlement n° 01/03-CEMAC-UMAC** portant prévention et répression du blanchiment des capitaux et du financement du terrorisme | Comité ministériel UMAC, hébergé beac.int | adopté le 28/03/2003 | S | pages 1 à 13 sur 31 (art. 1 à 19) | TO |
| N7 | **Règlement COBAC R-2005/01** relatif aux diligences des établissements assujettis (LBC/FT) | COBAC, beac.int | réuni le 01/04/2005 | S | pages 1, 3, 4 sur 21 (art. 1 à 3) | TO |
| N8 | **Lettre circulaire n° …/DGE/DSMP/2023** : restitution des transferts de fonds erronés par les PSP (le numéro est illisible sur le scan ; l'URL porte « 004 ») | BEAC, Direction des systèmes et moyens de paiement | 24/11/2023 (tampon) | S | 3 pages sur 3, en entier | TO |
| N9 | **Lettre circulaire LC/006** aux fournisseurs de services de paiement (COVID-19) | BEAC, Gouverneur | 27/03/2020 | S | 1 page sur 1 | TO |
| N10 | **Règlement de change CEMAC** (édition BEAC d'avril 2020, en anglais, adopté le 21/12/2018 ; numéro non lisible par l'OCR, un autre fichier BEAC non lu suggère « 02/18 ») | BEAC, Cellule d'études des transferts | 21/12/2018 | T | sommaire, visas, art. 4 à 6, 32 à 35 | TO |
| N11 | **Décret n° 2013/0399/PM du 27/02/2013** fixant les modalités de protection des consommateurs des services de communications électroniques | Premier ministre, scan hébergé par l'ANTIC | 27/02/2013 | S | pages 1 à 4 sur 7 (art. 1 à 11) | TO |
| N12 | **Décret n° 2012/1637/PM du 14/06/2012** fixant les modalités d'identification des abonnés et des terminaux | Premier ministre, ANTIC | 14/06/2012 | S | pages 1 à 3 sur 5 (art. 1 à 13) | TO |
| N13 | **Loi n° 2023/009 du 25/07/2023** portant charte de protection des enfants en ligne | Présidence (copie certifiée), hébergée ANTIC | 25/07/2023 | S | pages 1 à 4 sur 11 (art. 1 à 13) | TO |
| N14 | « La prospection commerciale par courrier électronique » | CNIL | page datée du 10/06/2026 | W | page entière | DE |
| N15 | « Les durées de conservation des données » | CNIL | page datée du 02/04/2026 | W | page entière | DE |

### Fiches détaillées (URL, passages réellement lus, indépendance, limites, application)

**N1. CNIL, mesure d'audience.** URL : https://www.cnil.fr/fr/cookies-solutions-pour-la-mesure-daudience. Autorité de protection des données française, indépendante du Cameroun et de NÉVARYS. Passages : l'exemption exige une finalité « strictement limitée à la seule mesure de l'audience du site », des « données statistiques anonymes uniquement », pas de « recoupement des données avec d'autres traitements ». Durée de vie des traceurs « par exemple treize mois », conservation « vingt-cinq mois » maximum : donnés comme **recommandations**, non obligatoires. *Limites* : droit français (art. 82 de la loi Informatique et Libertés, cité par la page), aucune valeur au Cameroun. *Application* : repère de bonne pratique pour mesurer les clics d'affiliation de façon agrégée.

**N2. CNIL, FAQ cookies.** URL : https://www.cnil.fr/fr/cookies-et-autres-traceurs/regles/cookies/FAQ. Passages : **question 13**, sur l'affiliation : réponse « Non » ; les traceurs servant à la facturation des opérations d'affiliation **ne sont pas exemptés**, car ces opérations « n'ont pas pour finalité exclusive de permettre ou faciliter la communication » électronique et les exemptions sont d'interprétation stricte. **Question 14** : les services de « cashback » ou « reward » sont exemptés (décision du Conseil d'État du 8 avril 2022). Question 16 (fraude) : en général non exempté, mais possible « dans certaines hypothèses particulières ». Le mot « attribution » n'apparaît pas. Conservation du choix de l'internaute : 6 mois « bonne pratique ». *Limites* : droit français ; la FAQ ne traite pas d'un lien à paramètre sans cookie. *Application* : **le point le plus utile à l'attribution** : un cookie d'affiliation est, dans la doctrine française, un traceur non exempté (consentement). Le droit camerounais est plus laconique (loi 2010/012, art. 47, R6 L6) : question 4.3.

**N3. CNIL, « que dit la loi ? ».** URL : https://www.cnil.fr/fr/cookies-traceurs-que-dit-la-loi. Passages : consentement préalable ; « ne peut pas résulter de l'acceptation de conditions générales » ; exceptions : traceurs « strictement nécessaires à la fourniture d'un service de communication en ligne expressément demandé par l'utilisateur » (authentification, panier). La loi française transpose l'article 5(3) de la directive 2002/58/CE (cité, texte non lu). *Limites* : page de 2020, sans régime de sanctions. *Application* : cadre comparatif du consentement ; cohérent avec l'art. 47 de la loi camerounaise 2010/012 (R6 L6).

**N4. Loi de finances 2025.** URL : https://www.prc.cm/files/cf/48/1f/2fe1a9841fec83a1f97992a679fc9468.pdf (PDF de 15 Mo, scan « ClearScan » avec couche OCR, 9 162 lignes ; copie certifiée de la Présidence). Le corps porte « LOI N°___ DU ___ » ; le **tampon** porte « 2024/013 » et « 23 DEC 2024 ». Texte qui ne reproduit que les articles **modifiés** : « Le reste sans changement » ; des « … » remplacent des passages. Passages lus (OCR, possibles erreurs de lecture) :
- **art. 56 (2) h** (revenus non commerciaux) : « les rémunérations des prestations de toute nature versées aux personnes physiques relevant du régime des contribuables non professionnels » ;
- alinéa **(3)**, placé sous l'article 69 dans le scan : « taux libératoire de 10 % sur le revenu imposable » pour les revenus visés à l'art. 56 (2) d, e, f et h, « ramené à 5 % pour les revenus visés à l'art. 56 (2) g » ;
- **art. 92 bis** : « Un acompte de 5 % est retenu à la source » par l'État, les collectivités, les établissements publics, les entreprises privées et certains OBNL « sur les honoraires, les commissions et les émoluments versés aux professionnels libéraux » ;
- **art. 74 bis** : déclaration annuelle récapitulative pour les contribuables non professionnels (31 octobre « pour les autres particuliers ») ;
- **art. 228 ter** (champ de la taxe sur les transferts d'argent, liste en grande partie illisible) ; le tarif est lu **0,2 %** du montant transféré ou retiré, **1 %** pour les plateformes de jeux, plus **4 FCFA** par transaction ; le numéro de l'article du tarif est lu « 228 guinquies » par l'OCR (**à vérifier**).
*Indépendance* : texte officiel primaire. *Limites* : OCR ; texte lacunaire (« … ») ; **vraisemblablement modifié par la LF 2026, non lue** ; on ne sait pas si les retraits Mobile Money d'un particulier sont dans le champ de l'art. 228 ter. *Application* : indique que la DGI a, en 2025, ciblé les « prestations de toute nature versées aux personnes physiques » non professionnelles : une commission d'affilié particulier pourrait entrer dans ce champ (question 4.2).

**N5. Finance Law 2024 (loi n° 2023/019 du 19/12/2023), version anglaise certifiée.** URL : https://www.prc.cm/files/3e/4f/04/c831b4fdd38f536904dc4656193895c9.pdf (20 Mo, 514 000 caractères de texte OCR). Passages lus :
- **Section 56 (2) (h)** : « income generated on digital platforms by individuals who sell goods, provide services or exchange or share goods on such platforms » ;
- **Section 70 (2)** : « 10 % » pour les revenus non commerciaux visés à la section 56 (2) d, e et f, « reduced to 5 % for the income referred to in Section 56 (2) h » ;
- **Section 92 b (new)** : l'impôt dû au titre de 56 (2) d, e, f « shall be deducted at source by the entity that makes the payment or the operator of the digital platform », reversé « not later than the 15th of the following month » ; la section mentionne aussi 56 (2) d, e, f, h « deducted at source by the entity making the payment » ;
- **Section 93 a A** : une retenue donne lieu à un « deduction at source certificate » généré depuis le système informatique de l'administration ;
- **Section 93 h** : définition des « non-professional taxpayers » (salaires, pensions, revenus mobiliers et fonciers, revenus passifs) ;
- **Section 101** : liste des achats et des ventes par fournisseur et client avec leur « single identification number ».
*Limites* : traduction anglaise ; OCR ; le texte français certifié n'a pas été lu ; **la définition de 56 (2) h diffère de celle de N4** (voir le tableau de triangulation). *Application* : en 2024, un particulier percevant des revenus via une plateforme numérique entrait dans un régime de **retenue à la source par le payeur**, avec taux de 5 % ; point central pour P-03.

**N6. Règlement n° 01/03-CEMAC-UMAC (2003).** URL : https://www.beac.int/wp-content/uploads/2016/10/Regl01-03-Cemac-UMAC_2003.pdf (scan, 31 pages ; lu p. 1 à 13). Comité ministériel de l'UMAC, texte primaire. Passages :
- **art. 5** : assujetti « toute personne physique ou morale qui, dans le cadre de sa profession, réalise, contrôle, ou conseille des opérations entraînant des dépôts, des échanges, des placements, des conversions ou tous autres mouvements de capitaux » dont « les sociétés de transport et de transfert de fonds » ;
- **art. 7** : le Comité ministériel (ou chaque État) peut **étendre** les obligations à toute profession exposée ;
- **art. 8** : les personnes non assujetties doivent déclarer au **Procureur de la République** les opérations dont elles ont connaissance et qui portent sur des sommes qu'elles savent susceptibles de provenir d'un crime ou délit ; le Procureur en informe l'ANIF ;
- **art. 9** : identification avant d'ouvrir un compte, par « un document officiel original en cours de validité et comportant une photographie, dont il est pris copie » ; pour les clients occasionnels, identification pour toute transaction « supérieure à un montant défini par le Comité Ministériel ou, à défaut, par l'État membre » : **le seuil n'est pas dans ce texte** ; identification requise même sous le seuil si la provenance licite n'est pas certaine ou en cas de répétition d'opérations ;
- **art. 12** : surveillance particulière des opérations importantes inhabituelles ; « vigilance particulière » pour les **transferts électroniques** ;
- **art. 13** : conservation des documents d'identité et opérations « pendant cinq ans au moins » après clôture du compte, cessation de la relation ou exécution de l'opération ;
- **art. 18** : déclaration de soupçon à l'ANIF (« Agence Nationale d'Investigation Financière », art. 25 selon les définitions de l'art. 3).
*Limites* : texte de **2003**, intitulé « blanchiment des capitaux et financement du terrorisme » ; **vraisemblablement remplacé** par le règlement de 2016 (cité dans N10, non lu) ; pages 14 à 31 non lues (sanctions, art. 25 sur l'ANIF) ; scan lu à l'œil. *Application* : cadre CEMAC de la lutte anti-blanchiment ; ne dit pas si un marchand qui verse des commissions est « assujetti » (question 5.1).

**N7. COBAC R-2005/01.** URL : https://www.beac.int/wp-content/uploads/2016/10/R-2005_01.pdf (scan, 21 pages ; lu p. 1, 3, 4). Passages : intitulé ; **art. 1 et 2** : le règlement s'applique aux « établissements de crédit », « intermédiaires en opérations de banque », « établissements de microfinance » et, à la demande d'un État, aux bureaux de change ; la COBAC en assure le contrôle ; **art. 3** : définitions (ANIF, blanchiment, clientèle occasionnelle, clientèle recommandée, client non-résident). *Limites* : 2005 ; les articles de fond (seuils, vigilance) n'ont **pas** été lus (p. 2, 5 à 21). *Application* : confirme que ce texte vise les établissements financiers, pas un marchand ; un prestataire Mobile Money agréé (R6 L11, L12) relève d'un régime plus récent non relu ici.

**N8. BEAC, lettre circulaire sur la restitution des transferts erronés.** URL : https://www.beac.int/wp-content/uploads/2023/12/Lettre-circulaire-N°-004-DGE-DSMP-2023.pdf (scan de 3 pages, lu en entier ; numéro manuscrit illisible, daté du 24/11/2023). Passages : elle institue « la procédure de demande de restitution des transferts de fonds erronés par les Prestataires des Services de Paiement » ; cas ouverts : « bénéficiaire erroné » ou « erreur dans les coordonnées du bénéficiaire » ; « le paiement ou transfert reçu est disponible seulement cinq (05) minutes » après notification ; le donneur d'ordre peut demander la restitution dans ces 5 minutes (et au-delà, avec gel limité au solde disponible) ; le prestataire du bénéficiaire gèle les fonds ; sans réaction du bénéficiaire « dans les délais de 24 heures pour les virements et paiements marchands et 48 heures pour les autres », la demande vaut acceptation ; en cas de contestation les fonds restent gelés et il faut agir en justice ; mise en œuvre « au plus tard le 31 mars 2024 » par les prestataires de paiement par téléphonie mobile ou non. *Limites* : s'adresse aux **prestataires**, pas aux marchands ; ne dit rien de la responsabilité du marchand qui envoie sur le mauvais numéro. *Application* : cadre des erreurs de retrait Mobile Money (LOT 06) : un virement vers un mauvais numéro est récupérable seulement par la procédure du prestataire, et peut être gelé ou contesté.

**N9. BEAC, lettre circulaire LC/006 (27/03/2020).** URL : https://www.beac.int/wp-content/uploads/2020/03/LC-006_A-lattention-des-fournisseurs-de-SP.pdf (1 page). Signée du Gouverneur ; elle invite les prestataires à assurer « la sécurité, la disponibilité et la fiabilité » des services de paiement, « en application des articles 18 et 19 du règlement n° 04/18/CEMAC/UMAC/COBAC », et à « réduire significativement les tarifs » pendant la crise COVID-19. *Limites* : lettre circonstancielle de 2020, sans plafond ni KYC. *Application* : peu opératoire ; elle montre que les **tarifs** des prestataires sont un sujet de régulation (frais de retrait à ne pas figer dans le code). **Source de faible utilité.**

**N10. Règlement de change CEMAC (BEAC, édition d'avril 2020, anglais).** URL : https://www.beac.int/wp-content/uploads/2020/06/REGULATION_compressed.pdf (46 pages, couche OCR médiocre). Passages : **art. 4** : toutes les opérations visées doivent respecter la réglementation CEMAC sur la lutte contre le blanchiment ; **art. 6** : les transferts, paiements et règlements d'opérations courantes vers l'étranger sont libres « subject to proof of the origin of the funds » ; **« within the limit of CFAF 1 million per month and per economic agent »**, ces opérations se font « on the basis of a simple indication of the origin of the funds, subject to their declaration to the Central Bank » ; **art. 33 et 34** : les paiements avec instruments électroniques à l'étranger sont traités comme des transferts et limités aux opérations courantes dans les seuils ; **art. 35** : ordres de transfert émis dans les 2 jours ouvrés. Les visas citent le règlement anti-blanchiment « of 11 April 2016 ». *Limites* : OCR avec erreurs ; numéro du règlement non établi ; traduction anglaise ; l'application aux paiements d'une plateforme à un affilié résidant à l'étranger n'est pas analysée. *Application* : si un affilié diaspora est payé hors CEMAC, le règlement de change s'applique ; question 5.4.

**N11. Décret n° 2013/0399/PM du 27/02/2013.** URL : https://www.antic.cm/images/stories/data/DECRETS/DECRET0399.pdf (scan, 7 pages ; lu p. 1 à 4). Texte primaire. Passages : **art. 2** : « Consentement : manifestation de volonté libre, spécifique d'un utilisateur ou d'un abonné après que celui-ci ait reçu une information claire et complète » ; « Prospection : envoi de tout message destiné à faire, directement ou indirectement, la promotion de biens, de services ou de l'image d'une personne vendant des biens ou fournissant des services » ; **art. 7 (1)** : les opérateurs et fournisseurs « veillent à la non-émission des communications électroniques à des fins de prospection sans le consentement préalable des consommateurs » ; **art. 7 (2)** : non-émission de messages « dissimulant l'identité et les coordonnées de l'émetteur » ; **art. 8 (1)** : la prospection directe est autorisée « si les coordonnées du destinataire ont été recueillies directement auprès de lui à l'occasion d'une prestation de services » ; **art. 8 (2)** : elle ne concerne que les produits ou services « fournis par le même prestataire » et un dispositif doit permettre de s'y opposer « de manière simple et sans frais » ; **art. 9** : dispositif de contrôle des communications non désirées ; **art. 11** : interdiction d'écouter ou stocker les communications sans consentement. *Limites* : le décret s'adresse aux **opérateurs et fournisseurs de services de communications électroniques**, pas expressément à un marchand en ligne ; pages 5 à 7 non lues. *Application* : renforce le cadre « consentement préalable, exception client/produits analogues, identification de l'émetteur, opposition simple » déjà lu dans la directive CEMAC (R6 L5) et la loi 2010/012 art. 48 (R6 L6) ; il vaut pour les messages (SMS) aux clients et aux affiliés.

**N12. Décret n° 2012/1637/PM du 14/06/2012.** URL : https://www.antic.cm/images/stories/data/IMG/pdf/decrets/Decret-2012-1637-PM-du-14-juin-2012.pdf (scan, 5 pages ; lu p. 1 à 3). Texte primaire pris en application de l'art. 55 de la loi 2010/013. Passages : **art. 2** : « Les opérateurs sont tenus d'identifier leurs abonnés, ainsi que les terminaux, au moment de la souscription » ; **art. 4 (1)** : pièces exigées (pièce d'identité originale et photocopie, adresse exacte, identité du terminal) ; **art. 4 (3)** : conservation « pendant dix (10) ans » des informations d'identification ; **art. 6** : l'activation d'une carte SIM suppose un abonné formellement identifié ; **art. 9** : les opérateurs veillent à ce que les données d'identification ne soient pas utilisées « à des fins de prospection commerciale » sauf exception ; **art. 11** : l'abonné peut obtenir gratuitement communication des informations le concernant. *Limites* : il s'applique aux opérateurs mobiles ; il ne dit rien des services financiers mobiles ; pages 4 et 5 non lues. *Application* : une ligne mobile est en principe rattachée à une personne identifiée par l'opérateur : cela peut servir de **contrôle** (correspondance nom du titulaire / nom de l'affilié) avant un retrait ; l'existence d'un tel contrôle côté Mobile Money n'est pas établie.

**N13. Loi n° 2023/009 du 25/07/2023, charte de protection des enfants en ligne.** URL : https://www.antic.cm/images/stories/laws/Loi-2023-009.pdf (scan de 11 pages, copie certifiée de la Présidence ; lu p. 1 à 4). Passages : **art. 2** : elle s'applique « à toutes les activités impliquant les enfants dans le cyberespace » ; **art. 3** : « Enfant : toute personne âgée de moins de dix-huit (18) ans » ; **art. 11 (2)** : le secteur privé « respecte les droits des enfants et prévoit un recours aux incidences négatives » de ses opérations, produits et services ; **art. 11 (3)** : il informe sur les sites « non éligibles aux enfants » ; **art. 12** : mesures pour réduire l'accès aux contenus portant atteinte à la dignité et à l'intégrité des enfants. *Limites* : pages 5 à 11 non lues (sanctions, texte d'application, organe) ; aucun article lu sur la publicité ou la collecte de données de mineurs. *Application* : l'âge de **18 ans** (aussi retenu par la loi 2024/017 d'après S1) conduit à exclure les mineurs du programme d'affiliation, sauf avis contraire (question 6.3).

**N14. CNIL, prospection par courrier électronique.** URL : https://www.cnil.fr/fr/la-prospection-commerciale-par-courrier-electronique. Passages : B2C : consentement préalable « libre, spécifique, éclairé et univoque » ; « l'utilisation d'une case pré-cochée est interdite » ; l'acceptation des CGV ne suffit pas ; exception pour la personne déjà cliente et des produits similaires ; l'exception ne s'applique pas si « aucune vente ou prestation de service n'a été effectuée », même en cas de création d'un compte en ligne ; chaque sollicitation doit permettre de refuser de nouveaux messages. *Limites* : droit français ; aucune mention de la preuve du consentement. *Application* : comparaison pour les relances adressées aux affiliés et aux clients attribués.

**N15. CNIL, durées de conservation.** URL : https://www.cnil.fr/fr/les-durees-de-conservation-des-donnees. Passages : « Les données personnelles ne peuvent pas être conservées indéfiniment » ; trois phases : base active, archivage intermédiaire (contentieux, obligation légale), archivage définitif ; pour de nombreux traitements la durée « n'est pas fixée par un texte » ; exemples : facturation dix ans (Code de commerce français), candidat non retenu deux ans. *Limites* : droit français ; **aucune valeur au Cameroun**. *Application* : structure en phases à reprendre pour les paramètres de rétention ; les durées camerounaises restent à fixer (loi 2024/017 art. 13 et 28, S1, durée non chiffrée).

---

## 3. Synthèse par thème, avec niveau de confiance

Niveaux : **Élevé** = texte primaire lu, formulation claire, au moins deux textes qui concordent. **Moyen** = texte primaire lu mais application incertaine ou source unique. **Faible** = scan lacunaire, texte contradictoire ou non confirmé.

### 3.1 Pyramide, boule de neige, droit d'entrée (confiance : **élevée sur le texte, moyenne sur l'application**)

- **Loi n° 2015/018, scan relu par moi (non compté)** : art. 80 h interdit de « créer, exploiter ou promouvoir un système de promotion pyramidale dans lequel un consommateur verse une participation en échange de la possibilité de percevoir une contrepartie provenant essentiellement de l'entrée d'autres consommateurs dans le système plutôt que de la vente ou de la consommation de produits ». Art. 83 (1) b : est interdit « le fait de proposer à une personne de collecter des adhésions […] en exigeant d'elle le versement d'une contrepartie quelconque et en lui faisant espérer des gains financiers résultant d'une progression du nombre de personnes recrutées ». Art. 83 (2) : dans les réseaux à recrutement en chaîne, interdit d'obtenir un « droit d'entrée » ou l'achat de matériels (formation, démonstration, vente) lorsque ce versement conduit à un paiement au profit d'autres membres. Art. 83 (3) : interdit de faire acheter un stock sans garantie de reprise d'au moins 90 % du prix.
- **Ce que cela implique pour le produit** : un schéma à un niveau, sans droit d'entrée, sans achat obligatoire de stock, sans rémunération du recrutement, avec commission sur la vente réelle, est **à l'opposé** des éléments décrits ; mais la **frontière** (par exemple un bonus de parrainage non monétaire, un « statut » obtenu en recrutant) n'est pas définie par les textes lus. Aucune jurisprudence camerounaise lue.
- **Triangulation** : une seule autorité nationale (la loi 2015/018). Les comparaisons FTC/UE n'ont pas pu être lues (hôtes bloqués). L'AUDCG (non comptée) art. 220 définit toute rémunération « variant avec le nombre ou la valeur des affaires » comme une **commission** : la définition juridique de la commission repose sur les affaires conclues, ce qui est cohérent avec une commission sur vente.

### 3.2 Statut de l'affilié : agent commercial, intermédiaire, apporteur (confiance : **moyenne ; qualification non tranchée**)

AUDCG du 15/12/2010, édition Droit-Afrique (R6 L3, relue, **non comptée**) :
- **art. 169** : l'intermédiaire de commerce est celui qui « a le pouvoir d'agir, ou entend agir, habituellement et professionnellement pour le compte d'une autre personne » afin de conclure avec un tiers un acte juridique à caractère commercial ;
- **art. 170** : « L'intermédiaire de commerce est un commerçant » (soumis aux art. 6 à 12) ;
- **art. 216** : l'agent commercial est « un mandataire professionnel chargé **de façon permanente** de négocier et, éventuellement, de conclure des contrats de vente […] sans être lié envers eux par un contrat de travail » ;
- **art. 217** : devoir de loyauté et d'information réciproques ;
- **art. 220** : toute rémunération variant avec le nombre ou la valeur des affaires est une commission ;
- **art. 224** : « La commission est acquise dès que le mandant a exécuté l'opération […] ou dès que ledit tiers a exécuté l'opération » ; payée « au plus tard le dernier jour du mois qui suit le trimestre au cours duquel elle a été acquise, sauf convention contraire » ;
- **art. 225** : le droit à la commission ne s'éteint que si le contrat avec le tiers n'est pas exécuté « en raison de circonstances imputables à l'agent » ou indépendantes du mandant ;
- **art. 228** : préavis (1, 2, 3 mois) en contrat à durée indéterminée ; **art. 229 à 231** : **indemnité compensatrice** à la fin du contrat, au minimum 1 mois de commission après la première année, 2 après la deuxième, 3 à partir de la troisième ; **art. 232** : toute clause dérogeant au détriment de l'agent est réputée non écrite (renvoi aux art. 186 à 189).

Lecture documentaire : un affilié qui partage occasionnellement un lien n'est pas évidemment un mandataire « permanent » qui « négocie » ; mais si le programme est structuré, durable et si l'affilié agit « habituellement », l'art. 169 pourrait s'appliquer, avec ses conséquences (qualité de commerçant, art. 170 ; indemnité de fin de contrat, art. 229 à 231 ; commission acquise, art. 224). **C'est la question la plus lourde de P-03.** *Limites* : édition privée (non officielle) ; l'article 30 de la même édition définit l'« entreprenant » (régime simplifié du commerçant personne physique), dont la portée pour un affilié n'est pas analysée ici. Loi 2015/018 art. 23 (S6 C8) : un réseau peut « s'appuyer sur des intermédiaires de commerce » ; le mandat peut être verbal (AUDCG art. 176).

### 3.3 Fiscalité des commissions versées à des particuliers (confiance : **faible à moyenne**)

Faits lus (N4, N5) :
- **LF 2024 (N5)** : les revenus « générés sur des plateformes numériques » par des particuliers sont rangés parmi les bénéfices non commerciaux (section 56 (2) h) ; impôt par **retenue à la source** par le payeur ou l'opérateur de la plateforme (section 92 b, **nouvelle**), reversement avant le 15 du mois suivant ; taux de **5 %** pour 56 (2) h (section 70 (2)) contre **10 %** pour d, e, f ; certificat de retenue (section 93 a A).
- **LF 2025 (N4)** : le même alinéa 56 (2) h est lu avec un **autre contenu** : « les rémunérations des prestations de toute nature versées aux personnes physiques relevant du régime des contribuables non professionnels » ; le taux libératoire de 10 % vise d, e, f **et h**, et 5 % vise g. Art. 92 bis : acompte de 5 % sur honoraires et commissions versés à des professionnels libéraux.
- **LF 2026 : non lue.** Les pistes (arrêté du 5 janvier 2026, circulaire du 2 mars 2026, IGS remplaçant l'impôt libératoire) ne sont que des extraits de moteur.

**Ce qu'on ne peut pas affirmer** : que les commissions de NÉVARYS à ses affiliés soient soumises à une retenue, ni à quel taux ; ni si NÉVARYS serait « l'entité qui paie » tenue de retenir ; ni la TVA : seul l'article MINCOMMERCE non daté sur la TVA des plateformes (S9, S6 C14) a été lu avant, et il ne donne ni taux ni seuil. Les durées d'archivage fiscal ne sont pas lues. Taxe sur les transferts d'argent (N4, 0,2 % lu, champ illisible) : à faire confirmer pour les retraits.

**Triangulation** : deux lois de finances successives de la même autorité (Présidence), qui **divergent** sur le contenu de la même lettre h. Aucune source DGI lue. Autorité non indépendante ; ne pas s'appuyer sur ces articles sans l'expert-comptable.

### 3.4 Prospection et messages (confiance : **moyenne à élevée sur le principe**)

Textes concordants lus : décret 2013/0399, art. 7 et 8 (N11) ; directive CEMAC art. 6 (R6 L5) ; loi 2010/012 art. 48 (R6 L6) ; loi 2010/021 art. 7 et décret 2011/1521 art. 6 (3) (S6 C7). Principe : consentement préalable, exception « client existant / produits du même prestataire » avec opposition simple et gratuite, identité de l'émetteur obligatoire. Comparaison : CNIL N14 (même architecture). *Limites* : N11 vise les opérateurs ; la directive CEMAC vise les systèmes automatisés ; le statut d'un SMS d'un marchand à ses affiliés (relation contractuelle, non « client ») est non tranché.

### 3.5 Cookies, traceurs et attribution (confiance : **moyenne ; autorité nationale unique**)

- Au Cameroun : loi 2010/012 art. 47 (R6 L6) : stocker ou accéder à des informations dans un terminal « ne peut se faire qu'avec son consentement préalable ». Aucun texte camerounais lu ne définit d'exception pour un traceur d'attribution.
- Comparaison : CNIL N2 (question 13) : un traceur d'affiliation n'est **pas exempté** ; N2 (question 14) : un service de cashback/reward l'est selon le Conseil d'État français ; N3 : consentement préalable, sauf traceur « strictement nécessaire » demandé par l'utilisateur.
- **Triangulation** : trois documents concordent sur le principe, mais deux sont des pages CNIL de la même autorité étrangère ; l'autorité nationale (art. 47) est unique et lue en R6. Confiance moyenne.

### 3.6 Données personnelles de l'affilié (P-01) (confiance : **moyenne** ; voir S1 pour la loi 2024/017)

Rien de nouveau lu sur la loi 2024/017 elle-même. Nouveautés : N12 (art. 9 : les données d'identification des abonnés ne servent pas à la prospection) et N15 (méthode des phases de conservation). **Le référentiel camerounais des durées reste non trouvé** (S1 C10). Quant aux durées « 10 ans » lues (décret 2011/1521 art. 8 et 22, R6 L8 ; loi 2010/012 art. 29 et 46, R6 L6 ; décret 2012/1637 art. 4 (3), N12) et « 5 ans » lues (règlement 01/03 art. 13, N6, uniquement pour les personnes assujetties), elles visent des objets différents et ne s'appliquent pas automatiquement aux données d'un affilié.

### 3.7 Mobile Money, KYC, anti-blanchiment, retraits (confiance : **moyenne sur le cadre, faible sur les seuils**)

- Le règlement 04/18 (R6 L11) réserve les services de paiement aux prestataires agréés ; les agréments Mobile Money sont confirmés par la BEAC (R6 L12).
- N6 : l'identification des clients passe par une pièce officielle avec photographie ; **les seuils sont fixés par le Comité ministériel ou par l'État** et **ne sont pas dans le texte lu** ; vigilance particulière pour les transferts électroniques (art. 12) ; conservation 5 ans (art. 13) ; les non-assujettis doivent déclarer au Procureur les sommes qu'ils savent suspectes (art. 8).
- N7 : la COBAC vise les établissements financiers, pas un marchand.
- N8 : les erreurs de destinataire se traitent par la procédure du prestataire (5 minutes, 24 h/48 h, gel).
- N10 : les paiements vers l'étranger relèvent du règlement de change ; 1 million de FCFA par mois et par agent économique sur simple indication d'origine, avec déclaration.
- N12 : les lignes mobiles sont rattachées à une identité d'abonné ; conservation 10 ans par l'opérateur.
- **Non trouvés** : plafonds et frais MTN et Orange (R2 S2) ; seuil d'identification occasionnelle ; texte anti-blanchiment de 2016 ; textes COBAC d'application récents.
- **Triangulation** : BEAC/UMAC/COBAC sont une même sphère institutionnelle ; aucune source indépendante lue.

### 3.8 Transparence publicitaire et influence (confiance : **faible** ; comparaison non lue)

FTC, ARPP, ASA : **hôtes bloqués, non lus**. Seuls textes camerounais disponibles (R6 L7, loi 2006/018) : section 28 (1) « Advertising messages must be easily identifiable » ; section 34 (publicité trompeuse) ; loi 2015/018 art. 80 k (affirmer faussement qu'un produit guérit des maladies), art. 80 n (« gratuit »), art. 81 d (publicité trompeuse : « affirmations […] fausses ou susceptibles d'induire en erreur » sur composition, utilité, etc.) et art. 82 (omissions trompeuses : informations substantielles, identité du professionnel « pour le compte duquel il agit »), relus par moi. Aucun texte camerounais lu n'impose la **mention « lien affilié / partenariat »** ; elle découle, par interprétation, de l'obligation d'identifier le message publicitaire (loi 2006/018) et de l'omission trompeuse (art. 82 (3) : un professionnel qui n'indique pas « sa véritable intention commerciale »). Les extraits de moteur sur le FTC (obligation de divulguer un « material connection ») ne sont pas des lectures.

### 3.9 Mineurs (confiance : **moyenne**)

N13 : « enfant » = moins de 18 ans ; la loi s'applique à toutes les activités impliquant les enfants dans le cyberespace ; obligations générales du secteur privé (art. 11 à 13, lus). Le reste (sanctions, textes d'application) n'a pas été lu.

---

## 4. Questions précises pour un avocat et un expert-comptable camerounais

Chaque question renvoie, quand c'est possible, à un article **lu** (source entre parenthèses). Les numéros viennent des textes lus ; à revérifier sur le Journal officiel.

### 4.1 Statut des affiliés (P-03) : avocat

1. L'affilié, personne physique qui partage un lien et perçoit une commission sur vente, est-il un **intermédiaire de commerce** (AUDCG art. 169), un **agent commercial** (art. 216, « de façon permanente »), un simple **apporteur d'affaires** non commerçant, un travailleur indépendant ou un salarié ? Quels critères (permanence, négociation, exclusivité, contrôle) retiennent les juridictions camerounaises ?
2. Si l'art. 170 s'applique (« l'intermédiaire de commerce est un commerçant »), l'affilié doit-il être **immatriculé au RCCM** ou déclaré comme **entreprenant** (AUDCG art. 30) avant de percevoir une commission ? À partir de quel seuil de gains ou de fréquence ?
3. Si l'affilié est agent commercial : l'**indemnité compensatrice** (art. 229 à 231) et le **préavis** (art. 228) s'appliquent-ils à un contrat d'affiliation en ligne résiliable à tout moment ? Peut-on structurer le contrat pour les écarter (art. 232 : clauses dérogatoires réputées non écrites) ?
4. Le mandat doit-il être écrit (AUDCG art. 176 : écrit ou verbal) ? Quelles clauses minimales : taux, assiette, date d'acquisition (art. 224), durée, loyauté et information (art. 217), confidentialité (art. 219) ?
5. Peut-on **suspendre** un affilié en gardant les commissions « acquises » (art. 224) mais non payées ? Dans quels cas le droit à la commission s'éteint-il (art. 225) : vente annulée, refusée, remboursée, retournée ?
6. **Compensation** d'une commission versée à tort avec des commissions futures (DEC-280) : licite sans accord écrit préalable ?
7. **Interdiction du schéma pyramidal** (loi 2015/018 art. 80 h et 83) : un schéma à un niveau, sans droit d'entrée, sans stock obligatoire, sans rémunération du recrutement, est-il hors champ ? Un **bonus non monétaire** (badge, accès à un statut, avantage en nature) lié au nombre de personnes parrainées est-il une « contrepartie » au sens de l'art. 83 (1) b ? Quelle est la sanction (art. 91, S6 C10) et qui contrôle ?
8. Le **parrainage historique en points** (DEC-233) cumulé avec l'affiliation : y a-t-il un risque de qualification pyramidale si le même client génère points et commission ?
9. Un **mineur de moins de 18 ans** (loi 2023/009 art. 3 ; loi 2024/017) peut-il être affilié ? Faut-il un représentant légal ?
10. Quelles **obligations d'enregistrement ou de déclaration** NÉVARYS a-t-elle envers l'administration du commerce pour un site marchand avec réseau de distribution (loi 2015/018 art. 27 (3), S6 C9) et un réseau d'intermédiaires (art. 23) ?

### 4.2 Fiscalité : expert-comptable

1. **Retenue à la source** : NÉVARYS est-elle « l'entité qui effectue le paiement » tenue de retenir sur les commissions versées à des affiliés particuliers (LF 2024, section 92 b ; LF 2025, art. 92 bis) ? À quel taux et sur quelle base (brute ou nette de remboursements) ? La **LF 2026** modifie-t-elle ces règles ?
2. La lettre **h** de l'art. 56 (2) a changé de contenu entre la LF 2024 (« revenus sur plateformes numériques ») et la LF 2025 (« rémunérations des prestations de toute nature versées aux personnes physiques » non professionnelles) : quel est le texte **en vigueur** pour une commission d'affilié ? Impôt libératoire de 10 % ou 5 % ? Remplacé par l'**IGS** ?
3. L'affilié doit-il avoir un **numéro d'identifiant unique (NIU)** pour être payé ? Que faire s'il n'en a pas (taux majoré ? refus de paiement ?).
4. Quelles **pièces** NÉVARYS doit-elle remettre (certificat de retenue, section 93 a A) et déposer (déclaration mensuelle avant le 15) ? Quelle **durée d'archivage fiscal** ?
5. **TVA** : les commissions versées aux affiliés sont-elles dans le champ ? Qui facture et qui reverse ? L'article MINCOMMERCE sur la TVA des plateformes e-commerce s'applique-t-il à NÉVARYS (vendeur direct) ou aux affiliés ? Taux, seuils, régimes (IGS, entreprenant).
6. **Taxe sur les transferts d'argent** (LF 2025, art. 228 ter et suivants ; 0,2 % + 4 FCFA lus) : qui la supporte pour un retrait Mobile Money d'affilié, NÉVARYS ou le bénéficiaire ? Entre-t-elle dans le montant « net payé » affiché à l'affilié ?
7. **Traitement comptable** (AUDCIF, durée de conservation non lue) : commission « acquise » vs « payée » ; provision pour commissions sur ventes encore annulables ; justificatifs à conserver.
8. Facture de l'affilié : un particulier non immatriculé peut-il émettre une pièce valable ? NÉVARYS peut-elle émettre un **bordereau de commissions** à la place ?

### 4.3 Contrat d'affiliation et mentions

1. Langue : le contrat et les conditions doivent-ils être **bilingues** (loi-cadre 2011/012 art. 6 et 13, R6 P-05) ?
2. Quelles **mentions de transparence** imposer aux affiliés : « lien affilié », « publicité », « je perçois une commission » ? Quel texte camerounais les impose, au-delà de l'identifiabilité du message (loi 2006/018) et de l'omission trompeuse (loi 2015/018 art. 82) ? Qui est responsable d'une allégation fausse de l'affilié : l'affilié, NÉVARYS, les deux ?
3. **Allégations santé et beauté** : un affilié peut-il écrire « soigne », « guérit » (loi 2015/018 art. 80 k) ? Quelle liste d'allégations autorisées fournir (MINSANTE, ANOR) ?
4. **Responsabilité solidaire** de NÉVARYS pour les messages envoyés par l'affilié (SMS, WhatsApp) : consentement préalable (décret 2013/0399 art. 7 ; directive CEMAC art. 6) ; qui est « l'émetteur » ?
5. Clause de **juridiction** et de règlement des litiges ; arbitrage OHADA applicable à un contrat avec un particulier ?

### 4.4 Données personnelles de l'affilié et du client attribué (P-01)

1. Quelle **base légale** pour collecter l'identité, le téléphone Mobile Money et la pièce d'identité d'un affilié (loi 2024/017 art. 9 : consentement ; exécution du contrat non listée expressément, S1 C5) ? Autorisation préalable (art. 19) pour ce traitement ?
2. **Durées de conservation** par catégorie (contrat, commissions, retenues, KYC, journaux de clics, consentements) : existe-t-il un référentiel (art. 13 et 28) ? Que retenir en attendant : 5 ans (règlement 01/03 art. 13, si NÉVARYS n'est pas assujettie : non applicable) ? 10 ans (décret 2011/1521 art. 8 et 22 ; loi 2010/012 art. 29 et 46) ?
3. L'**attribution** d'une vente à un affilié par un **cookie ou un paramètre de lien** exige-t-elle un consentement (loi 2010/012 art. 47) ? Existe-t-il une exception pour un traceur « strictement nécessaire » ? Un cookie de panier qui stocke l'identifiant d'affilié est-il couvert ? L'attribution **sans cookie** (code saisi par le client, lien à paramètre lu côté serveur) échappe-t-elle à l'art. 47 ?
4. Le client attribué peut-il voir son nom, son téléphone ou son adresse communiqués à l'affilié ? (Position retenue : aucune donnée nominative, S1 O5 ; confirmer l'art. 41.)
5. **Transfert** de données vers un prestataire étranger (SMS, Mobile Money, hébergement) : autorisation (art. 32) ?
6. Le Mobile Money relève-t-il des « transactions bancaires » dont le traitement est interdit sans autorisation (loi 2024/017 art. 48.2, S1 C13) ?
7. L'**Autorité de protection** est-elle en place (R6 L9, non vérifié) ? Procédure réelle d'autorisation ?

### 4.5 Retrait Mobile Money, KYC et seuils (LOT 06)

1. Le versement de commissions à des affiliés par Mobile Money fait-il de NÉVARYS un **assujetti** au règlement anti-blanchiment (règlement 01/03 art. 5 ; texte de 2016 ?) ou seulement un client d'un prestataire agréé ? Un agrégateur (Notch Pay, S2) porte-t-il l'obligation KYC ?
2. Quel est le **seuil** d'identification pour une opération occasionnelle fixé par le Comité ministériel ou par le Cameroun (règlement 01/03 art. 9 : montant « défini par le Comité Ministériel ou, à défaut, par l'État membre ») ? Les **plafonds et frais** MTN et Orange en vigueur ?
3. Quelles **pièces** exiger de l'affilié avant le premier retrait (pièce d'identité, justificatif) ? Quelle conservation ? À quel moment (inscription ou premier retrait) ?
4. Quelle **procédure en cas d'erreur de destinataire** : NÉVARYS est-elle responsable du virement envoyé au mauvais numéro (BEAC LC 2023, 5 minutes, 24 h/48 h, gel) ? Doit-elle confirmer le nom du titulaire avant l'envoi ?
5. **Affilié résidant à l'étranger** : le règlement de change (art. 6 : 1 million de FCFA par mois et par agent économique, avec déclaration) s'applique-t-il ? Faut-il refuser les paiements vers des numéros étrangers ?
6. Obligation de **déclaration de soupçon** ou de signalement au Procureur (règlement 01/03 art. 8) si un gain d'affilié paraît frauduleux ?
7. Fractionnement de retraits pour passer sous un seuil : doit-on le bloquer (art. 9 : identification en cas de répétition d'opérations) ?

---

## 5. Conséquences techniques à prévoir dans les LOT 04 / 05 (non juridiques, prudentes)

Ces choix n'anticipent **aucune** réponse des juristes. Ils gardent les options ouvertes. Tous les chiffres sont des **paramètres configurables**, jamais des constantes dans le code.

**5.1 Absence de rémunération sur le recrutement (art. 80 h, 83 de la loi 2015/018)**
- **Un seul niveau** : aucun champ de parrain, de filleul ou de hiérarchie d'affiliés ouvrant droit à rémunération ; aucune table liant deux affiliés avec un taux.
- Le moteur de commission n'accepte comme événement générateur qu'une **ligne de commande** (vente nette validée). Aucun événement « inscription d'affilié » ne peut créer d'écriture financière. **Test automatisé** : l'inscription, l'activation ou le parrainage d'un affilié génère **zéro** écriture au grand livre.
- **Aucun droit d'entrée**, aucun achat obligatoire de kit, de stock ou de formation payante ; aucun palier de statut lié au nombre de personnes recrutées.
- Journal de **décision de politique** : toute évolution de la grille de commissions est versionnée et horodatée, avec relecture juridique requise avant publication.

**5.2 Statut et contrat (P-03)**
- Champ « statut déclaré » (particulier, entreprenant, commerçant immatriculé) et « NIU / numéro RCCM » **facultatifs et paramétrables**, sans présumer de l'obligation.
- **Contrat d'affiliation versionné** : version acceptée, date et heure, identifiant, empreinte du texte, bilingue (français et anglais). Acceptation journalisée en ajout seul.
- Commission **acquise** distincte de commission **payable** : trois états au moins (en attente, acquise, payable), alignés sur « vente nette encaissée, livrée, validée » ; délai de validation paramétrable. Aucun paiement tant que P-03 n'est pas levé.
- Suspension : blocage des **nouvelles** attributions, historique et droits acquis conservés (DEC-281) ; aucune suppression d'écritures.

**5.3 Fiscalité**
- Chaque écriture de commission garde : **montant brut**, **retenue** (taux et base paramétrables, par défaut vide), **net payable**, référence de la règle fiscale appliquée et sa version. Aucun taux (5 %, 10 %, TVA, 0,2 %) codé en dur.
- Champs pour le **NIU**, pour un **certificat de retenue** (numéro, date) et pour un relevé annuel par affilié, **inactifs** tant que l'expert-comptable n'a pas répondu.
- Rapport de **commissions par période** exportable pour la comptabilité et les déclarations (mensuelles).

**5.4 Minimisation et rétention (P-01)**
- À l'inscription : nom, téléphone, pays/ville ; **pièce d'identité et justificatifs seulement au seuil de retrait** (à décider avec l'avocat), stockés séparément et chiffrés.
- Aucune donnée nominative de client transmise à l'affilié : **statistiques agrégées** (clics, ventes, commissions).
- Rétention par **classe** dans une table de paramètres : contrat, pièces fiscales, grand livre des commissions, KYC, consentements, journaux de clics, journaux de sécurité. Valeurs fixées **après avis**. Structure à phases (active, intermédiaire, archive) inspirée de la CNIL (N15), **sans en reprendre les durées**.
- **Purge ou anonymisation traçable**, jamais silencieuse ; blocage de la purge si un litige ou un contrôle est ouvert.

**5.5 Attribution et traceurs (art. 47 de la loi 2010/012 ; CNIL N2 q. 13)**
- **Aucun traceur non essentiel avant consentement** : le cookie d'affiliation est traité comme **non essentiel** par défaut ; si le consentement est refusé, l'attribution doit rester possible par un **autre moyen** ne stockant rien dans le terminal (code d'affilié saisi par le client à la commande, ou paramètre de lien lu côté serveur à l'instant de la commande), **sous réserve** de la réponse à la question 4.4.3.
- Le lien d'affiliation ne contient **aucune donnée personnelle** ; l'identifiant d'affilié est un jeton opaque.
- Journal des clics **pseudonymisé** (pas d'adresse IP en clair au-delà de la détection de fraude, durée courte paramétrable) ; pas de recoupement avec d'autres traitements (N1).
- Registre des consentements (date, version du texte, finalité) ; retrait aussi simple que l'octroi.

**5.6 Messages et transparence**
- Gabarits de SMS et de messages **avec identité de l'émetteur et moyen d'opposition simple et gratuit** (décret 2013/0399 art. 7 et 8) ; liste d'opposition ; consentement distinct, **non pré-coché** (comparaison N14), silence jamais valant consentement (décret 2011/1521 art. 6 (3), R6 L8).
- **Kit d'affilié** : bandeau et gabarits portant une mention **« lien affilié, commission perçue »** (libellé à valider), message identifiable comme publicitaire (loi 2006/018 section 28, R6 L7) ; **bibliothèque d'allégations validées**, sans « guérit », « soigne » (loi 2015/018 art. 80 k) et sans « gratuit » trompeur (art. 80 n).
- Page publique « Comment fonctionne l'affiliation » : aucune commission sur le recrutement, aucun frais d'entrée, la commission est versée sur vente validée.

**5.7 Retraits Mobile Money (LOT 06, aucun retrait réel avant avis)**
- Seuil minimum, plafond par jour et par mois, frais : **paramètres** ; aucun chiffre MTN/Orange non sourcé.
- **Vérification du numéro** avant le premier retrait (confirmation par code, rapprochement nom/titulaire si l'agrégateur le permet) ; changement de numéro soumis à contrôle renforcé (DEC-279).
- Statuts de décaissement : en attente, envoyé, en cours, terminé, échoué, **contesté/gelé**, **restitué** (cas de la lettre circulaire BEAC N8) ; ne jamais promettre l'irrévocabilité ; référence unique par ligne pour éviter les doublons.
- **Pays du numéro** enregistré ; blocage par défaut des numéros hors CEMAC jusqu'à avis (N10).
- Détection du **fractionnement** (retraits répétés sous un seuil) et signalement interne ; journal immuable, double approbation (DEC-278).

**5.8 Mineurs**
- Déclaration d'âge (18 ans révolus) à l'inscription ; refus des mineurs en attendant l'avis (N13 art. 3).

---

## 6. Limites et triangulation

**Limites générales**
1. **Pas d'avis juridique ni fiscal.** Aucune conclusion de conformité.
2. **Aucune source DGI ni MINFI lue** (hôtes bloqués) ; la **LF 2026 n'est pas lue**. Les conclusions fiscales reposent sur deux lois de finances (2024, 2025) lues par OCR, qui divergent entre elles.
3. **Indépendance faible** : sur 15 documents, 10 sont des textes officiels primaires (Présidence, UMAC, COBAC, BEAC, Premier ministre) ; 5 sont des pages de la **CNIL**, autorité étrangère (comparaison, non transposable). **Aucune doctrine, article universitaire, presse spécialisée ni source de syndicat ou d'association camerounaise lue.** Les références comparatives FTC, ARPP, ASA, EDPB, ePrivacy n'ont **pas** été lues : le §3.8 est donc faible.
4. **Scans** : N6, N7, N8, N9, N11, N12, N13 lus à l'œil sans OCR ; lectures partielles (N6 p. 1 à 13 sur 31 ; N7 p. 1, 3, 4 sur 21 ; N11 p. 1 à 4 sur 7 ; N12 p. 1 à 3 sur 5 ; N13 p. 1 à 4 sur 11). **N4, N5, N10 sont de l'OCR** : erreurs possibles (par exemple « guinquies » pour un numéro d'article).
5. **Textes antérieurs ou probablement remplacés** : N6 (2003) remplacé vraisemblablement par le règlement de 2016 (non lu) ; N7 (2005).
6. **Seuils KYC**, plafonds MTN/Orange, durée comptable AUDCIF : toujours non trouvés.
7. Le **numéro** de la lettre circulaire N8 est illisible ; l'URL porte « 004 » ; le **numéro** du règlement de change N10 n'est pas établi.
8. Les pages CNIL sont extraites par WebFetch (mode [W]).

**Triangulation des conclusions majeures**

| Conclusion | Sources | Statut |
|---|---|---|
| Interdiction de la promotion pyramidale, de la boule de neige, du droit d'entrée et de la rémunération du recrutement | Loi 2015/018 art. 80 h, 83 (relue) ; AUDCG art. 220 (commission = fonction des affaires, non comptée) | **Autorité unique** (loi 2015/018) ; comparatif FTC/UE non lu. Justification : c'est le seul texte camerounais lu qui traite du sujet. |
| Qualification possible de l'affilié en agent commercial / intermédiaire, avec indemnité de fin de contrat | AUDCG art. 169, 170, 216, 224, 225, 229 à 231 (non compté) ; loi 2015/018 art. 23 (S6) | **Autorité unique** (AUDCG, édition privée) ; texte officiel OHADA non lu |
| Consentement préalable à la prospection, exception client/produits analogues, opposition simple | Décret 2013/0399 art. 7 et 8 (N11) ; directive CEMAC art. 6 (R6) ; loi 2010/012 art. 48 (R6) ; loi 2010/021 art. 7 (S6) ; CNIL N14 | **4 textes camerounais ou CEMAC convergents** + 1 comparatif |
| Consentement pour tout traceur non essentiel ; l'affiliation n'est pas exemptée en droit français | Loi 2010/012 art. 47 (R6) ; CNIL N2, N3 | Autorité nationale **unique** ; 2 pages de la même autorité étrangère |
| Retenue à la source sur les revenus de particuliers (plateformes ou prestations) | N5 (LF 2024) ; N4 (LF 2025) | **Deux textes d'une même autorité, divergents**, aucune source DGI ; **confiance faible** |
| Erreur de destinataire Mobile Money : restitution par le prestataire en 5 min / 24 h / 48 h | N8 | **Autorité unique** (BEAC) |
| Seuil d'identification KYC fixé hors du règlement | N6 art. 9 ; R6 L11 art. 57 | 2 textes de la même sphère (UMAC/CEMAC) ; seuil **non trouvé** |
| Paiements vers l'étranger : 1 million de FCFA par mois et par agent, avec déclaration | N10 art. 6 | **Autorité unique** (BEAC), OCR |
| Âge de 18 ans pour l'« enfant » | N13 art. 3 ; loi 2024/017 (S1) | 2 textes concordants |

---

## 7. Résumé chiffré

- **15 documents nouveaux lus** (6 émetteurs, 4 hôtes) : 10 textes officiels camerounais ou CEMAC, 5 pages CNIL (comparaison). **Hôtes bloqués** : impots.cm, ftc.gov, consumer.ftc.gov, arpp.org, asa.org.uk, gov.uk, eur-lex.europa.eu, commission.europa.eu, edpb.europa.eu, fatf-gafi.org, gabac.org, dgb.cm, lefisk.cm, blog.avocats.deloitte.fr, taxsummaries.pwc.com, minfi.gov.cm, dgtcfm.cm, economie.gouv.fr, ico.org.uk, iccwbo.org.
- **LF 2026 non lue** ; aucune source DGI lue.

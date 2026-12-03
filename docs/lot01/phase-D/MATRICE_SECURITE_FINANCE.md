# LOT 01 — Phase D — Matrice sécurité et finance (simulée ; arbitrages aux lots 02–06)

| Contrôle | Simulé dans le prototype | Reste à décider / implémenter |
|---|---|---|
| Consultation ≠ annulation | lien = lecture seule ; annulation exige l'appareil d'origine ou une vérification | canal de vérification réel, récupération contrôlée (LOT 02) |
| 4 derniers chiffres | refusés seuls (testé) | — |
| Lien : expiration, révocation, confidentialité | 7 jours (exemple), révocable, jeton non prédictible, rien de personnel dans l'URL | durée définitive, journaux/référents (LOT 02) |
| Anti-abus, idempotence, concurrence stock | plafond 3 actives/numéro, message neutre, clé d'idempotence, refus du second client | seuils réels, verrous base de données (LOT 02/03) |
| Attribution | origine, attribution et saisie assistée séparées ; WhatsApp conserve l'attribution ; attribution manuelle réservée à une permission | conflits, règles (LOT 04) |
| Commission | nette hors livraison, après remises/remboursements ; disponible après encaissement + livraison + validation ; taux d'exemple 10 % | taux, seuils, délais, double validation (LOT 05) |
| Retrait | montant bloqué à la demande, anti-double clic, pas d'auto-approbation, échec/refus/à vérifier, ajustement après versement | prestataire, rapprochement, plafonds (LOT 06) |
| Séparation des permissions (petite équipe) | rôles distincts simulés ; interdiction d'approuver sa propre demande | contrôles compensatoires proposés : un seul approbateur ≠ demandeur, revue périodique du journal par le propriétaire, plafond de montant avant double validation |
| PIN Mobile Money | jamais demandé | — |
| Paiement à la livraison | non activé | — |

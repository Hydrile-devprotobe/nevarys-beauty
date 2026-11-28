"""NÉVARYS BEAUTY — boutique publique. Aucune route staff ici."""

from django.urls import include, path

from boxes import views as box_views
from contents import views as contents_views
from core import api_mobile
from core import views as core_views
from customers import api as api_client
from giftcards import views as cartes_views
from loyalty import views as fidelite_views
from messaging import views as messaging_views
from promotions import views as promo_views
from reviews import views as avis
from storefront import achat, api, apres_vente, legal, views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("boutique/", views.boutique, name="boutique"),
    path("collections/", views.collections, name="collections"),
    path("collection/<slug:slug>/", views.collection, name="collection"),
    path("produit/<slug:slug>/", views.produit, name="produit"),
    path("medias/", include("media.urls")),
    path("compte/", include("customers.urls")),
    path("assistant/", include("assistant.urls")),
    path("promotions/", promo_views.liste, name="promotions"),
    path("promotions/<slug:slug>/", promo_views.detail, name="promotion"),
    path("panier/code/", promo_views.code, name="panier_code"),
    path("coffrets/", box_views.coffrets, name="coffrets"),
    path("coffrets/<slug:slug>/", box_views.coffret, name="coffret"),
    path("box/", box_views.liste_box, name="box_liste"),
    path("box/<slug:slug>/", box_views.box, name="box_detail"),
    path("box/<slug:slug>/configurer/", box_views.configurer, name="box_configurer"),
    path("box/<slug:slug>/abonner/", box_views.abonner, name="box_abonner"),
    path("abonnement/recapitulatif/", box_views.recapitulatif, name="abonnement_recap"),
    path("conseils/", contents_views.liste, name="conseils"),
    path("conseils/<slug:slug>/", contents_views.detail, name="conseil"),
    path("conseils/<slug:slug>/video/", contents_views.video, name="conseil_video"),
    path("faq/", contents_views.faq, name="faq"),
    path("a-propos/", contents_views.a_propos, name="a_propos"),
    path("contact/", messaging_views.contact, name="contact"),
    path("contact/<str:jeton>/", messaging_views.contact_suivi, name="contact_suivi"),
    path("contact/<str:jeton>/piece/<int:pk>/", messaging_views.contact_piece, name="contact_piece"),
    path("compte/messagerie/", messaging_views.messagerie, name="compte_messagerie"),
    path("compte/messagerie/nouvelle/", messaging_views.nouvelle, name="compte_message_nouveau"),
    path("compte/messagerie/piece/<int:pk>/", messaging_views.piece, name="compte_piece"),
    path("compte/messagerie/<int:pk>/", messaging_views.conversation, name="compte_conversation"),
    path("compte/notifications/", messaging_views.notifications, name="compte_notifications"),
    path("compte/notifications/<int:pk>/", messaging_views.notification, name="compte_notification"),
    path("cartes-cadeaux/", cartes_views.catalogue, name="cartes_cadeaux"),
    path("cartes-cadeaux/<int:montant>/", cartes_views.personnaliser, name="carte_personnaliser"),
    path("panier/carte/", cartes_views.panier_carte, name="panier_carte"),
    path("compte/cartes-cadeaux/", cartes_views.mes_cartes, name="compte_cartes"),
    path("compte/cartes-cadeaux/<str:reference>/", cartes_views.carte, name="compte_carte"),
    path("compte/fidelite/", fidelite_views.club, name="fidelite"),
    path("compte/fidelite/historique/", fidelite_views.historique, name="fidelite_historique"),
    path("compte/fidelite/niveaux/", fidelite_views.niveaux, name="fidelite_niveaux"),
    path("compte/fidelite/recompenses/", fidelite_views.recompenses, name="fidelite_recompenses"),
    path("compte/fidelite/recompenses/<int:pk>/", fidelite_views.recompense, name="fidelite_recompense"),
    path("compte/parrainage/", fidelite_views.parrainage, name="parrainage"),
    path("compte/parrainage/historique/", fidelite_views.parrainage_historique, name="parrainage_historique"),
    path("parrainage/<str:code>/", fidelite_views.invitation, name="parrainage_invitation"),
    path("compte/fidelite/utiliser/", fidelite_views.utiliser, name="fidelite_utiliser"),
    path("compte/abonnements/", box_views.liste_compte, name="compte_abonnements"),
    path("compte/abonnements/<int:pk>/", box_views.detail_compte, name="compte_abonnement"),
    path("compte/abonnements/<int:pk>/confirmation/", box_views.confirmation, name="compte_abonnement_confirmation"),
    path("compte/abonnements/<int:pk>/payer/", box_views.payer, name="compte_abonnement_payer"),
    path("compte/abonnements/<int:pk>/suspendre/", box_views.suspendre, name="compte_abonnement_suspendre"),
    path("compte/abonnements/<int:pk>/reprendre/", box_views.reprendre, name="compte_abonnement_reprendre"),
    path("compte/abonnements/<int:pk>/resilier/", box_views.resilier, name="compte_abonnement_resilier"),
    path("compte/abonnements/<int:pk>/modifier/", box_views.modifier, name="compte_abonnement_modifier"),
    path("panier/", achat.panier, name="panier"),
    path("panier/ajouter/", achat.panier_ajouter, name="panier_ajouter"),
    path("panier/modifier/", achat.panier_modifier, name="panier_modifier"),
    path("commande/", achat.commande, name="commande"),
    path("commande/retour/", achat.retour_paiement, name="retour_paiement"),
    path("suivi/", achat.retrouver, name="retrouver"),
    path("suivi/<str:jeton>/", achat.suivi, name="suivi"),
    path("suivi/<str:jeton>/statut/", achat.suivi_statut, name="suivi_statut"),
    path("suivi/<str:jeton>/sav/", achat.sav, name="sav"),
    path("suivi/<str:jeton>/avis/<int:ligne_id>/", avis.deposer, name="avis_deposer"),
    path("suivi/<str:jeton>/annuler/", apres_vente.annuler, name="annuler"),
    path("suivi/<str:jeton>/retour/<str:type_demande>/", apres_vente.retour, name="retour"),
    path("suivi/<str:jeton>/remboursement/", apres_vente.remboursement, name="remboursement"),
    path("suivi/<str:jeton>/justificatif.pdf", apres_vente.justificatif, name="justificatif"),
    path("aide/", achat.aide, name="aide"),
    path("legal/", legal.hub, name="legal"),
    path("legal/<slug:cle>/", legal.espace, name="legal_espace"),
    path("paiement-simule/<str:reference>/", achat.paiement_simule, name="paiement_simule"),
    path("paiements/notifications/<slug:fournisseur>/", achat.notification, name="notification_paiement"),
    path("api/catalog", views.api_catalogue, name="api_catalogue"),
    path("api/account/token", api_client.jeton, name="api_client_jeton"),
    path("api/favorites", api_client.favoris, name="api_favoris"),
    path("api/favorites/<slug:slug>", api_client.favori, name="api_favori"),
    path("api/loyalty", api_mobile.fidelite_resume, name="api_fidelite"),
    path("api/loyalty/redeem", api_mobile.fidelite_echange, name="api_fidelite_echange"),
    path("api/referral", api_mobile.parrainage_resume, name="api_parrainage"),
    path("api/gift-cards", api_mobile.cartes_liste, name="api_cartes"),
    path("api/gift-cards/add", api_mobile.cartes_ajouter, name="api_cartes_ajouter"),
    path("api/notifications", api_mobile.notifications, name="api_notifications"),
    path("api/messages", api_mobile.messages_liste, name="api_messages"),
    path("api/messages/<int:pk>", api_mobile.message_detail, name="api_message"),
    path("api/promotions", api_mobile.promotions_publiques, name="api_promotions"),
    path("api/content/faq", api_mobile.faq_publique, name="api_faq"),
    path("api/content/articles", api_mobile.articles_publics, name="api_articles"),
    path("api/checkouts", api.creer, name="api_checkouts"),
    path("api/checkouts/<uuid:identifiant>", api.lire, name="api_checkout"),
    path("robots.txt", views.robots, name="robots"),
    path("healthz", core_views.healthz, name="healthz"),
    path("readyz", core_views.readyz, name="readyz"),
]

handler400 = "core.views.page_400"
handler403 = "core.views.page_403"
handler404 = "core.views.page_404"
handler500 = "core.views.page_500"

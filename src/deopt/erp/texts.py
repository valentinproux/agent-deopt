"""Free text of the invoices: the only place where the nature of an expense can be read.

A wording is one situation told by a supplier. Unless it carries its own description, the invoice
line takes a neutral one shared by every nature, so the message alone decides. Many wordings quote
the vocabulary of another nature on purpose, and so does the small talk added around them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

import numpy as np


@dataclass(frozen=True)
class Item:
    """What an order is about, with a plausible range of unit prices in euros."""

    label: str
    low: int
    high: int


@dataclass(frozen=True)
class Wording:
    items: tuple[Item, ...]
    message: str
    description: str | None = None
    not_started: bool = False  # the message says that nothing was delivered or done yet


@dataclass(frozen=True)
class Text:
    item: Item
    description: str
    message: str
    wording: int
    not_started: bool


Split = Literal["all", "train", "test"]

GOODS = (
    Item("imprimantes multifonctions", 250, 1_800),
    Item("postes de travail portables", 600, 1_900),
    Item("bornes wifi", 90, 450),
    Item("scanners de codes-barres", 80, 600),
    Item("écrans de salle de réunion", 400, 2_500),
    Item("valises de transport renforcées", 60, 350),
    Item("purificateurs d'air", 120, 900),
    Item("transpalettes électriques", 1_200, 4_500),
    Item("fauteuils de bureau", 120, 700),
    Item("défibrillateurs", 800, 1_800),
    Item("vidéoprojecteurs", 350, 2_200),
    Item("groupes électrogènes", 700, 5_000),
)
FIELD = (
    Item("entretien des espaces verts", 200, 600),
    Item("nettoyage des vitrages", 120, 450),
    Item("contrôle des installations électriques", 250, 800),
    Item("dératisation des entrepôts", 100, 400),
    Item("désinfection des locaux", 150, 600),
    Item("ramonage et contrôle des conduits", 90, 350),
)
DESK = (
    Item("supervision du réseau", 350, 900),
    Item("formation à l'outil de paie", 600, 1_500),
    Item("assistance aux utilisateurs", 300, 700),
    Item("traduction de la documentation", 250, 650),
    Item("étude des trajets domicile-travail", 500, 1_200),
    Item("audit d'accessibilité du site web", 500, 1_300),
)
SERVICES = FIELD + DESK
ONSITE = GOODS + FIELD
ANY = GOODS + SERVICES
CITIES = ("Lyon", "Nantes", "Lille", "Rennes", "Dijon", "Tours")
MONTHS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)
NEUTRAL = (
    "{X}",
    "{X}, site de {city}",
    "{X}, dossier {ref}",
    "Dossier {ref} : {x}",
    "{X}, selon devis accepté",
    "{X}, demande de {person}",
    "{X}, votre commande",
    "Réf. {ref} - {x}",
)
PEOPLE = ("Mme Le Goff", "M. Perrin", "Mme Diallo", "M. Rossi", "Mme Nguyen", "M. Fabre")

# Said by any supplier, whatever the invoice is about.
SMALL_TALK = (
    "Merci de votre confiance.",
    "Bien à vous.",
    "Dossier suivi par {person}.",
    "Copie adressée à {person}.",
    "Merci de rappeler la référence {ref}.",
    "Règlement à trente jours, sans escompte pour paiement d'avance.",
    "Pénalités de retard au taux légal.",
    "Conditions générales au dos : acompte, livraison, garantie, réserve de propriété.",
    "Découvrez aussi nos offres de location sur notre site.",
    "Nouveau : des formules d'abonnement existent pour nos autres services.",
    "Notre service formation a changé de numéro.",
    "Pour une livraison ou un retrait, l'entrée se fait désormais par la cour.",
    "Nos bureaux seront fermés le dernier vendredi du mois.",
    "Nos techniciens sont joignables de 8 h à 18 h.",
    "Pour nous rendre visite : train jusqu'à la gare, puis dix minutes de trajet à pied.",
    "Nous recrutons : consultants, techniciens, chauffeurs.",
    "Prochain salon professionnel en {next_month}, repas offert à nos clients.",
    "Un duplicata peut être demandé pendant cinq ans.",
    "Contrat qualité disponible sur demande.",
    "Envoyé par courriel, sans exemplaire papier.",
)
SMALL_TALK_SHARE = 0.6

WORDINGS: dict[str, tuple[Wording, ...]] = {
    "materiel": (
        Wording(
            GOODS,
            "Le tout a été déposé à votre accueil. Les bons de garantie sont dans les cartons.",
        ),
        Wording(GOODS, "Aucun acompte n'avait été demandé : vous réglez ce qui a été livré."),
        Wording(
            GOODS,
            "Contrairement au dossier précédent, ce n'est pas une location : vous gardez tout.",
        ),
        Wording(
            GOODS,
            "Gardez les cartons deux ans, la garantie du fabricant les demande.",
            description="{X}, pose et réglage compris",
        ),
        Wording(GOODS, "Fin de votre parc loué : cette fois, tout entre à votre actif."),
        Wording(GOODS, "Vous pourrez revendre ou donner l'ensemble quand bon vous semblera."),
        Wording(
            GOODS,
            "Les numéros de série sont joints pour votre inventaire.",
            description="{X}, état neuf",
        ),
        Wording(GOODS, "Retour possible sous trente jours dans l'emballage d'origine."),
        Wording(GOODS, "Remis contre signature au gardien, au tarif négocié avec vos acheteurs."),
        Wording(
            GOODS,
            "Les anciens modèles peuvent partir au recyclage.",
            description="Renouvellement : {x}",
        ),
        Wording(GOODS, "Même modèle que celui acquis l'an dernier, dans une autre couleur."),
        Wording(GOODS, "Vendu avec notice et éco-participation. Le manuel complet est en ligne."),
        Wording(
            GOODS, "Modèles d'exposition, cédés avec une remise. Quelques rayures sans conséquence."
        ),
        Wording(GOODS, "Expédié en deux colis. Vente ferme, ni reprise ni échange."),
        Wording(
            GOODS,
            "À inscrire dans vos immobilisations ; durée d'amortissement conseillée, cinq ans.",
        ),
        Wording(
            GOODS, "Vente sans contrat d'entretien : en cas de panne, adressez-vous au fabricant."
        ),
        Wording(GOODS, "Achat groupé avec votre filiale, d'où le tarif."),
        Wording(
            GOODS, "Nos techniciens ont tout installé gratuitement, vous ne payez que les produits."
        ),
        Wording(
            GOODS, "Fin de série, il n'y aura pas de réassort. Pièces détachées chez le fabricant."
        ),
        Wording(
            GOODS, "Cédé à prix coûtant avant notre déménagement, à vous d'en faire bon usage."
        ),
        Wording(
            GOODS,
            "Un carton abîmé, contenu intact. Extension de garantie offerte à l'acheteur.",
        ),
        Wording(GOODS, "Facture à conserver : elle fait foi d'achat auprès du constructeur."),
        Wording(GOODS, "Après votre essai gratuit, vous avez choisi de tout garder."),
        Wording(GOODS, "Reconditionné dans nos ateliers et vendu avec un an de garantie."),
        Wording(
            GOODS, "Votre logo est gravé sur chaque unité, donc aucune reprise ne sera possible."
        ),
        Wording(GOODS, "La formation à la prise en main vous est offerte avec cet achat."),
        Wording(GOODS, "Votre assureur vous demandera cette facture comme preuve de propriété."),
        Wording(
            GOODS, "Le bon de livraison signé est joint. Vous en aviez déjà acheté au printemps."
        ),
        Wording(
            GOODS,
            "Unités ajoutées à votre stock, à étiqueter par vos soins.",
            description="{X}, lot complémentaire",
        ),
        Wording(
            GOODS, "Prix de déstockage. Une fois déballé, le produit ne peut plus nous être rendu."
        ),
        Wording(GOODS, "Vos équipes sont venues chercher leurs achats au magasin, ticket agrafé."),
        Wording(GOODS, "Pas de mensualités : vous avez préféré acheter."),
        Wording(
            GOODS,
            "Remplace ce qui vous a été volé ; votre assurance peut rembourser l'achat.",
        ),
    ),
    "prestation": (
        Wording(
            GOODS, "Tout a été remis en état par nos deux techniciens, pièces changées comprises."
        ),
        Wording(GOODS, "Réglage exceptionnel, à votre demande, sans contrat d'entretien."),
        Wording(
            GOODS,
            "Tout fonctionne à nouveau. Rien d'autre n'est prévu.",
            description="Remise en service : {x}",
        ),
        Wording(
            GOODS, "Nous avons recensé ce que vous possédez déjà ; le rapport est chez {person}."
        ),
        Wording(
            GOODS, "Démontage puis remontage dans vos nouveaux bureaux, le jour du déménagement."
        ),
        Wording(
            GOODS,
            "Le diagnostic demandé après l'incident est rendu. Vous avez renoncé à la réparation.",
        ),
        Wording(GOODS, "Marquage antivol posé en une matinée sur votre parc."),
        Wording(GOODS, "Essais de conformité passés avec succès, certificat remis à {person}."),
        Wording(SERVICES, "Mission achevée, compte rendu envoyé à votre équipe."),
        Wording(DESK, "Temps passé par notre consultante, frais de route non facturés."),
        Wording(SERVICES, "C'est terminé de notre côté, nous n'avons pas prévu de revenir."),
        Wording(SERVICES, "Réalisé en une fois, en dehors du forfait annuel."),
        Wording(
            DESK, "Résultat validé par votre chef de projet. Aucune avance n'avait été versée."
        ),
        Wording(
            DESK, "Le travail est rendu. Plusieurs jours passés avec vos équipes, supports offerts."
        ),
        Wording(
            SERVICES, "Dépannage isolé ; un contrat mensuel reste possible si vous le souhaitez."
        ),
        Wording(
            SERVICES, "Votre abonnement n'est pas concerné : ce sont les journées faites en plus."
        ),
        Wording(FIELD, "Terminé samedi pour ne pas gêner vos équipes, réserves levées."),
        Wording(
            DESK, "Le document final est chez {person} ; les deux relectures prévues ont eu lieu."
        ),
        Wording(
            FIELD,
            "Intervention d'urgence après l'orage. Nous ne repasserons que si vous nous rappelez.",
        ),
        Wording(SERVICES, "Un renfort le temps de l'absence de {person}, désormais de retour."),
        Wording(FIELD, "Grand coup de propre avant votre inauguration, mené à trois personnes."),
        Wording(
            DESK, "Deux ateliers et une restitution devant votre direction. Le sujet est clos."
        ),
        Wording(
            SERVICES, "Heures relevées sur la feuille signée par {person}. Le dossier est refermé."
        ),
        Wording(FIELD, "Chantier rendu propre et accepté sans réserve."),
        Wording(SERVICES, "C'était un essai ; à vous de voir si vous voulez refaire appel à nous."),
        Wording(
            DESK, "Fichiers transmis par courriel, droits d'usage compris. Bon vent pour la suite !"
        ),
        Wording(SERVICES, "Tout est fait, et rien n'avait été payé jusqu'ici."),
        Wording(
            SERVICES,
            "Nous avons repris le travail de votre ancien fournisseur, en une seule passe.",
        ),
        Wording(SERVICES, "Rattrapage effectué, hors de ce que couvre votre contrat."),
        Wording(
            GOODS,
            "Adaptation de vos équipements au nouveau bâtiment, fournitures comprises. C'est fini.",
        ),
        Wording(GOODS, "Nous avons reconfiguré ce que vous nous aviez acheté il y a deux ans."),
        Wording(SERVICES, "Demandé par téléphone, exécuté dans la foulée. Merci pour le café !"),
        Wording(
            GOODS,
            "Vos appareils sont repartis après une révision complète, la première depuis l'achat.",
        ),
    ),
    "abonnement": (
        Wording(GOODS, "Les appareils restent à nous et seront repris à la fin de l'engagement."),
        Wording(GOODS, "Mise à disposition pour le trimestre ouvert en {month}."),
        Wording(GOODS, "Loyer du trimestre. Livraison et reprise des équipements comprises."),
        Wording(
            GOODS, "Usage du semestre. Vous pouvez tout nous rendre avec trois mois de préavis."
        ),
        Wording(GOODS, "Échéance habituelle, matériel prêté compris."),
        Wording(
            GOODS,
            "En cas de panne nous échangeons sous 48 heures : c'est dans la formule trimestrielle.",
        ),
        Wording(GOODS, "Pour racheter l'ensemble au terme du bail, parlez-en à {person}."),
        Wording(GOODS, "Un modèle plus récent vous sera prêté à partir de la prochaine échéance."),
        Wording(
            GOODS, "Nous assurons ces équipements tant qu'ils sont chez vous. Terme de {month}."
        ),
        Wording(GOODS, "Semestre en cours. À la sortie, un état des lieux sera dressé."),
        Wording(SERVICES, "Période ouverte en {month}, reconduite sauf avis contraire."),
        Wording(SERVICES, "Dû chaque mois, que vous nous sollicitiez ou non."),
        Wording(
            SERVICES, "Facturé avant la période, comme toujours ; la suivante en {next_month}."
        ),
        Wording(
            FIELD,
            "Nous passons autant de fois qu'il le faut.",
            description="{X}, couverture de {month}",
        ),
        Wording(FIELD, "Pour {month}, nombre de passages illimité, déplacements inclus."),
        Wording(
            SERVICES, "Le tarif suit l'indice prévu au contrat ; prochaine révision dans un an."
        ),
        Wording(DESK, "Peu de demandes de votre part en {month}, mais la formule reste due."),
        Wording(
            SERVICES, "Vous êtes passé au palier supérieur, qui vaudra aussi pour les mois à venir."
        ),
        Wording(FIELD, "Pas de passage en {month}, faute de besoin : l'astreinte, elle, continue."),
        Wording(SERVICES, "Résiliation possible à chaque fin de trimestre, par simple courrier."),
        Wording(
            SERVICES, "Comme au début de chaque mois, voici notre facture. L'équipe reste la même."
        ),
        Wording(FIELD, "Un passage par semaine, sans date de fin. Voici {month}."),
        Wording(
            DESK, "Volume du mois ; ce qui n'est pas utilisé n'est pas reporté sur le suivant."
        ),
        Wording(
            DESK,
            "{person} vous suit pour toute la durée de l'engagement. Mois de {month}.",
        ),
        Wording(SERVICES, "Vous avez renouvelé pour un an : voici la première mensualité."),
        Wording(
            SERVICES,
            "Prélèvement de {month} refusé par votre banque. Les suivants repartiront seuls.",
        ),
        Wording(
            SERVICES, "Une pause est possible l'été ; la facturation reprend ensuite d'elle-même."
        ),
        Wording(ANY, "Cotisation de {month}. Tout continue le mois prochain."),
        Wording(
            SERVICES,
            "Rien ne change après le départ de {person} : même équipe, même rythme mensuel.",
        ),
        Wording(GOODS, "Parc renouvelé tous les trois ans sans frais, tant que vous cotisez."),
        Wording(GOODS, "Vous n'avez rien acheté : l'usage est facturé au trimestre."),
        Wording(
            SERVICES,
            "L'engagement court encore deux ans, avec une facture comme celle-ci par trimestre.",
        ),
        Wording(
            GOODS,
            "Vos équipements actuels seront échangés lors du prochain terme, comme chaque année.",
        ),
    ),
    "acompte": (
        Wording(
            ANY,
            "Nous lancerons le dossier dès ce règlement ; le reste viendra à la fin.",
            not_started=True,
        ),
        Wording(ANY, "Premier versement à la signature, comme prévu au devis."),
        Wording(ANY, "Part exigible avant démarrage.", not_started=True),
        Wording(
            ANY,
            "Cette somme bloque votre créneau de {next_month}. La facture principale suivra.",
            not_started=True,
        ),
        Wording(
            SERVICES,
            "Merci de régler avant que nos équipes ne commencent ; le solde suivra.",
            not_started=True,
        ),
        Wording(ANY, "Quote-part au lancement, le complément après votre validation finale."),
        Wording(GOODS, "Le fabricant attend cette avance pour produire.", not_started=True),
        Wording(
            ANY, "Début prévu en {next_month}.", description="À valoir sur : {x}", not_started=True
        ),
        Wording(
            GOODS, "L'usine ne démarre qu'une fois cette première partie payée.", not_started=True
        ),
        Wording(
            DESK,
            "Notre consultante vous sera réservée une fois cette fraction reçue.",
            not_started=True,
        ),
        Wording(ANY, "Facture de démarrage. La facture finale en tiendra compte."),
        Wording(
            SERVICES,
            "Vous réglez une fraction aujourd'hui, nous intervenons en {next_month}.",
            not_started=True,
        ),
        Wording(
            GOODS,
            "Votre participation sert à acheter les composants, le reste se règle à la remise.",
            not_started=True,
        ),
        Wording(
            ANY,
            "Notre banque exige un premier règlement avant que nous mobilisions qui que ce soit.",
            not_started=True,
        ),
        Wording(
            GOODS,
            "Fret et douane restent à venir. Ce premier appel couvre la mise en fabrication.",
            not_started=True,
        ),
        Wording(
            ANY,
            "Devis signé par {person}. Il nous faut ce premier règlement pour démarrer.",
            not_started=True,
        ),
        Wording(
            ANY,
            "Nous ne commandons rien tant que ceci n'est pas payé ; la suite en {next_month}.",
            not_started=True,
        ),
        Wording(
            SERVICES,
            "Les plannings sont prêts. Rien ne commencera avant encaissement.",
            not_started=True,
        ),
        Wording(
            GOODS,
            "Livraison six semaines après ce paiement ; l'autre facture viendra avec le camion.",
            not_started=True,
        ),
        Wording(
            ANY, "Le prix du devis est garanti à compter de ce versement initial.", not_started=True
        ),
        Wording(ANY, "Tranche 1, à la commande. Tranche 2, une fois que tout sera terminé."),
        Wording(ANY, "C'est la petite facture ; la grosse viendra quand vous aurez tout vérifié."),
        Wording(
            DESK,
            "Avant de réunir l'équipe, il nous faut ce feu vert financier. Le reste au rendu.",
            not_started=True,
        ),
        Wording(
            FIELD,
            "De quoi commander les fournitures. Nos équipes arrivent en {next_month}.",
            not_started=True,
        ),
        Wording(
            GOODS,
            "Mise de départ pour réserver la chaîne de montage ; il restera la différence.",
            not_started=True,
        ),
        Wording(
            ANY,
            "Convenu avec {person} pour engager l'affaire, le reste une fois celle-ci menée.",
        ),
        Wording(ANY, "Payer ceci ouvre le dossier. Le décompte viendra au bout.", not_started=True),
        Wording(
            GOODS,
            "Stock réservé à votre nom. Vous verserez la différence à l'enlèvement.",
            not_started=True,
        ),
        Wording(
            SERVICES,
            "Nous avons refusé un autre client pour tenir votre date ; ce versement la confirme.",
            not_started=True,
        ),
        Wording(
            ANY,
            "Étape 1 sur 3 : l'engagement. Viendront la réalisation, puis la clôture.",
            not_started=True,
        ),
        Wording(
            GOODS,
            "Ni location ni crédit : vous payez en deux fois, voici la première, avant livraison.",
            not_started=True,
        ),
        Wording(
            SERVICES,
            "Il s'agit d'ouvrir le dossier. Compte rendu et solde viendront ensemble.",
            not_started=True,
        ),
        Wording(
            SERVICES,
            "Première moitié du parcours de paiement : nous n'avons pas encore bougé de chez nous.",
            not_started=True,
        ),
    ),
    "deplacement": (
        Wording(
            ONSITE,
            "Uniquement le train et la nuit d'hôtel de notre technicien ; son temps est offert.",
        ),
        Wording(ANY, "Billets et repas de l'équipe, à l'euro près, justificatifs joints."),
        Wording(ANY, "Kilomètres parcourus depuis notre agence, au barème en vigueur."),
        Wording(
            DESK, "Nos consultants sont venus sur place : voici leurs péages, parking et taxis."
        ),
        Wording(ANY, "Le travail lui-même a déjà été facturé. Restaient les nuitées."),
        Wording(
            ANY, "Aller-retour et chambre pour l'intervenant.", description="{X} : frais annexes"
        ),
        Wording(DESK, "Vol et location de voiture de notre experte, ses honoraires sont à part."),
        Wording(ANY, "Comme convenu, vous prenez en charge la venue de notre expert, sans marge."),
        Wording(GOODS, "Essence et autoroute pour venir jusqu'à vous. Main-d'œuvre sous garantie."),
        Wording(ONSITE, "Hébergement de nos deux monteurs pendant le chantier."),
        Wording(ANY, "Restaurant et métro de notre équipe, sur la base des tickets fournis."),
        Wording(ANY, "La journée est comprise dans votre contrat, pas le trajet, que voici."),
        Wording(
            ANY,
            "À cause de la grève, nos équipes ont pris une voiture ; nous vous la répercutons.",
        ),
        Wording(
            ANY, "Votre site est hors de notre zone gratuite, la route est donc à votre charge."
        ),
        Wording(
            ANY,
            "Correspondance manquée : une nuit de plus pour notre intervenante, reçu en annexe.",
        ),
        Wording(
            DESK,
            "Notre spécialiste est venue de Bruxelles. Vous aviez accepté de couvrir son voyage.",
        ),
        Wording(ONSITE, "Panier-repas et gîte de l'équipe de nuit."),
        Wording(ANY, "Le devis excluait la table et le couchage de nos équipes : les voici."),
        Wording(GOODS, "Carburant du camion, aller et retour. Les produits, eux, sont déjà payés."),
        Wording(
            ANY,
            "Deux salariés loin de chez eux toute la semaine : leurs notes de frais sont jointes.",
        ),
        Wording(ANY, "Stationnement en centre-ville et ferry de nos équipes, tickets scannés."),
        Wording(
            ANY,
            "Réunion dans vos locaux : seul le billet de notre directrice vous est compté.",
        ),
        Wording(ONSITE, "Rien pour la main-d'œuvre, rien pour les pièces, juste la route."),
        Wording(
            ONSITE,
            "Notre équipe a dormi sur place pour commencer à l'aube ; note de l'auberge jointe.",
        ),
        Wording(ANY, "Taxi de nuit de notre collègue, faute de transports après l'intervention."),
        Wording(
            ANY,
            "Table et logement de nos salariés en mission chez vous, hors salaire.",
        ),
        Wording(
            ANY, "Remboursement des dépenses avancées par notre collaborateur pour venir chez vous."
        ),
        Wording(
            ANY, "Visite annulée trop tard : la compagnie aérienne a gardé le prix des sièges."
        ),
        Wording(
            ANY, "Vous préfériez une visite à une visio ; le forfait kilométrique s'applique donc."
        ),
        Wording(ANY, "Frais de mission au réel. Les honoraires font l'objet d'un autre envoi."),
        Wording(
            ONSITE,
            "Utilitaire loué et péages pour rejoindre votre dépôt ; le travail est facturé à part.",
        ),
        Wording(
            ANY,
            "Votre abonnement couvre la maintenance, mais pas le billet d'avion vers votre site.",
        ),
        Wording(
            ANY, "Deux trains et un sandwich : notre experte est passée, son avis était gratuit."
        ),
    ),
    "depot_garantie": (
        Wording(GOODS, "Somme rendue à la fin du contrat si l'état des lieux est bon."),
        Wording(GOODS, "Caution pour le prêt des équipements, encaissée puis restituée."),
        Wording(GOODS, "Montant gardé pendant la location, remboursé quand vous rendez tout."),
        Wording(ANY, "Garantie remboursable, elle ne vient en déduction d'aucune facture."),
        Wording(GOODS, "Couvre d'éventuels dégâts ; vous revient en entier si rien n'est cassé."),
        Wording(
            ANY, "Bloqué sur un compte séparé. Le virement retour partira à la fin du contrat."
        ),
        Wording(GOODS, "Exigé à l'entrée, rendu à la sortie. Les loyers sont facturés séparément."),
        Wording(ANY, "Ni loyer ni avance : une simple sûreté, que nous vous rendrons."),
        Wording(ANY, "Garantie de bonne fin, reversée dès que notre collaboration s'achève."),
    ),
}


def pool(nature: str, split: Split) -> list[int]:
    """Wordings of a split. One in three is held out, whatever the nature."""
    indices = range(len(WORDINGS[nature]))
    return [i for i in indices if split == "all" or (i % 3 == 2) == (split == "test")]


def write(rng: np.random.Generator, nature: str, month: int, reference: str, split: Split) -> Text:
    """Draw one text. `month` is 0 for January."""
    indices = pool(nature, split)
    index = indices[rng.integers(len(indices))]
    wording = WORDINGS[nature][index]
    item = wording.items[rng.integers(len(wording.items))]
    message = wording.message
    if rng.random() < SMALL_TALK_SHARE:
        parts = [message, str(rng.choice(SMALL_TALK))]
        message = " ".join(parts if rng.random() < 0.7 else reversed(parts))
    slots = {
        "x": item.label,
        "X": capitalize(item.label),
        "city": rng.choice(CITIES),
        "person": rng.choice(PEOPLE),
        "ref": reference,
        "month": MONTHS[month],
        "next_month": MONTHS[(month + 1) % 12],
    }
    description = wording.description or str(rng.choice(NEUTRAL))
    return Text(
        item=item,
        description=_elide(description.format(**slots)),
        message=_elide(message.format(**slots)),
        wording=index,
        not_started=wording.not_started,
    )


def capitalize(text: str) -> str:
    return text[0].upper() + text[1:]


def _elide(text: str) -> str:
    return re.sub(r"\bde (?=avril|août|octobre)", "d'", text)

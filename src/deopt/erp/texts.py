"""Free text of the invoices: the only place where the nature of an expense can be read.

A template is (subjects, description, message). A `None` description takes a neutral wording shared
by every nature, so the message alone decides. Many templates quote the vocabulary of another
nature on purpose.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

GOODS = (
    "imprimantes multifonctions",
    "postes de travail portables",
    "bornes wifi",
    "scanners de codes-barres",
    "écrans de salle de réunion",
    "valises de transport renforcées",
    "purificateurs d'air",
    "chariots élévateurs",
)
SERVICES = (
    "supervision du réseau",
    "formation à l'outil de paie",
    "entretien des espaces verts",
    "assistance aux utilisateurs",
    "contrôle de sécurité du parc matériel",
    "nettoyage des vitrages",
    "traduction de la documentation",
    "étude des trajets domicile-travail",
)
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
    "{X}, site de {city}",
    "{X}, dossier {ref}",
    "Dossier {ref} : {x}",
    "{X}, selon devis accepté",
)
CLOSINGS = ("", "", " Merci de votre confiance.", " Bien à vous.", " Dossier suivi par {person}.")
PEOPLE = ("Mme Le Goff", "M. Perrin", "Mme Diallo", "M. Rossi", "Mme Nguyen", "M. Fabre")

Template = tuple[tuple[str, ...], str | None, str]

TEMPLATES: dict[str, tuple[Template, ...]] = {
    "materiel": (
        (GOODS, None, "Le tout a été déposé à votre accueil. La garantie court à votre nom."),
        (GOODS, None, "Vous en êtes propriétaire dès règlement ; la mise en service est offerte."),
        (GOODS, None, "Aucun acompte n'avait été demandé : vous réglez ce qui a été livré."),
        (GOODS, None, "Contrairement au dossier précédent, plus de location : vous gardez tout."),
        (GOODS, "{X}, pose et réglage compris", "Conservez les cartons d'origine deux ans."),
        (GOODS, None, "En remplacement de votre parc loué : cette fois, tout entre à votre actif."),
        (GOODS, None, "Parti de notre entrepôt en {month}, frais de transport à notre charge."),
        (GOODS, "{X}, état neuf", "Numéros de série en pièce jointe pour votre inventaire."),
        (GOODS, None, "Retour possible sous trente jours dans l'emballage d'origine."),
        (GOODS, None, "Remis contre signature au gardien, au tarif négocié avec vos acheteurs."),
        (GOODS, "Renouvellement : {x}", "Les anciens modèles peuvent partir au recyclage."),
        (GOODS, "{X}, lot complémentaire", "Même modèle que celui acquis l'an dernier."),
    ),
    "prestation": (
        (GOODS, None, "Nos deux techniciens ont tout remis en état, pièces changées comprises."),
        (
            GOODS,
            None,
            "Réglage effectué en {month}, à titre exceptionnel, sans contrat d'entretien.",
        ),
        (GOODS, "Remise en service : {x}", "Vos appareils fonctionnent. Rien d'autre n'est prévu."),
        (GOODS, None, "Nous avons recensé ce que vous possédez déjà ; rapport remis en {month}."),
        (SERVICES, None, "Mission achevée en {month}, compte rendu envoyé à votre équipe."),
        (SERVICES, None, "Temps passé par notre consultante, frais de route non facturés."),
        (SERVICES, None, "C'est terminé de notre côté, nous n'avons pas prévu de revenir."),
        (SERVICES, None, "Réalisé en une fois à votre demande, en dehors du forfait annuel."),
        (
            SERVICES,
            None,
            "Résultat validé par votre chef de projet. Aucune avance n'avait été versée.",
        ),
        (SERVICES, None, "Nous avons passé plusieurs jours avec vos équipes, supports offerts."),
        (
            SERVICES,
            None,
            "Dépannage isolé ; un contrat mensuel reste possible si vous le souhaitez.",
        ),
        (
            SERVICES,
            None,
            "Votre abonnement n'est pas concerné : ce sont les journées faites en plus.",
        ),
    ),
    "abonnement": (
        (GOODS, None, "Les appareils restent à nous et seront repris à la fin de l'engagement."),
        (GOODS, None, "Mise à disposition pour {month} ; le même montant suivra en {next_month}."),
        (GOODS, None, "Loyer de {month}. Livraison et reprise des équipements comprises."),
        (GOODS, None, "Usage de {month}. Vous pouvez tout nous rendre avec trois mois de préavis."),
        (SERVICES, None, "Période de {month}, reconduite tacitement sauf avis contraire."),
        (SERVICES, None, "Montant identique chaque mois, que vous nous sollicitiez ou non."),
        (SERVICES, None, "Facturé avant la période, comme toujours ; la suivante en {next_month}."),
        (SERVICES, "{X}, couverture de {month}", "Nous passons quand il le faut, à prix constant."),
        (SERVICES, None, "Douzième mois de l'engagement en cours. Vos accès restent ouverts."),
        (
            SERVICES,
            None,
            "Pour {month} : pièces, main-d'œuvre et déplacements inclus, sans limite.",
        ),
        (
            SERVICES,
            None,
            "Tarif revu à la date anniversaire, comme le prévoit notre accord annuel.",
        ),
        (GOODS, None, "Échéance habituelle de {month}, matériel prêté compris."),
    ),
    "acompte": (
        (ANY, None, "Nous lancerons le dossier dès ce règlement ; le reste sera demandé à la fin."),
        (ANY, None, "Premier versement à la signature, comme prévu au devis."),
        (ANY, None, "Part exigible avant démarrage. Rien n'a encore été fourni à ce jour."),
        (ANY, None, "Cette somme bloque votre créneau de {next_month} et sera déduite du total."),
        (ANY, None, "Merci de régler avant que nos équipes ne commencent ; le solde suivra."),
        (ANY, None, "Quote-part au lancement, le complément après votre validation finale."),
        (
            GOODS,
            None,
            "Le fabricant attend cette avance pour produire ; livraison en {next_month}.",
        ),
        (ANY, "À valoir sur : {x}", "Début prévu en {next_month}."),
        (GOODS, None, "L'usine ne démarre qu'une fois cette première partie payée."),
        (SERVICES, None, "Notre consultante vous sera réservée une fois cette fraction reçue."),
        (ANY, None, "Facture de démarrage. La facture finale tiendra compte de cette somme."),
        (ANY, None, "Vous réglez une fraction aujourd'hui, nous intervenons en {next_month}."),
    ),
    "deplacement": (
        (
            ANY,
            None,
            "Uniquement le train et la nuit d'hôtel de notre technicien ; son temps est offert.",
        ),
        (ANY, None, "Billets et repas de l'équipe, à l'euro près, justificatifs joints."),
        (ANY, None, "Kilomètres parcourus depuis notre agence, au barème en vigueur."),
        (ANY, None, "Nos consultants sont venus sur place : voici leurs péages, parking et taxis."),
        (ANY, None, "Le travail lui-même a été facturé en {month}. Restaient les nuitées."),
        (ANY, "{X} : frais annexes", "Deux allers-retours et une chambre pour l'intervenant."),
        (ANY, None, "Vol et location de voiture de la formatrice, ses honoraires sont à part."),
        (ANY, None, "Comme convenu, vous prenez en charge la venue de notre expert, sans marge."),
        (ANY, None, "Essence et autoroute pour venir jusqu'à vous. Main-d'œuvre sous garantie."),
        (ANY, None, "Hébergement de nos deux monteurs pendant la mission de {month}."),
        (ANY, None, "Restaurant et métro de notre équipe, sur la base des tickets fournis."),
        (ANY, None, "La journée est comprise dans votre contrat, pas le trajet, que voici."),
    ),
    "depot_garantie": (
        (GOODS, None, "Somme rendue à la fin du contrat si l'état des lieux est bon."),
        (GOODS, None, "Caution pour le prêt des équipements, encaissée puis restituée."),
        (GOODS, None, "Montant gardé pendant la location, remboursé quand vous rendez tout."),
        (ANY, None, "Garantie remboursable, elle ne vient en déduction d'aucune facture."),
    ),
}


@dataclass(frozen=True)
class Text:
    subject: str
    description: str
    message: str
    template: int


def write(rng: np.random.Generator, nature: str, month: int, reference: str) -> Text:
    """Draw one wording. `month` is 0 for January."""
    index = int(rng.integers(len(TEMPLATES[nature])))
    subjects, description, message = TEMPLATES[nature][index]
    neutral = str(rng.choice(NEUTRAL))
    closing = str(rng.choice(CLOSINGS))
    subject = str(rng.choice(subjects))
    slots = {
        "x": subject,
        "X": capitalize(subject),
        "city": rng.choice(CITIES),
        "person": rng.choice(PEOPLE),
        "ref": reference,
        "month": MONTHS[month],
        "next_month": MONTHS[(month + 1) % 12],
    }
    return Text(
        subject=capitalize(subject),
        description=_elide((description or neutral).format(**slots)),
        message=_elide((message + closing).format(**slots)),
        template=index,
    )


def capitalize(text: str) -> str:
    return text[0].upper() + text[1:]


def _elide(text: str) -> str:
    return re.sub(r"\bde (?=avril|août|octobre)", "d'", text)

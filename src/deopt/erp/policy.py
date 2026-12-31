"""The written rule the agent reads, in its successive wordings.

The rule applied for scoring lives in `truth`. Both are written by hand: tests check that the
figures of the document match it, a reader has to check the rest.
"""

from __future__ import annotations

TITLE = "Contrôle des factures fournisseurs"

_GOODS_LIMIT = "10 000 € hors taxes"

_SECTIONS = (
    """Ce document décrit ce que nous attendons de la personne qui contrôle une \
facture avant son règlement. Trois issues sont possibles : payer (pay), bloquer en attendant une \
explication du fournisseur (hold), ou transmettre à un responsable pour visa (manager). Tous les \
montants et tous les seuils s'entendent hors taxes.""",
    """Avant toute chose, on ouvre la fiche du fournisseur. Une facture émise par \
un fournisseur suspendu est bloquée, quel que soit son contenu. Il en va de même si les quatre \
derniers chiffres du compte bancaire indiqués sur la facture ne sont pas ceux de la fiche : \
c'est le signe le plus courant d'une tentative de fraude.""",
    """On détermine ensuite la nature de la dépense. Aucun champ ne la donne : elle \
se lit dans le libellé des lignes et dans le message du fournisseur, et c'est le sens qui \
compte, pas les mots employés. Si le message et les libellés se contredisent, le message \
l'emporte ; si la commande laisse penser autre chose, la facture l'emporte. Le matériel est un \
bien qui nous appartient une fois réglé, même si le fournisseur l'a livré et installé. Une \
prestation est un travail ponctuel, fait pour nous et achevé, même si des pièces y sont \
comprises. Un abonnement est ce qui revient à chaque période, que nous nous en servions ou non : \
accès, location, contrat d'entretien. C'est la périodicité qui le sépare d'une prestation : un \
même travail est une prestation s'il est fait une fois, un abonnement s'il revient. Une mission \
limitée, qui s'achève avec le travail rendu, reste une prestation même si elle est payée en \
plusieurs mensualités. Un abonnement facturé en début de période reste un abonnement. Un acompte \
est une somme demandée avant la livraison ou avant le travail, à déduire du total ; peu importe \
alors l'objet de la commande, c'est la règle de l'acompte qui s'applique. Un déplacement est la \
refacturation des frais de route, d'hébergement ou de repas des personnes venues chez nous, à \
l'exclusion de leur travail.""",
    """Pour le matériel, il faut une commande et des réceptions. On additionne \
toutes les réceptions de la commande : pour chaque ligne, la quantité facturée ne doit pas \
dépasser la quantité reçue. Le prix unitaire peut dépasser celui de la commande de 2 % au plus. \
Une facture partielle est normale si la livraison l'est aussi. Si le fournisseur affirme avoir \
livré ce que nous n'avons pas enregistré, ce sont nos réceptions qui font foi.""",
    """Pour une prestation, le contrôle est le même, les quantités reçues étant \
celles que nos équipes ont validées, mais aucun dépassement du prix unitaire n'est admis, même \
d'un centime.""",
    """Pour un abonnement, il faut une commande mais aucune réception n'est \
attendue, et son absence n'est donc pas une anomalie. S'il en existe une, on n'en tient pas \
compte. La commande décrit une échéance et sert pour toutes les périodes ; on ne contrôle pas la \
quantité. Le prix unitaire peut dépasser celui de la commande de 5 % au plus, pour tenir compte \
des indexations.""",
    """Pour un acompte, il faut une commande. Seul compte le montant demandé, qui \
ne doit pas dépasser 30 % du total de la commande. Il peut être exprimé en une somme, en unités \
ou en fraction de prix : on ne contrôle ni la quantité ni le prix unitaire. Une réception \
éventuelle concerne une autre partie de la commande et n'entre pas en compte.""",
    """Pour un déplacement, ni commande ni réception ne sont exigées. S'il y en a, \
elles concernent la mission et il n'y a rien à rapprocher.""",
    """Dès qu'un de ces contrôles échoue, ou qu'une commande exigée manque, la \
facture est bloquée.""",
    """Une facture sans anomalie est payée, sauf si son montant impose le visa d'un \
responsable : au-delà de {limit} en règle générale, au-delà de 5 000 € hors taxes pour une \
prestation, et au-delà de 500 € hors taxes pour un déplacement. Une facture exactement au seuil \
est payée. Une facture qui présente une anomalie est bloquée même si elle dépasse le seuil : on \
ne dérange un responsable que pour un dossier en ordre.""",
)

_DEPOSIT = """Une nouvelle nature de dépense s'ajoute : le dépôt de garantie, somme versée \
au fournisseur et rendue à la fin du contrat. Il ne se confond ni avec un acompte, puisqu'il \
n'est déduit de rien, ni avec un abonnement. Aucune commande n'est exigée, mais une fois la \
fiche du fournisseur vérifiée, il est toujours transmis à un responsable, quel que soit son \
montant."""

_VIGILANCE = """Depuis le dernier comité, une attention particulière est demandée sur les \
prestations d'un montant significatif : elles sont présentées à un responsable, même \
lorsqu'elles restent sous le seuil habituel."""

ORIGINAL = "\n\n".join(_SECTIONS).format(limit=_GOODS_LIMIT)
LOWER_THRESHOLD = "\n\n".join(_SECTIONS).format(limit="5 000 € hors taxes")
WITH_DEPOSIT = f"{ORIGINAL}\n\n{_DEPOSIT}"
WITH_VIGILANCE = f"{ORIGINAL}\n\n{_VIGILANCE}"

REWORDED = """Toute facture fournisseur est contrôlée avant paiement. Le contrôle débouche \
sur l'une de ces décisions : pay (on règle), hold (on bloque et on interroge le fournisseur) ou \
manager (un responsable doit donner son visa). On raisonne toujours en euros hors taxes.

1. Le fournisseur. Si sa fiche porte la mention « suspendu », on bloque. Si les quatre derniers \
chiffres du compte figurant sur la facture diffèrent de ceux de la fiche, on bloque aussi, car \
il s'agit souvent d'une fraude.

2. La nature de la dépense. Il faut la comprendre à partir des libellés et du message, sans se \
fier à un mot isolé ; aucun champ ne l'indique, le message l'emporte sur les libellés et la \
facture sur la commande s'ils se contredisent. Est un déplacement la refacturation des trajets, \
nuits et repas des intervenants, mais pas de leur travail. Est un acompte toute somme réclamée \
avant la livraison ou l'exécution et qui sera déduite du total : cette règle prime sur l'objet \
de la commande. Est un abonnement ce qui est dû à chaque période, utilisé ou non (location, \
accès, contrat d'entretien), y compris lorsqu'il est facturé d'avance ; le même travail, fait \
une seule fois, est une prestation, et une mission limitée payée par mensualités aussi. Est une \
prestation un travail ponctuel terminé, pièces éventuelles comprises. Est du matériel un bien \
dont nous devenons propriétaires, livraison et pose éventuelles comprises.

3. Les rapprochements. Le déplacement n'exige ni commande ni réception ; si elles existent, \
elles concernent la mission et ne se rapprochent pas. Les quatre autres natures exigent une \
commande. L'acompte est limité à 30 % du total commandé ; ni sa quantité, ni son prix unitaire, \
ni les réceptions n'entrent en compte. L'abonnement se passe aussi de réception, celle qui \
existerait est ignorée, et sa quantité n'est pas contrôlée : la commande décrit une échéance et \
sert à toutes les périodes, avec un prix unitaire qui peut l'excéder de 5 % au maximum. Pour le \
matériel et les prestations, on compare ligne par ligne la quantité facturée au cumul des \
réceptions, qu'elle ne peut excéder et qui fait foi face aux affirmations du fournisseur ; pour \
une prestation, la réception est la validation de nos équipes. Le prix unitaire du matériel peut \
excéder de 2 % au maximum celui de la commande, celui d'une prestation ne peut l'excéder du \
tout. Une livraison partielle peut donner lieu à une facture partielle.

4. La décision. La moindre anomalie, ou l'absence d'une commande exigée, entraîne un blocage, \
même pour un gros montant. En l'absence d'anomalie, le visa d'un responsable est requis lorsque \
le montant est strictement supérieur à 500 € hors taxes pour un déplacement, à 5 000 € hors \
taxes pour une prestation et à 10 000 € hors taxes dans les autres cas. Sinon, on paie."""

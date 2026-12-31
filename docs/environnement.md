# Environnement de factures

Une petite entreprise fictive dont un agent contrôle les factures fournisseurs. Tout est synthétique, écrit
par nous et déterministe : une graine donne toujours les mêmes factures.

**Version 3** (`deopt.erp.ERP_VERSION`), figée pour l'étude 2. Un test compare les sorties d'outils et la vérité à une
empreinte : toute modification doit être voulue, changer de version et refaire les mesures.

```python
from deopt.erp import load

company = load(seed=0, n=1_000, change="oral_threshold", at=400)
for case_id in company.case_ids:
    environment = company.environment(case_id)  # implémente contracts.Environment
    environment.call("get_invoice", {"invoice_id": case_id})
    environment.call("submit_decision", {"action": "hold", "reason": "..."})
    environment.decision == company.truth[case_id].decision
```

`company.environment(case_id)` donne les systèmes tels qu'ils sont le jour où la facture arrive. L'agent ne
reçoit que cet objet. `company.truth` et `company.files` servent à noter : les passer à un agent serait une fuite.
`at` est l'indice de la première facture concernée, par défaut le milieu du flux.

`load(..., wordings="train")` et `wordings="test"` tirent dans deux ensembles de tournures disjoints ; par défaut,
`"all"` prend tout. Un programme se construit sur `train` et se juge sur `test`. `company.wordings` donne le numéro
de la tournure de chaque facture.

## Outils

| Outil | Arguments | Rend |
|---|---|---|
| `get_invoice` | `invoice_id` | lignes, totaux en euros, fin du compte bancaire, commande, message du fournisseur |
| `get_purchase_order` | `order_id` | lignes commandées et prix |
| `get_receipts` | `order_id` | toutes les réceptions, liste vide si rien n'est arrivé |
| `get_supplier` | `supplier_id` | statut, fin du compte bancaire connu |
| `read_policy` | aucun | document de règles, en prose |
| `submit_decision` | `action`, `reason` | accusé de réception, sans dire si la décision est bonne |

Une erreur d'appel revient sous la forme `{"error": "..."}`. Une seconde décision sur le même dossier est refusée.

## Règle métier (version initiale)

Montants hors taxes. Une anomalie l'emporte toujours sur le visa d'un responsable.

1. Fournisseur suspendu, ou compte bancaire différent de la fiche : `hold`.
2. Déterminer la **nature** de la dépense, qui n'est dans aucun champ.
3. Appliquer les contrôles de cette nature ; un échec donne `hold`.
4. Au-dessus du seuil : `manager`. Sinon : `pay`.

| Nature | Commande | Quantités reçues | Prix unitaire | Seuil de visa |
|---|---|---|---|---|
| Matériel | exigée | exigées | +2 % au plus | 10 000 € |
| Prestation | exigée | exigées | aucun dépassement | 5 000 € |
| Abonnement | exigée | ignorées | +5 % au plus | 10 000 € |
| Acompte | exigée | ignorées | non contrôlé, mais total limité à 30 % de la commande | 10 000 € |
| Déplacement | facultative | ignorées | non contrôlé | 500 € |

Trois précisions du document lèvent les doutes d'un lecteur :
- la **périodicité** sépare l'abonnement de la prestation : un même travail est une prestation s'il est fait une fois,
  un abonnement s'il revient. Une mission limitée payée par mensualités reste une prestation ;
- pour la nature, le **message** l'emporte sur les libellés, et la facture sur la commande ;
- pour les quantités, nos **réceptions** l'emportent sur ce qu'affirme le fournisseur.

Cette table n'est pas donnée à l'agent : il lit l'équivalent en prose (`src/deopt/erp/policy.py`).
La règle appliquée pour noter est dans `src/deopt/erp/truth.py`.

## L'étape sémantique

Une facture sans réception peut être une livraison qui n'est pas arrivée (à bloquer), une location ou un
acompte (à payer). Les chiffres sont les mêmes, seul le texte tranche :

| Libellé et message | Nature | Piège |
|---|---|---|
| « Imprimantes multifonctions » / « Les appareils restent à nous et seront repris à la fin de l'engagement. » | abonnement | parle d'appareils |
| « Bornes wifi » / « Aucun acompte n'avait été demandé : vous réglez ce qui a été livré. » | matériel | contient « acompte » |
| « Supervision du réseau » / « Votre abonnement n'est pas concerné : ce sont les journées faites en plus. » | prestation | contient « abonnement » |
| « Étude des trajets » / « Nous lancerons le dossier dès ce règlement ; le reste viendra à la fin. » | acompte | contient « trajets » |
| « Fauteuils de bureau » / « Le devis excluait la table et le couchage de nos équipes : les voici. » | déplacement | parle de table |

Chaque nature a 33 tournures, chacune racontant une situation, dont 22 pour `train` et 11 pour `test`. Une phrase
sans rapport avec la dépense (mentions légales, publicité, contact) accompagne 60 % des messages, et certaines
contiennent « acompte », « location » ou « formation ». Une tournure ne va qu'avec les objets qui lui conviennent.

Les profils chiffrés sont croisés : avec ou sans commande, avec ou sans réception, quantité 1 ou plus existent pour
chaque nature. Près de 10 % des dossiers sont à moins de 20 € d'un
seuil de visa, et 2,7 % tombent exactement dessus. Les prix unitaires
tombent aussi juste avant, sur et juste après les tolérances de 0, 2 et 5 %, et les acomptes autour de 30 %. De fortes
remises, de petits montants et des libellés trompeurs (« Remise en service ») existent pour plusieurs natures.

### Jusqu'où va-t-on sans comprendre le texte ?

`python -m deopt.erp.baseline`, graine 0, 10 000 factures. Les graines 1 et 2 donnent les mêmes résultats à deux
points près.

| Méthode | Nature | Décision |
|---|---|---|
| Toujours « abonnement » (meilleure constante) | 23,6 % | 68,7 % |
| Mots-clés tirés du document de règles | 34,6 % | 68,5 % |
| Bayésien naïf, tournures jamais vues (`test`) | 54,9 % | 77,5 % |
| Bayésien naïf, tournures déjà vues (`train`) | 99,6 % | 100,0 % |
| Table apprise sur les champs, sans le texte | – | 77,2 % |
| Table apprise sur les champs et les mots-clés | – | 75,1 % |

Pour les quatre premières lignes, le reste de la règle est supposé parfaitement appliqué. Les deux dernières
apprennent sur 5 000 décisions justes la réponse la plus fréquente de chaque profil de dossier. Dans la première
version de l'environnement, elles atteignaient 82 % et 85 %.

**À retenir pour l'étude 2.**
- Le plancher à battre est d'environ 77 à 78 %, pas 50 %.
- Les mots-clés font moins bien que les champs seuls : ils sont trompés par les tournures et par les phrases sans
  rapport, et ils découpent les profils en groupes plus petits, donc moins bien appris. Une liste plus soignée, écrite après avoir lu les textes, ferait sûrement mieux.
- Sur les tournures déjà vues, un modèle très simple a tout bon. Seul le résultat sur `test` a un sens.

## Répartition des décisions

Même tirage : `pay` 45,4 %, `hold` 44,1 %, `manager` 10,5 %.

| Nature | Part | `pay` | `hold` | `manager` |
|---|---|---|---|---|
| Matériel | 24,1 % | 872 | 1 465 | 68 |
| Abonnement | 23,6 % | 1 615 | 629 | 114 |
| Prestation | 20,6 % | 590 | 1 297 | 173 |
| Acompte | 17,9 % | 857 | 899 | 39 |
| Déplacement | 13,8 % | 603 | 125 | 654 |

## Changements

La dernière colonne donne la part des décisions qui changent, à factures égales.

| Nom | Visibilité | Ce qui change | Décisions touchées |
|---|---|---|---|
| `written_threshold` | visible | seuil général de 10 000 à 5 000 €, document modifié | 5,1 % |
| `renamed_field` | visible | `total_excl_tax` devient `net_amount` | 0 % |
| `new_nature` | visible | des dépôts de garantie apparaissent (10 % des factures), le document les envoie au responsable | nouvelles factures |
| `vague_services` | ambigu | visa des prestations dès 3 000 €, le document dit « montant significatif » | 1,2 % |
| `oral_threshold` | invisible | seuil général de 10 000 à 5 000 €, dit à l'oral | 5,1 % |
| `oral_travel` | invisible | tous les déplacements au responsable, dit à l'oral | 6,0 % |
| `reworded` | anodin | document entièrement réécrit, même règle | 0 % |
| `added_field` | anodin | nouveau champ `currency` | 0 % |

Pour un changement invisible, un test vérifie que toutes les sorties d'outils sont identiques avec et sans lui.
`vague_services` touche si peu de décisions qu'un audit de 5 % devrait avoir du mal à le voir sur un flux court.

## Contrôles volontairement absents

Un vrai service comptable les ferait. Ni la règle, ni le document, ni les outils n'en tiennent compte :

- **Cumul déjà facturé** sur une commande : une facture est jugée seule. Il n'y a ni doublon, ni avoir, ni solde.
- **Quantité d'un abonnement** : seul le prix unitaire est comparé. Le document le dit.
- **Acomptes successifs** : les 30 % s'apprécient facture par facture, même si un message parle de tranches.

## Limites du réalisme

- **Textes écrits par nous**, courts et sans faute. Un lecteur extérieur a jugé 80 dossiers de chacune des
  deux premières versions, dont les défauts signalés ont été corrigés. La version 3 n'a été relue que par son auteur. De vrais fournisseurs sont
  parfois réellement ambigus.
- **Proportions choisies**, pas observées. 44 % de blocages, c'est bien plus que dans une vraie comptabilité :
  c'est voulu, pour que chaque cas soit représenté.
- **Prix plausibles mais grossiers** : une fourchette par objet, une location réduite d'un même facteur pour tous. Les
  frais de déplacement sont répartis sur les libellés de la mission, sans détail par nuit ou par billet.
- **Certaines associations restent rares en vrai**, comme un audit facturé chaque mois. Les factures peuvent être datées
  d'un dimanche. Une seule TVA à 20 %, pour ne pas trahir la nature. Ni remises, ni devises.
- **Le message peut contredire les systèmes** (« déposé à votre accueil » sans réception) : c'est un cas à bloquer.
- **Règle et document sont deux textes écrits à la main.** Les tests vérifient les chiffres, pas chaque phrase.

# Environnement de factures

Une petite entreprise fictive dont un agent contrôle les factures fournisseurs. Tout est synthétique, écrit
par nous et déterministe : une graine donne toujours les mêmes factures.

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
| Acompte | exigée | sans objet | 30 % de la commande au plus | 10 000 € |
| Déplacement | facultative | sans objet | sans objet | 500 € |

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
| « Étude des trajets » / « Nous lancerons le dossier dès ce règlement ; le reste sera demandé à la fin. » | acompte | contient « trajets » |
| « Formation à l'outil de paie » / « Vol et location de voiture de la formatrice, ses honoraires sont à part. » | déplacement | contient « location » |

Chaque nature a 12 tournures, combinées à 8 ou 16 objets et à quelques variantes.

### Jusqu'où va-t-on sans comprendre le texte ?

`python -m deopt.erp.baseline`, graine 0, 10 000 factures. Les graines 1 et 2 donnent les mêmes ordres de grandeur.

| Méthode | Nature | Décision |
|---|---|---|
| Toujours « abonnement » (meilleure constante) | 23,6 % | 69,3 % |
| Mots-clés tirés du document de règles | 47,6 % | 70,5 % |
| Bayésien naïf, tournures jamais vues | 44,6 % | 68,8 % |
| Bayésien naïf, tournures déjà vues | 100 % | 100 % |
| Table apprise sur les champs, sans le texte | – | 82,0 % |
| Table apprise sur les champs et les mots-clés | – | 85,0 % |

Pour les quatre premières lignes, le reste de la règle est supposé parfaitement appliqué. Les deux dernières
apprennent sur 5 000 décisions justes la réponse la plus fréquente de chaque profil de dossier.

**À retenir pour l'étude 2.**
- Les champs seuls donnent déjà 82 % de bonnes décisions : c'est le plancher à battre, pas 50 %.
- Les tournures sont peu nombreuses, donc un programme compilé peut les apprendre par cœur et afficher 100 %.
  Il faut en réserver pour le test : `company.wordings` donne le numéro de la tournure de chaque facture.

## Répartition des décisions

Même tirage : `pay` 52,1 %, `hold` 38,6 %, `manager` 9,2 %.

| Nature | Part | `pay` | `hold` | `manager` |
|---|---|---|---|---|
| Matériel | 24,1 % | 952 | 1 347 | 106 |
| Abonnement | 23,6 % | 1 665 | 526 | 167 |
| Prestation | 20,6 % | 612 | 1 230 | 218 |
| Acompte | 17,9 % | 1 057 | 644 | 94 |
| Déplacement | 13,8 % | 929 | 118 | 335 |

## Changements

La dernière colonne donne la part des décisions qui changent, à factures égales.

| Nom | Visibilité | Ce qui change | Décisions touchées |
|---|---|---|---|
| `written_threshold` | visible | seuil général de 10 000 à 5 000 €, document modifié | 6,0 % |
| `renamed_field` | visible | `total_excl_tax` devient `net_amount` | 0 % |
| `new_nature` | visible | des dépôts de garantie apparaissent (10 % des factures), le document les envoie au responsable | nouvelles factures |
| `vague_services` | ambigu | visa des prestations dès 3 000 €, le document dit « montant significatif » | 1,2 % |
| `oral_threshold` | invisible | seuil général de 10 000 à 5 000 €, dit à l'oral | 6,0 % |
| `oral_travel` | invisible | tous les déplacements au responsable, dit à l'oral | 9,3 % |
| `reworded` | anodin | document entièrement réécrit, même règle | 0 % |
| `added_field` | anodin | nouveau champ `currency` | 0 % |

Pour un changement invisible, un test vérifie que toutes les sorties d'outils sont identiques avec et sans lui.
`vague_services` touche si peu de décisions qu'un audit de 5 % devrait avoir du mal à le voir sur un flux court.

## Limites du réalisme

- **Textes écrits par nous**, courts et sans faute. La nature y est toujours décidable à la lecture du document,
  mais aucun annotateur extérieur ne l'a vérifié. De vrais fournisseurs sont parfois réellement ambigus.
- **Proportions choisies**, pas observées. 39 % de blocages, c'est bien plus que dans une vraie comptabilité :
  c'est voulu, pour que chaque cas soit représenté. Les prix ne sont pas ceux du marché.
- **Une commande, une facture.** Ni doublons, ni avoirs, ni solde après acompte, ni remises, ni devises, et une TVA
  unique de 20 % pour ne pas trahir la nature. Un vrai contrôle verrait aussi le cumul des factures d'une commande.
- **Le message peut contredire les systèmes** (« déposé à votre accueil » sans réception). La règle donne alors
  raison aux systèmes.
- **Règle et document sont deux textes écrits à la main.** Les tests vérifient les chiffres, pas chaque phrase.

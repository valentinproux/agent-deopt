# Compilateur : des traces au programme

`deopt.compiler` transforme les traces d'un agent en un petit programme : quels outils appeler, quelles règles
appliquer, et à quelles conditions s'y fier. Compiler n'appelle aucun modèle, sauf le classifieur de texte que l'on
injecte, une fois par texte différent.

```python
from deopt.compiler import Program, ProgramExecutor, TextLabel, compile_traces

nature = TextLabel("nature", ("get_invoice.lines[].description", "get_invoice.message"), NATURES)
program = compile_traces(traces, environment.tools, [nature], classifier)
executor = ProgramExecutor(Program.from_json(program.to_json()), classifier)
executor.run(case_id, environment)  # Trace, decision None si le programme s'abstient
executor.attempt(case_id, environment)  # la même, avec la règle appliquée ou les hypothèses rompues
```

## Fonctionnement

1. **Plan d'appels** (`plan.py`). Pour chaque argument, on cherche la valeur parmi ce que l'agent avait déjà lu :
   identifiant du cas, champ d'un résultat, constante. L'origine retenue doit expliquer 95 % des traces, et le
   programme garde le compte. Sinon la compilation refuse et cite les meilleures pistes.
   Si deux origines expliquent aussi bien les traces, le programme en prend une et suppose qu'elles sont égales. Un cas
   où elles diffèrent revient à l'agent. Un outil d'écriture n'entre jamais dans le plan.
2. **Caractéristiques** (`features.py`). Champs, `count` et `sum` sur les listes, `ratio` entre deux systèmes,
   `equal` entre deux textes, `lowest` et `highest` pour comparer deux listes ligne à ligne (reçu sur facturé).
   Les identifiants, et ce qui n'en est qu'un autre nom, sont exclus.
3. **Règles** (`rules.py`). Un arbre de décision élagué par validation croisée, lu feuille par feuille. Deux ajouts :
   - un fait qui tranche seul mieux que l'arbre passe devant (« fournisseur suspendu : bloquer »), au lieu d'être
     réappris dans chaque branche ;
   - un seuil appris devient le nombre le plus rond que les traces laissent possible, ou un nombre cité par le document
     de règles s'il est à moins de 5 % et n'ajoute aucune erreur sur les traces.

   Une feuille où les traces s'accordent à moins de 80 % ne décide pas.
4. **Hypothèses** (`program.py`). Empreinte du document, forme et type des résultats, catégories connues (vues au
   moins 5 fois), plages élargies de moitié, égalités. `broken_assumptions` rend la liste de celles qu'un cas contredit.
5. **Exécution** (`executor.py`). Le document est lu en premier. Le programme s'arrête à la première lecture qui
   contredit une hypothèse, avant le classifieur et sans rien soumettre.

Si l'agent saute des lectures parce qu'il peut déjà décider, les dossiers complets ne sont plus représentatifs.
Au-delà de 10 % de traces incomplètes, la compilation refuse. `complete_traces` refait alors ces lectures sans modèle,
à condition que les données n'aient pas bougé.

## Un programme produit

Entreprise factice des tests, 500 traces, 2 % de décisions fausses, appels inutiles et mélangés. Sortie de
`program.describe()`, trois règles sur sept :

```
Plan
  read_policy()
  get_invoice(invoice_id = case_id [500/500])
  get_purchase_order(order_id = get_invoice.order_id [447/447])
  get_receipts(order_id = get_invoice.order_id [447/447])
  get_supplier(supplier_id = get_invoice.supplier_id [500/500])
Rules
  hold when get_supplier.blocked is True [15 traces, 100%]
  pay when get_purchase_order.amount <= 9720.0
    and ratio(get_invoice.amount, get_purchase_order.amount) <= 1.040007
    and ratio(get_invoice.quantity, sum(get_receipts.receipts[].quantity)) <= 1.0 [229 traces, 97%]
  hold when get_purchase_order.amount <= 9720.0
    and ratio(get_invoice.amount, get_purchase_order.amount) > 1.040007 [80 traces, 98%]
```

La vraie règle dit 1,05 et 10 000 € **sur la facture**. Le programme a pris le montant de la commande, presque
toujours voisin : il décide bien sur ces données, mais pas pour la bonne raison. Les règles se relisent, et doivent l'être.

Le JSON contient la même chose en structuré : `plan`, `texts`, `rules`, `assumptions`, `evidence`, `version`.

## Mesures

La justesse porte sur les dossiers que le programme décide ; « laissé » est la part rendue à l'agent. Entre
parenthèses, la pire graine.

### Environnement de factures

`tests/compiler/measure_erp.py`, 3 graines. Les traces recopient la vérité avec 1 % d'erreurs : ce n'est pas un
vrai agent. Apprentissage sur les tournures `train`, mesure sur 1 500 factures `test` par graine. « Près d'un seuil » :
à 20 € ou un demi-point d'une limite qui s'applique au dossier (428 dossiers en tout). Mesures refaites sur la
version 3 de l'environnement, la version gelée.

| Traces | Classifieur | Justesse | Laissé | Près d'un seuil | Laissé |
|---|---|---|---|---|---|
| 300 | parfait | 90,3 % (88,1) | 17,6 % | 75,2 % (58,9) | 19,4 % |
| 1 000 | parfait | 97,3 % (97,0) | 2,6 % | 93,3 % (92,3) | 6,6 % |
| 1 000 | parfait, sans les nombres du document | 96,9 % (96,3) | 2,8 % | 88,9 % (84,6) | 6,8 % |
| 3 000 | parfait | 99,3 % (99,2) | 0,6 % | 96,2 % (95,1) | 0,9 % |
| 3 000 | parfait, sans les nombres du document | 99,2 % (98,9) | 0,5 % | 96,0 % (95,1) | 0,9 % |
| 1 000 | mots-clés | 87,1 % (85,3) | 36,4 % | 79,5 % (74,0) | 40,6 % |
| 1 000 | aucun | 86,8 % (84,4) | 35,1 % | 80,3 % (74,0) | 38,2 % |
| 3 000 | mots-clés | 90,6 % (89,2) | 39,2 % | 85,1 % (80,9) | 39,3 % |
| 3 000 | aucun | 90,9 % (89,6) | 39,4 % | 85,2 % (81,7) | 38,8 % |

- **Sans comprendre le texte, le programme n'a rien de mieux que le plancher.** Forcé de tout décider
  (`--forced`, 1 000 traces), il atteint 75,8 % sans texte et 75,9 % avec les mots-clés. La table sur les champs de
  [`environnement.md`](environnement.md) fait 77,2 %. Son seul mérite est de rendre plus d'un tiers des dossiers.
- **Les erreurs se concentrent près des seuils.** Les nombres du document y aident avec 1 000 traces (+4 points), pas
  avec 3 000 ni avec 300 : les règles elles-mêmes manquent alors.
- **Il faut environ 1 000 traces** pour atteindre 97 %, et 3 000 pour 99 %.
- Le classifieur parfait est une borne haute. Avec un vrai modèle, ses erreurs s'ajouteront.

### Entreprise factice, règle plus simple

`tests/compiler/measure.py`, 5 graines, 1 000 dossiers tenus à part, traces bruitées. « Avec texte » : le message
peut signaler un litige.

| Traces | Décisions fausses | Champs seuls | Laissé | Avec texte | Laissé |
|---|---|---|---|---|---|
| 50 | 5 % | 87,1 % (79,6) | 41,5 % | 90,1 % (81,3) | 40,4 % |
| 100 | 5 % | 98,1 % (96,1) | 7,5 % | 95,7 % (92,4) | 10,3 % |
| 200 | 5 % | 97,0 % (95,3) | 3,7 % | 96,8 % (94,0) | 2,9 % |
| 500 | 5 % | 99,3 % (98,2) | 0,0 % | 99,2 % (98,5) | 0,0 % |
| 1 000 | 5 % | 99,4 % (98,8) | 0,0 % | 99,5 % (99,0) | 0,0 % |

Sans décision fausse, l'écart est de moins d'un point à partir de 100 traces, sauf « avec texte » à 100 traces
(97,2 %). Des erreurs **systématiques** de l'agent seraient en revanche apprises comme des règles.

## Limites

- **Un changement sans trace dans les données reste invisible.** Une consigne orale ne rompt aucune hypothèse, un
  test le montre. D'où les audits.
- **Les gardes sont prudentes.** Un document reformulé ou un champ ajouté sans effet arrêtent aussi le programme.
- **Une situation jamais vue n'est pas toujours arrêtée**, par exemple deux valeurs connues jamais vues ensemble.
- **Un appel par outil et par dossier.** Pas de boucle, pas d'élément choisi dans une liste, pas d'argument calculé.
- **Vocabulaire fixe** : ni différence entre montants, ni calcul de dates, ni montant écrit en texte (« 12,50 »).
- **Un texte à plus de 50 valeurs** est ignoré et n'a pas de garde, sauf s'il est confié au classifieur.
  Les étiquettes sont choisies par une personne, pas découvertes.
- **Les nombres du document sont repris sans être compris.** Une expression régulière les extrait, et 5 000 peut
  s'accrocher à une règle qui ne le concerne pas si les traces ne le contredisent pas.
- **Les règles sont longues** : 21 à 23 pour 1 000 factures, 29 à 32 pour 3 000. Chacune se lit, l'ensemble moins.
- Réglages (5 exemples, 80 %, 95 %, 5 %) choisis à la main. La méthode a été mise au point sur d'autres graines
  du même environnement : elle lui est sans doute un peu ajustée.

## Inspirations

- *Compiling Agent Traces into Typed Workflows* ([arXiv 2611.36322](https://arxiv.org/abs/2611.36322), code Apache-2.0) :
  un graphe `EXECUTE`, `DECIDE`, `GENERATE`, où le modèle n'intervient que dans les nœuds qui le déclarent. On en garde
  l'idée d'une décision bornée par une liste d'étiquettes (`TextLabel`). Là-bas, un agent LLM écrit le programme ; ici, il
  est déduit par comptage et par un arbre, donc bien plus limité mais reproductible.
- [OpenWorkCompiler](https://github.com/baryonlabs/workcompiler) : descendre chaque étape vers le moyen le moins cher
  qui suffit.

Aucun code n'en est repris.

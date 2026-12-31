# Démo d'une minute

Deux copies du même programme compilé contrôlent les mêmes factures : à gauche sans surveillance, à droite avec
agent-deopt. On change une règle en direct et on regarde les euros payés contre la règle en vigueur.

**C'est une simulation sur des factures synthétiques, sans modèle de langage.** L'interface le dit aussi.

![La démo après un changement de seuil donné à l'oral](images/demo.png)

## Lancer

Depuis la racine du dépôt, dans deux terminaux (Node 22 ou plus récent pour l'interface) :

```bash
uv run --group demo uvicorn demo.api.app:app --port 8000
npm --prefix demo/web ci && npm --prefix demo/web run dev   # puis http://localhost:5173
```

## Déroulé conseillé

1. Laisser passer quelques secondes : les deux côtés décident la même chose, les compteurs restent près de zéro.
2. Cliquer sur *Lower the limit, tell no system*. Rien ne tombe en panne. Les deux compteurs montent.
3. À droite, les audits finissent par déclencher l'alarme : la référence décide de tout, un nouveau programme est
   appris puis testé, et il reprend la main. À gauche, la perte continue sans aucune alerte.
4. *Reset* rejoue les mêmes factures : on peut comparer avec les autres changements.

| Bouton | Scénario de l'étude 1 | Vu par |
|---|---|---|
| Lower the limit, tell no system | `oral` | audits |
| Lower the limit, update the policy | `announced` | sonde du document, dès la première facture |
| Send transport to a manager | `exemption` | audits |
| Add a supplier category | `new_category` | gardes |

Les changements se cumulent, sauf les deux premiers qui fixent le même seuil.

## Ce que la démo montre vraiment

- Les réglages sont ceux de l'amendement 1 : 5 % d'audits, tolérance de 2 %, 1 000 audits avant une fausse alarme.
- La page montre **un seul flux**, pas une moyenne. Les chiffres à citer sont ceux de
  [l'étude](resultats-etude-1.md). La graine est 0, la première : elle n'a pas été choisie pour son résultat.
- La perte en euros n'est connue que parce que le simulateur connaît la vraie règle.
- La référence se trompe dans 1 % des cas. Le compteur de droite peut donc monter même quand elle décide.
- La référence est supposée connaître la nouvelle règle. Pour une consigne orale, c'est une personne.
- *Fallback* et *Rebuilding* découpent une même phase : 60 % des décisions de la référence servent à apprendre,
  40 % à tester le nouveau programme.

## Fonctionnement

| Fichier | Rôle |
|---|---|
| `demo/api/engine.py` | la logique de `runtime.run`, facture par facture |
| `demo/api/simulation.py` | un flux, deux moteurs, les changements de règle |
| `demo/api/sessions.py` | simulations en mémoire : 50 au plus, 30 minutes d'inactivité |
| `demo/api/app.py` | API FastAPI |
| `demo/web/` | interface React, TypeScript et Vite |

`runtime.run` a besoin du flux entier. Le moteur de la démo garde la même logique sous forme d'état ;
`tests/demo` vérifie des décisions et des alarmes identiques sur les neuf scénarios et quatre politiques, et qu'un
changement en direct donne exactement le flux de l'étude.

La page fait avancer le temps : elle demande quelques factures toutes les 250 ms et reçoit l'état complet. Rien ne
tourne sur le serveur entre deux requêtes, et la pause consiste à ne plus demander. Les simulations vivent dans un
seul processus : il faut donc un seul worker uvicorn.

## La page Review

L'onglet *Review* (`#review`) montre la file de vérification humaine sur des factures plus riches, avec un programme
simulé. Donner la consigne orale tôt : après une centaine de revues normales, l'alarme peut ne jamais sonner sur ce
flux. Détails : [`revue-humaine.md`](revue-humaine.md).

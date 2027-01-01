# Feuille de route

## Étape 1 : la surveillance, en simulation
- [x] État de l'art, protocole, étude 1, amendement 1
- [x] Suite de l'étude 1 : taux d'audit, probation, changements progressifs, calendrier fixe ([résultats](resultats-etude-1-suite.md))

## Étape 2 : de vrais agents
- [x] Environnement de factures avec outils, version 3, gelée : tournures réservées au test, cas au ras des seuils
- [x] Agent de référence, modèle local ou API, avec plafond de dépense
- [x] Compilation des traces en règles lisibles, mesurée avec un classifieur simulé
- [x] File de vérification humaine, à l'aveugle
- [ ] Porte A : mesurer un vrai modèle sur 100 factures ([marche à suivre](lancer-etude-2.md))
- [ ] Petit modèle réel pour l'étape sémantique
- [ ] Protocole de l'étude 2 : [brouillon](protocole-etude-2.md), à figer avant les mesures
- [ ] Comparaison avec un compilateur publié sur AppWorld

**Porte** : la référence doit être assez fiable pour arbitrer. Sinon l'audit devient humain et le produit change.

## Étape 3 : le produit
- [x] Démo d'une minute sur la simulation : on change une règle en direct
- [ ] Démo branchée sur le vrai programme compilé et son agent
- [ ] Mise en ligne

## Étape 4 : l'usage
- [ ] Trois à cinq personnes qui traitent des factures ou exploitent des agents
- [ ] Article court si l'étude 2 confirme l'étude 1

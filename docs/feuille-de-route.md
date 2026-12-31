# Feuille de route

## Étape 1 : la surveillance, en simulation
- [x] État de l'art, protocole, étude 1, amendement 1
- [ ] 1d : taux d'audit de 1 à 20 % et taux d'erreur de la référence de 0 à 5 %
- [ ] 1e : après un changement de document, période de probation (audits renforcés) plutôt que reconstruction immédiate
- [ ] 1f : changement progressif, et changements successifs

## Étape 2 : de vrais agents
- [ ] Environnement de factures avec outils (commandes, réceptions, fournisseurs, document de règles)
- [ ] Agent de référence sur un modèle Mistral, derrière une interface unique, testable sans clé
- [ ] Compilation des traces en programme : code d'abord, petit modèle pour les étapes sémantiques
- [ ] Protocole de l'étude 2, écrit avant les mesures
- [ ] Comparaison avec un compilateur publié sur AppWorld

**Porte** : la référence doit être assez fiable pour arbitrer. Sinon l'audit devient humain et le produit change.

## Étape 3 : le produit
- [ ] API FastAPI et interface React : flux, étape la moins chère pour chaque décision, compteur d'euros
- [ ] Démo d'une minute : on change une règle en direct
- [ ] Mise en ligne

## Étape 4 : l'usage
- [ ] Trois à cinq personnes qui traitent des factures ou exploitent des agents
- [ ] Article court si l'étude 2 confirme l'étude 1

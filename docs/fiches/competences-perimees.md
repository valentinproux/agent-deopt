# When Agent Skills Go Stale (arXiv 2611.22525)

Akgül et al. (USC, AWS). [Article](https://arxiv.org/abs/2611.22525). Lecture : corps et annexes, outillée.

**Question.** Une compétence enregistrée reste-t-elle utile quand son environnement évolue ?

**Méthode.** Quatre environnements, deux modèles. Des contrôles tirés d'exécutions réussies sont rejoués sans modèle. Un
conflit confirmé entraîne une réparation locale validée, sinon une reconstruction complète.

**Chiffres clés**
- Une compétence périmée peut coûter plus de 10 points de réussite, ou près de 40 % de coût en plus, par rapport à aucune
  compétence.
- Sur TB-2, le rejeu repère 34 conflits sur 51 ; les 17 autres touchent des contenus hors des propriétés suivies.
- Sur 62 changements équivalents, 7 alertes, dont 2 mènent à une réparation inutile.
- Formulaires fiscaux : maintenance amortie en 21 à 42 utilisations environ, par rapport au retrait de la compétence.

**Limites.** Une famille de modèles, petits jeux, un changement à la fois.

**Ce que nous en tirons**
- Un tiers des conflits manqués dans ce test : un chiffre publié qui motive une couche derrière les contrôles gratuits. Il
  ne dit rien de la fréquence réelle.
- La vérification en deux temps réduirait nos reconstructions inutiles sur `reworded`.
- Exprimer le coût d'une reconstruction en nombre d'utilisations est parlant pour un métier.

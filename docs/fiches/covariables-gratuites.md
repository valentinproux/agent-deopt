# The First-Order Value of Free Covariates in Budgeted Risk Monitoring (arXiv 2611.00576)

Cao. [Article](https://arxiv.org/abs/2611.00576). Lecture : corps et annexes, outillée ; preuves non vérifiées.

**Question.** Les entrées d'un modèle se voient gratuitement, ses erreurs coûtent une étiquette. Où dépenser le budget ?

**Méthode.** Trois stratégies alimentent une alarme de type e-detector : demander des étiquettes quand les entrées bougent
(C), selon les seules étiquettes passées (L), ou les deux avec un budget partagé (hybride). Les entrées ne déclenchent
jamais l'alarme seules.

**Chiffres clés**
- Quand les entrées bougent, le meilleur contrôleur sans covariables met 3,4 à 19,5 fois plus de temps que C, sur deux
  jeux de données réels.
- Quand seules les étiquettes changent (TravelTime, budget 0,2 %), C ne détecte rien sur 500 flux ; L échoue sur 2 et
  l'hybride sur 49.
- Un changement bénin des entrées peut pousser C à demander presque toutes les étiquettes.

**Limites.** Théorie favorable à C établie pour un décalage gaussien fixe. Le budget est calibré avant le changement et ne
borne pas la dépense après. Deux tâches issues de la même source. Rien sur ce qui suit l'alarme.

**Ce que nous en tirons**
- Notre scénario `oral` y figure déjà sous une autre forme : règle changée, entrées identiques. L'attente d'un audit y est
  incompressible.
- L'hybride protège des deux cas, mais ralentit le cas sans trace.
- Borne à citer pour notre moniteur : la probabilité de fausse alarme en m audits est au plus m/A.

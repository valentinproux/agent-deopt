# Trace2Policy (arXiv 2606.10457)

Zha, Wang, Zhou, Song (SF Express). [Article](https://arxiv.org/abs/2606.10457). Lecture : corps complet, outillée.

**Question.** Peut-on retrouver les règles tacites d'experts à partir de leur travail, puis les améliorer par l'analyse
des erreurs ?

**Méthode.** Les traces d'auditeurs de dommages logistiques donnent un premier jeu de règles. Les erreurs sont groupées
par cause, corrigées par petites touches, et une correction qui dégrade l'historique est refusée. La version de production
est un programme Python d'environ 1 200 lignes, sans appel à un modèle.

**Chiffres clés**
- Mêmes règles, benchmark d'entraînement : 79,6 % en Python, 69,8 % en prompt. L'écart mêle forme et travail d'ingénierie.
- Sur 139 cas tenus à l'écart, le programme tombe à 74,1 %, sous une variante LLM à 82,7 %.
- Activer le repli sur un LLM fait perdre 1,0 à 4,3 points selon le benchmark.
- 22 jours de production ; une correction démarre dès 5 erreurs semblables.

**Limites.** Un seul domaine principal, petits jeux tenus à l'écart. Les auditeurs voient l'avis du programme avant de
juger, ce qui peut gonfler l'accord. Tous les cas sont relus ; en relire moins est un projet. Le seuil de 5 erreurs n'a
ni test statistique ni contrôle des fausses alarmes. Pas de perte en argent.

**Ce que nous en tirons**
- C'est le travail le plus proche : la boucle existe déjà en production. Notre différence tient au budget et à sa mesure.
- « 5 erreurs semblables » est une règle simple à ajouter à nos comparaisons.
- Le repli n'est pas sûr par nature : il faut mesurer la référence. Et l'auditeur doit juger **sans voir** la décision.

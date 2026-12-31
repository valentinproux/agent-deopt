# When to Retrain (arXiv 2608.19488)

[Article](https://arxiv.org/abs/2608.19488). Lecture : corps complet, outillée.

**Question.** Avec un nombre limité de réentraînements, faut-il suivre un calendrier ou attendre un signal de dérive ?

**Méthode.** Quatre politiques : calendrier fixe, seuil d'erreur, détecteur ADWIN, aucun réentraînement. Budget de 5, 10
ou 20 réentraînements sur 10 000 pas, avec délai de mise en service. Classifieur linéaire, flux synthétiques et réels.

**Chiffres clés**
- Modèle figé entre deux réentraînements, dérive brutale : le calendrier gagne 8,6 points sur le seuil et 9,0 sur ADWIN.
- Dérive graduelle : 9,8 et 16,0 points.
- Dérive récurrente : léger avantage aux politiques réactives, non significatif.
- Le seuil d'erreur gaspille souvent son budget avant la dérive ; ADWIN dépense peu et voit mal la dérive graduelle.

**Limites.** Étiquette supposée immédiate pour chaque cas, coût fixe par réentraînement, modèle linéaire, peu de flux
réels.

**Ce que nous en tirons**
- L'objection la plus gênante : l'étude 1 n'a pas de politique « reconstruire toutes les N factures ». Il faut l'ajouter à
  nombre d'appels à la référence égal.
- Leur contexte diffère : ils ont toutes les étiquettes, nous les payons. Le résultat ne se transpose pas sans mesure.

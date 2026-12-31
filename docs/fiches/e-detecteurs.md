# E-detectors (arXiv 2203.03532)

Shin, Ramdas, Rinaldo. [Article](https://arxiv.org/abs/2203.03532). Lecture : corps et une grande partie des annexes,
outillée ; preuves non refaites.

**Question.** Comment détecter un changement sans connaître les lois avant et après, avec une garantie à distance finie ?

**Méthode.** Un e-detector est un processus positif dont l'espérance, à tout temps d'arrêt, ne dépasse pas l'espérance de
ce temps. On en construit en sommant (Shiryaev-Roberts) ou en maximisant (CUSUM) des e-processus lancés à chaque instant.

**Résultats clés**
- Alarme au seuil 1/α : durée moyenne avant fausse alarme d'au moins 1/α, sans indépendance ni loi identique.
- Une moyenne à poids fixes d'e-detectors en est un. Un maximum sur les paramètres, en général non.
- Délai du bon ordre de grandeur pour certaines familles, sous hypothèses plus fortes après le changement.
- Dans leurs simulations, un CUSUM qui connaît les lois garde le plus petit délai au pire cas.

**Limites.** Garantie en moyenne, pas en probabilité sur toute la vie du système. Le choix des paramètres du mélange reste
ouvert. Le tirage aléatoire des audits n'est pas traité explicitement.

**Ce que nous en tirons**
- Notre résultat 1b, CUSUM devant e-detector, n'a rien d'anormal : c'est le prix de l'absence d'hypothèses.
- La moyenne par segment est justifiée ; alerter sur le segment le plus fort, au même seuil,
  perdrait la garantie.
- À écrire chez nous : le tirage uniforme des audits ne dépend pas de la facture, donc la moyenne conditionnelle des
  désaccords audités reste sous la borne supposée.

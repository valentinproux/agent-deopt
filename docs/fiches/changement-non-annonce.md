# When Nothing Announces the Change (arXiv 2611.40585)

Ren, Zhang. [Article](https://arxiv.org/abs/2611.40585). Lecture : environ deux tiers, outillée ; la fin de la section 7,
la discussion et les annexes ne sont pas lues.

**Question.** La mémoire d'un agent peut-elle rester fiable si une base ou une API change sans aucun signal ?

**Méthode.** Chaque souvenir porte un certificat : des sondes en lecture qui revérifient ses prémisses au moment de
l'utiliser. Le banc StaleWorld compare 787 tâches AppWorld avec et sans changement.

**Chiffres clés**
- Une mémoire classique passe de 0,834 à 0,184 après le changement ; avec certificats, de 0,807 à 0,706.
- Aucune réponse périmée acceptée sur 4 615 utilisations vérifiées.
- Des certificats limités aux premiers rangs d'une liste ratent 18 changements profonds sur 18 ; un balayage complet les
  voit, pour environ trois fois le coût.

**Limites.** La protection vaut pour les prémisses couvertes. Dans la partie lue, aucun audit par échantillon n'est
proposé pour le reste.

**Ce que nous en tirons**
- « Silencieux » y veut dire *non annoncé*, mais visible par une requête. Nous devons dire « sans trace observable ».
- Les sondes restent la bonne première ligne : presque gratuites et très précises là où elles voient.
- L'audit s'ajoute à leur angle mort ; il ne les remplace pas.

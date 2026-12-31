# Revue humaine

## Pourquoi

Quand une règle change à l'oral, aucun système ne le montre. Un modèle qui relit le document confirmera l'ancienne
règle, comme le programme. Seule une personne qui connaît la consigne peut voir l'erreur. `deopt.review` lui fait
revoir une petite part des décisions, et ses réponses alimentent l'e-detector de `deopt.monitor`.

Si personne dans l'équipe ne connaît la consigne, la revue ne voit rien non plus.

## Fonctionnement

```python
queue = ReviewQueue(ReviewConfig(secret="...", rate=0.02), "review.db")

queue.register(case_id)  # 1. tirage, écrit avant la décision
queue.record(case_id, "pay", facts)  # 2. décision du programme
case = queue.next_case("ana")  # 3. le dossier, sans la décision
queue.answer(case.case_id, "ana", "manager", "nouvelle consigne")  # 4. réponse, puis révélation
queue.status()  # taux, alarme, avertissements
explain(queue.readings())  # ce que les désaccords ont en commun
```

Un dossier tiré est *à revoir*, puis *revu*, *passé* ou *expiré* (5 jours par défaut). Tout est un registre SQLite où
rien n'est effacé ; l'état et l'alarme sont recalculés à partir de lui. Après correction du programme,
`queue.restart(note)` recommence le test.

### Les points délicats

| Risque | Choix | Ce qu'il coûte |
|---|---|---|
| Choisir les dossiers selon la décision | Le tirage dépend de l'identifiant et d'un secret (HMAC). Il est écrit avant : `record` refuse un dossier non tiré | Il faut garder le secret, sinon un fournisseur peut savoir quelles factures seront relues |
| Se laisser influencer | Revue à l'aveugle : `next_case` ne donne pas la décision, `reveal` la refuse à qui n'a pas répondu | Un peu plus lent que de valider une proposition |
| Réponses tardives ou dans le désordre | Le détecteur lit dans l'ordre du tirage. Il attend un dossier ouvert jusqu'à son expiration. Une réponse après l'échéance est gardée pour écrire la règle, pas pour le test | L'alarme peut attendre jusqu'à 5 jours ; `waiting` compte les réponses en attente |
| Passer surtout les cas difficiles | Le taux sans réponse est affiché, en tout et par décision du programme, avec un avertissement au-delà de 10 %. Un second calcul compte chaque absence comme un désaccord et prévient s'il ferait sonner l'alarme | Des avertissements parfois inutiles : ce pire cas est pessimiste |
| Deux relecteurs | Un dossier ouvert est réservé 30 minutes. 10 % des dossiers sont lus deux fois : l'écart entre personnes aide à régler la tolérance. Seule la première réponse nourrit le détecteur | 10 % de travail en plus ; `conflicts` liste les cas à trancher |
| Corriger sa réponse après la révélation | La correction vaut pour la facture et pour écrire la règle. Le détecteur garde la première réponse, la seule donnée à l'aveugle | Une faute de frappe compte comme un désaccord ; la tolérance est là pour ça |

La tolérance est de 4 % de désaccords : fautes de la personne plus erreurs normales du programme. Le seuil est de
1 000 : la probabilité d'une fausse alarme en *m* revues est au plus *m*/1 000, **si** la part de désaccords normaux
reste sous 4 %. Un programme qui se trompe plus souvent fera sonner l'alarme sans qu'aucune règle ait changé.

### Du désaccord à la règle

`explain` groupe les désaccords par sens (programme vers personne). Il essaie ensuite toutes les descriptions simples :
une valeur de champ commune, une fourchette de montants, ou les deux. Il garde celle qui couvre le plus de désaccords en
touchant le moins d'accords, et la plus courte à égalité. Exemple tiré des tests :

> 5 of 6 disagreements: service, amount in euros between 5,000 and 10,000. The program pays, the person asks for a
> manager.

Il donne aussi le nombre d'accords qui correspondent à la description et le plus grand montant accepté sous la
fourchette : la limite cherchée est entre les deux. C'est une piste à vérifier, pas une preuve.

## Charge de travail

Pour 5 000 factures par mois et **3 minutes par dossier. Ces deux chiffres sont des hypothèses** ; la table `openings`
donne l'heure d'ouverture, donc le temps réel. Doubles lectures (10 %) comprises, 21 jours ouvrés.

| Taux | Lectures par mois | Par jour | Temps par mois | Factures avant l'alarme (médiane simulée) | Soit |
|---|---|---|---|---|---|
| 1 % | 55 | 2,6 | 2 h 45 | 3 120 | 19 jours |
| 2 % | 110 | 5,2 | 5 h 30 | 1 533 | 9 jours |
| 5 % | 275 | 13,1 | 13 h 45 | 577 | 4 jours |

Il faut à peu près le même nombre de revues quel que soit le taux : payer plus de revues achète de la rapidité. 2 % est
un point de départ raisonnable. Ces délais valent pour un changement qui touche 14 % des décisions ; voir plus bas pour un
petit changement. Ils (jours calendaires, 30 par mois) ignorent le temps de réponse des personnes.

## Simulation

`python -m deopt.review.simulation` : 40 graines, flux de l'étude 1 (30 000 factures), seuil abaissé à l'oral de 10 000
à 5 000 € à la 6 000e. **Ce n'est pas une étude** : la personne est simulée, avec 2 % d'erreurs. Le changement rend
fausses 14,2 % des décisions du programme, ce qui est beaucoup.

| Personne | Taux | Alarme après le changement | Fausse alarme | Revues avant l'alarme : médiane | 9e décile | Sans réponse |
|---|---|---|---|---|---|---|
| À l'aveugle | 5 % | 40/40 | 0/40 | 34 | 69 | 0 % |
| Voit d'abord le programme, le suit une fois sur deux | 5 % | 40/40 | 0/40 | 149 | 270 | 0 % |
| Passe la moitié des factures touchées par la règle | 5 % | 40/40 | 0/40 | 92 | 201 | 5,7 % |
| À l'aveugle | 2 % | 40/40 | 0/40 | 29 | 67 | 0 % |
| À l'aveugle | 1 % | 40/40 | 0/40 | 34 | 75 | 0 % |

« Une fois sur deux » est une hypothèse, pas une mesure de l'influence réelle. À noter : la personne qui évite les cas
touchés ne laisse que 5,7 % des dossiers sans réponse, donc **l'avertissement à 10 % ne se déclenche pas**. C'est
pourquoi le calcul du pire cas existe.

Sur la page de démonstration, la consigne ne touche que 5,8 % des décisions, et le test est bien plus lent. Un seul
flux, collègue simulé seul :

| Revues avant la consigne | Alarme à la revue | Revues après la consigne |
|---|---|---|
| 0 | 116 | 116 |
| 25 | 116 | 91 |
| 50 | 122 | 72 |
| 100 | **jamais** en 302 revues, fin du flux | plus de 200 |

Ce petit changement demande donc de 70 à plus de 200 revues, et non 30. À 2 % de 5 000 factures par mois, cela
fait de trois semaines à plus de deux mois.

## Page « Review »

Lancer la démo ([mode d'emploi](demo.md)) puis ouvrir `http://localhost:5173/#review`. Touches 1, 2, 3 pour l'action,
une raison, Entrée. *Hear a new instruction* donne une consigne orale. *Let the colleague check 25* fait avancer le test.

Le programme est simulé : il applique la règle écrite, avec 1,5 % d'erreurs. Le collègue simulé connaît la consigne et
se trompe dans 2 % des cas. Une seule fonction, `_rule` dans `demo/api/review.py`, lit la vérité ; le vrai
programme compilé remplacera `simulated_program`. L'API n'envoie rien sur la décision avant la réponse : un test change la seule décision
du programme et vérifie que tout le JSON reste identique.

## Limites

- **Personne n'a testé la file.** Ni la durée d'une revue, ni la fatigue, ni l'effet réel de l'aveugle ne sont mesurés.
- Toutes les factures ont la même chance d'être tirées. Un changement rare mais cher se voit aussi lentement qu'un autre.
- Si l'équipe apprend la consigne en retard, l'alarme prend le même retard.
- Le pire cas et le taux sans réponse signalent un biais possible ; ils ne le corrigent pas.
- Le regroupement ne voit que les champs fournis, avec une condition sur une valeur et une fourchette au plus.
- Les noms de relecteurs sont déclarés, sans authentification. Un seul processus à la fois doit écrire dans le registre.
- La page ne permet pas de corriger une réponse ni la double lecture ; le noyau le permet.

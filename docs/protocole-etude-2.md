# Protocole de l'étude 2 : de vrais modèles

Statut : **brouillon, aucune mesure faite**. Il sera figé par un commit dédié quand la version 2 de
l'environnement et le compilateur seront intégrés. Tout changement ultérieur passera par un amendement daté.

## Question
L'étude 1 suppose une référence fiable à 99 % et un programme appris sans texte. Que reste-t-il de ses
conclusions quand la référence est un modèle de langage et que la décision dépend du sens d'un message ?

## Ce que la référence peut savoir
C'est le point que l'étude 1 laissait dans l'ombre. Un modèle lit le document de règles. Si une règle change à
l'oral, **il ne le sait pas plus que le programme** : son audit confirmera l'erreur. Il faut donc deux arbitres.

| Changement | Arbitre qui peut le voir |
|---|---|
| Document modifié, nouvelle nature, champ renommé | le modèle |
| Consigne orale | une personne, simulée par la vérité avec 2 % d'erreurs |

Tous les résultats sont donnés pour les deux arbitres. On s'attend à ce que l'audit par modèle échoue sur les
consignes orales ; si c'est le cas, le produit doit prévoir une file de vérification humaine.

## Étape A, porte d'entrée : la référence
100 factures, tournures de test, règle d'origine. Modèles : un Ministral en local, puis Mistral Large 4.
**Porte** : la borne basse à 95 % (Clopper-Pearson, unilatérale) de la justesse dépasse la meilleure méthode sans
compréhension du texte. Avec le plancher de 78 % mesuré sur la version 2
de l'environnement, il faut au moins 86 bonnes décisions sur 100. Le plancher est mesuré sur 5 000 autres factures aux
mêmes tournures : sur 100 factures, la meilleure de cinq méthodes bruitées déplacerait la barre au hasard.
Aucune consigne n'est retouchée sur ces 100 factures : les réglages se font sur 30 autres.
Si aucun modèle ne passe, l'étude s'arrête là et ce résultat est publié.

## Étape B : compiler
500 traces de la référence retenue, tournures d'entraînement. Le programme compilé garde une seule étape
sémantique, confiée à un petit modèle. Mesures sur 300 factures, tournures de test :
justesse, part d'abstention, appels de modèle, coût et latence, contre la référence sur les mêmes factures.

- **B1** : la justesse du programme est au plus 5 points sous celle de la référence.
- **B2** : le coût par facture baisse d'au moins 80 %.
- **B3** : sans étape sémantique, la justesse retombe au niveau du plancher. Si ce n'est pas vrai, le texte ne
  servait à rien et l'environnement est à revoir.

## Étape C : surveiller
Flux de 3 000 factures avec changement à la 1 000e. Le programme tourne réellement ; les réponses de l'arbitre
humain viennent de la vérité, celles de l'arbitre modèle sont demandées seulement pour les factures auditées.
Politiques : sans contrôle, gardes et sonde, audit, et la meilleure alternative simple de l'étude 1
(reconstruction périodique comprise). 10 graines pour l'arbitre humain, 2 pour l'arbitre modèle, faute de budget.

- **C1** : avec l'arbitre humain, l'audit réduit les euros payés contre la règle d'au moins 60 % sur une consigne orale.
- **C2** : avec l'arbitre modèle, la réduction sur une consigne orale est inférieure à 10 %.
- **C3** : sur un document modifié, la sonde suffit et l'audit n'apporte pas plus de 5 points.

## Budget
Estimation avant mesure : environ 0,017 € par facture avec Mistral Large 4, jetons supposés.

| Étape | Appels payants | Coût estimé |
|---|---|---|
| Réglage et porte A | 130 factures | 2,2 € |
| Traces B | 500 | 8,3 € |
| Comparaison B | 300 | 5,0 € |
| Audits C, arbitre modèle | environ 300 | 5,0 € |
| **Total** | | **20,5 €** |

Plafond du projet : 25 €. L'étape A donne le vrai coût ; s'il dépasse l'estimation de plus de 20 %, on réduit B
avant de continuer. Si Ministral en local passe la porte, tout devient gratuit et Large 4 ne sert que de témoin.

## Limites connues d'avance
Une seule entreprise inventée, des textes écrits pour l'étude, un seul fournisseur de modèles. L'arbitre humain est
simulé : il ne se fatigue pas et ne se laisse pas influencer par la réponse du programme.

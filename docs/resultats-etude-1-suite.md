# Étude 1, suite : résultats de 1d à 1g et corrections

Protocole : [`protocole.md`](protocole.md), amendements 2 à 5, chacun écrit et enregistré avant ses mesures.
**Tout est simulé, sans LLM.** Un verdict « indécis » veut dire que l'intervalle à 95 % contient le seuil prédit.
Intervalles : bootstrap apparié par graine, ou Clopper-Pearson pour une part de flux. Les verdicts sont calculés
par le code (`results/study*_predictions.csv`). Pour rejouer : `make results` ;
1d est de loin la plus longue.

« Payé contre la règle » est une **exposition** : ces factures étaient dues, il manquait la validation exigée.
« Réduction » : baisse de cette exposition par rapport au programme sans contrôle, en général sur les 8 000 factures
qui suivent le changement. Sauf mention contraire : audit à 5 %, tolérance 2 %, 1 000 audits en moyenne avant
fausse alarme, donc le réglage choisi après l'étude 1.

## L'essentiel
1. **À budget égal, l'audit bat le calendrier fixe** dans cette simulation, mais une règle naïve, « cinq désaccords
   semblables », fait aussi bien que l'e-detector.
2. **La référence doit être meilleure que la tolérance.** Si elle se trompe à 5 % quand on tolère 2 %, tous les flux
   sonnent sans raison. Mesurer la tolérance aide ; il faut aussi régler le détecteur sur l'horizon surveillé.
3. **Après un changement de document, tout auditer pendant 200 factures** évite presque toutes les reconstructions
   inutiles sans exposition notable, sauf si la règle entre en vigueur après cette fenêtre.
4. **Les petits changements échappent à l'audit** : un seuil abaissé de 10 000 à 9 000 € n'est réduit que de 22 %.

---

## 1d : taux d'audit et qualité de la référence (40 graines)

Part des flux **stables** avec au moins une fausse alarme :

| Erreurs de la référence | Tolérance fixe, audit 5 % | Fixe, 20 % | Tolérance qualifiée, 5 % | Qualifiée, 20 % |
|---|---|---|---|---|
| 0 % | 0 % | 0 % | 0 % | 2,5 % |
| 1 % | 5 % | 10 % | 12,5 % | 32,5 % |
| 3 % | 85 % | 100 % | 17,5 % | 42,5 % |
| 5 % | **100 %** | 100 % | 25 % | **52,5 %** |

![Fausses alarmes selon les erreurs de la référence](../results/false_alarms.png)

Le détecteur mesure des désaccords. Quand la référence se trompe plus que la tolérance, il alarme donc, et le coût est
réel : à 5 % d'erreurs et 5 % d'audits, la référence finit par traiter 64 % des factures d'un flux où rien ne change.

Réduction de l'exposition, tolérance fixe, référence à 1 % d'erreurs :

| Audits | 1 % | 2 % | 5 % | 10 % | 20 % |
|---|---|---|---|---|---|
| `oral` | 68 % | 82 % | 94 % | 97 % | 98 % |
| `exemption` | 35 % | 62 % | 81 % | 90 % | 94 % |

| Prédiction | Verdict | Mesure [intervalle] |
|---|---|---|
| D1 : ≥ 80 % de fausses alarmes à 5 % d'erreurs | Confirmée | 100 % [91 ; 100] |
| D1 : ≤ 10 % à 0 % d'erreurs | Confirmée | 0 % [0 ; 8,8] |
| D1 : ≤ 10 % à 1 % d'erreurs | Indécise | 5 % [0,6 ; 16,9] |
| D2 : tolérance qualifiée, ≤ 10 % dans les 20 cases | **Rejetée** | pire case 52,5 % [36 ; 68] |
| D3 : prix ≤ 5 points sur `oral` | Confirmée | −0,1 point [−0,3 ; 0,2] |
| D3 : prix ≤ 10 points sur `exemption` | Confirmée | 0,7 point [−2,4 ; 4,8] |
| D4 : `oral`, 1 % d'audits, réduction < 70 % | Indécise | 68 % [61 ; 74] |
| D4 : `oral`, 5 % d'audits, réduction ≥ 85 % | Confirmée | 94 % [92 ; 95] |
| D4 : de 5 à 20 % d'audits, gain < 8 points | Confirmée | 4,6 points [3,2 ; 6,2] |
| D4 : `exemption`, 1 % d'audits, réduction < 30 % | Indécise | 35 % [26 ; 44] |
| D5 : à 5 % d'erreurs, la référence traite > 30 % | Confirmée | 40 % [33 ; 47] |

**D5, le piège du retour.** Avec une référence à 5 % d'erreurs, même un programme parfait est en désaccord avec
elle dans 5 % des cas. Il passe difficilement sous la limite de 8 % exigée pour reprendre la main, et la
référence garde le travail : 55 % des 1 000 dernières factures sur `oral`.

### Régler la tolérance : proposition testée (amendement 5)
La tolérance qualifiée ne suffit pas, parce que la garantie porte sur une durée **moyenne** :
P(fausse alarme en m audits) ≤ m / A. Avec A = 1 000 et 2 400 audits par flux, elle ne dit rien.

1. Tolérance : borne supérieure à 95 % du désaccord sur les traces de qualification, jamais une valeur devinée.
2. A : audits prévus sur l'horizon, divisés par la probabilité de fausse alarme acceptée.

Pour 10 % acceptés, sur 100 nouvelles graines stables par case :

| Prédiction | Verdict | Mesure [intervalle] |
|---|---|---|
| X1 : ≤ 10 % de flux avec fausse alarme, quatre cases | Confirmée partout | 0 sur 100 [0 ; 3,6 %] |
| X2 : prix ≤ 10 points sur `oral` | Confirmée | 2,8 points [1,8 ; 4,0] |
| X2 : prix > 10 points sur `exemption` | Indécise | 7,6 points [4,1 ; 11,7] |

Sur ces graines, l'ancien réglage (A = 1 000) sonne à tort sur 5 à 26 % des flux. Zéro alarme montre aussi que la
borne est large : le détecteur est plus lent que nécessaire. Ce prix a été mesuré avec une référence à 1 % ; il
est plus lourd à 5 % : avec 5 % d'audits, 8 flux `exemption` sur 40 ne sont alors jamais détectés.

---

## 1e : reconstruire tout de suite, ou mettre en probation (100 graines)

Trois probations au même budget, environ 200 audits : 20 % pendant 1 000 factures, 50 % pendant 400, 100 % pendant 200.

| Réaction | Reconstructions inutiles (`reworded`) | Appels économisés | Exposition, `announced` | Exposition, `announced_late` |
|---|---|---|---|---|
| Reconstruire (actuel) | 100 % | – | 43 k€ | 568 k€ |
| Probation 20 % | 3 % | 237 | 147 k€ | **157 k€** |
| Probation 50 % | 3 % | 208 | 71 k€ | 499 k€ |
| Probation 100 % | 4 % | 195 | **48 k€** | 509 k€ |

| Prédiction | Verdict | Mesure [intervalle] |
|---|---|---|
| E1 : `rebuild` reconstruit toujours pour rien | Confirmée | 100 % [96 ; 100] |
| E1 : probation, ≤ 10 % de reconstructions inutiles | Confirmée (les trois) | 3 à 4 %, borne haute 9,9 % |
| E1 : ≥ 150 appels économisés | Confirmée (les trois) | 195 à 237, borne basse 176 |
| E2 : `probation_20` ajoute 50 à 250 k€ | Confirmée | 105 k€ [87 ; 123] |
| E2 : `probation_100` à moins de 15 k€ | Confirmée | 5 k€ [−0,2 ; 12] |
| E3 : `probation_20` rentable si > 99 % de changements sans effet | Confirmée | 99,8 % [99,7 ; 99,8] |
| E4 : `announced_late`, `probation_100` ajoute ≥ 100 k€ | Confirmée | 352 k€ [283 ; 425] |

**Lecture.** Ce qui compte est la part de factures payées sans vérification pendant la probation. À budget égal,
concentrer les audits détecte aussi vite sans rien laisser passer. Pour `probation_100`, l'exposition ajoutée se
confond presque avec zéro. En revanche, si la règle s'applique 500 factures après la mise à jour du document, la
probation courte se termine trop tôt, comme la reconstruction immédiate, qui apprend l'ancienne règle.
**Recommandation** : tout auditer pendant 200 factures, à partir de la **date d'effet** quand le document la donne.

E3 compte un euro d'exposition comme un euro perdu, ce qui est très pessimiste : la facture était due. Le seuil
baisse si l'on n'attribue qu'une fraction de ce montant au défaut de validation.

---

## 1f : changement progressif, changements successifs (100 graines)

| Scénario | Politique | Réduction | Part traitée par la référence |
|---|---|---|---|
| `gradual` | Fenêtre | 76 % | 17 % |
| | Audit | 82 % | 27 % |
| | Audit, traces récentes | **83 %** | 20 % |
| `double` | Fenêtre | 87 % | 11 % |
| | Audit | 92 % | 12 % |
| | Audit, traces récentes | 92 % | 12 % |
| `double_close` | Fenêtre | 90 % | 10 % |
| | Audit | 93 % | 12 % |
| | Audit, traces récentes | 93 % | 11 % |

| Prédiction | Verdict | Mesure [intervalle] |
|---|---|---|
| F1 : `gradual`, réduction ≥ 70 % | Confirmée | 82 % [80 ; 83] |
| F1 : la référence traite > 20 % | Confirmée | 27 % [24 ; 30] |
| F2 : les traces récentes économisent ≥ 5 points d'appels | Confirmée | 6,7 points [5,2 ; 8,3] |
| F2 : pour ≤ 5 points de réduction en moins | Confirmée | 1,5 point de **mieux** [0,6 ; 2,5] |
| F3 : `double`, alarme entre les deux changements ≥ 95 % | Confirmée | 100 % [96 ; 100] |
| F3 : alarme après le second ≥ 80 % | Confirmée | 98 % [93 ; 99,8] |
| F3 : réduction ≥ 80 % | Confirmée | 92 % [91 ; 93] |
| F4 : `double_close`, réduction ≥ 75 % | Confirmée | 93 % [92 ; 93] |
| F4 : les traces récentes appellent moins la référence | Confirmée, effet minime | 0,8 point [0,4 ; 1,2] |

Pendant un changement progressif, les traces mélangent deux règles et aucun programme ne se qualifie : c'est la
référence qui travaille, et la sécurité vient de là. Ne garder que la moitié récente des traces aide sans rien
coûter ici. La fenêtre et l'e-detector n'ont pas la même durée avant fausse alarme : leur écart n'est pas une
comparaison de statistiques.

---

## 1g : et un simple calendrier ? (40 graines, trois moments de changement)

« When to Retrain » (arXiv [2608.19488](https://arxiv.org/abs/2608.19488)) trouve qu'un calendrier fixe bat les
déclencheurs après une dérive brusque ou progressive. Ici, le calendrier reçoit exactement les appels à la
référence dépensés par `audit` sur le même flux, soit environ 1 000.

![Audits contre calendrier, à budget égal](../results/schedules.png)

| Politique | `oral` | `exemption` | Pire des deux | Erreurs sur `stable` |
|---|---|---|---|---|
| Audit uniforme, e-detector | 92 % | 81 % | 81 % | 0,11 % |
| Cinq désaccords semblables | 91 % | **82 %** | **82 %** | 0,12 % |
| Audit mixte | 93 % | 78 % | 78 % | 0,11 % |
| Audit au montant | **94 %** | 68 % | 68 % | 0,12 % |
| Tous les 1 000 | 86 % | 27 % | 27 % | 5,8 % |
| Tous les 2 000 | 83 % | 72 % | 72 % | 1,1 % |
| Tous les 3 000 | 79 % | 74 % | 74 % | 0,7 % |
| Tous les 6 000 | 63 % | 61 % | 61 % | 0,3 % |

| Prédiction | Verdict | Mesure [intervalle] |
|---|---|---|
| G1 : sur `oral`, `audit` bat les quatre calendriers | Confirmée | au moins 408 k€ de moins [248 ; 589] |
| G2 : sur `exemption`, le meilleur calendrier est à moins de 10 points | Indécise | 7,1 points derrière [3,8 ; 10,4] |
| G3 : sur `stable`, `every_2000` fait ≥ 2 fois plus d'erreurs | Confirmée | 9,8 fois [7,6 ; 12,7] |
| G4 : « cinq semblables » expose moins sur `exemption` | Indécise | −15 k€ [−41 ; 9] |
| G4 : et sonne à tort sur ≥ 10 % des flux stables | Indécise | 10 % [3 ; 24] |
| G5 : audit mixte, ≥ 10 points de mieux que le montant seul | Indécise | 9,6 points [6,5 ; 12,9] |
| G5 : mais pas mieux que l'audit uniforme | Confirmée | −3,6 points [−5,3 ; −2,0] |

**Pourquoi le calendrier perd ici.** Son budget est partagé entre des reconstructions, la plupart inutiles, donc chacune
apprend sur environ 80 à 500 traces. Il abîme un bon programme avant même que la règle change. Ce résultat ne
contredit pas l'article, dont le modèle, la dérive et le budget sont différents. Trois choix nous avantagent : un seul
changement par flux, un calendrier qui oublie les anciennes traces, et qui déploie sans test. Avec des changements
fréquents, l'ordre pourrait s'inverser.

**Ce que l'e-detector n'apporte pas.** Compter cinq désaccords semblables fait aussi bien, à un point près. Cette règle
n'a pas de garantie : ses fausses alarmes augmentent avec la durée, puisque le compteur ne redescend jamais. Sur nos
flux de 12 000 factures, la différence ne se voit pas.

---

## Corrections de la relecture

Une [relecture critique](relecture-etude-1.md) a trouvé ces défauts. Les points a à c refont ses calculs sur des
graines nouvelles : ce sont des réplications.

**a. Segments.** Chaque segment n'avance qu'avec ses propres audits, donc la somme des états respecte déjà la
garantie. La moyenne publiée exigeait un seuil quatre fois trop haut. Avec la somme (40 graines) :

| Prédiction | Verdict | Mesure [intervalle] |
|---|---|---|
| S1 : moins de 5 points perdus sur `oral` | Confirmée | 3,4 points perdus [2,3 ; 4,5] |
| S1 : un gain sur `exemption` | Confirmée | 4,2 points gagnés [2,1 ; 6,6] |

**b. Détecteurs après 200 audits normaux.** Nombre moyen d'audits avant l'alarme, 1 000 suites communes aux quatre
(erreur type : environ 3 audits pour la colonne 5 %, 1,5 pour 8 %, moins de 0,6 ensuite) :

| Départ | Détecteur | 5 % | 8 % | 15 % | 30 % |
|---|---|---|---|---|---|
| À froid | Fenêtre | 124 | 69 | 50,6 | 50,0 |
| | CUSUM | 121 | 55 | 22,1 | 10,4 |
| | E-detector calibré | 141 | 72 | 30,8 | 13,9 |
| | E-detector, seuil théorique | 163 | 79 | 32,7 | 14,7 |
| En régime | Fenêtre | 115 | 53 | 23,0 | 11,1 |
| | CUSUM | 120 | 51 | 20,3 | 9,2 |
| | E-detector calibré | 110 | 53 | 21,7 | 9,7 |
| | E-detector, seuil théorique | 132 | 60 | 24,3 | 10,6 |

W1 (fenêtre à moins de 15 % de l'e-detector en régime) : confirmée à 15 % de désaccords, +5,8 % [4,0 ; 7,7] ; indécise à
30 %, +14,5 % [12,4 ; 16,8], soit 1,4 audit. « L'e-detector bat la fenêtre » est retiré : l'écart est
trop faible pour compter. En pratique, il reste le démarrage à froid, qui revient après chaque reconstruction.

**c. Horizon et petits changements.** Réduction sur `oral`, selon le nouveau seuil et le nombre de factures suivies :

| Nouveau seuil | Réglage | 1 000 | 2 000 | 4 000 | 8 000 |
|---|---|---|---|---|---|
| 5 000 € | écrit d'avance | 18 % | 45 % | 72 % | 86 % |
| | choisi après coup | 45 % | 71 % | 85 % | 92 % |
| 7 000 € | écrit d'avance | 6 % | 7 % | 14 % | 35 % |
| | choisi après coup | 19 % | 41 % | 67 % | 83 % |
| 8 000 € | écrit d'avance | 4 % | 4 % | 5 % | 9 % |
| | choisi après coup | 7 % | 16 % | 36 % | 59 % |
| 9 000 € | écrit d'avance | 4 % | 3 % | 4 % | 4 % |
| | choisi après coup | 5 % | 5 % | 10 % | 22 % |

T1 et T2 sont confirmées. À 9 000 € : 22 % [14 ; 30] et 4 % [3 ; 5]. À 5 000 €, réglage choisi après coup : 45 % [37 ; 54] à
1 000 factures, 92 % [91 ; 94] à 8 000. **Un pourcentage sans son horizon ne veut rien dire**, et un changement qui
reste sous la tolérance n'a aucune garantie d'être vu. Les 4 % ne sont pas une détection : ce sont les
factures auditées, corrigées une à une.

**d. Changement pendant la reconstruction.** La règle change à la 360e ou à la 390e des 400 traces.

| | Programme déployé, taux d'erreur | Sans parade | `fresh_test` | `resume_audit` |
|---|---|---|---|---|
| 360e | 6,5 % | 674 k€ | 668 k€ | **228 k€** |
| 390e | 13,4 % | 686 k€ | 690 k€ | **95 k€** |

| Prédiction | Verdict | Mesure [intervalle] |
|---|---|---|
| R1 : ≥ 5 % d'erreurs à la 360e | Indécise | 6,5 % [4,8 ; 8,2] |
| R2 : `fresh_test` réduit ≥ 50 % à la 360e | **Rejetée** | 0,9 % [−9,8 ; 10,6] |
| R2 : mais < 25 % à la 390e | Confirmée | −0,6 % [−8,5 ; 6,9] |
| R3 : `resume_audit` réduit ≥ 70 % à la 360e | Indécise | 66 % [54 ; 78] |
| R3 : et à la 390e | Confirmée | 86 % [79 ; 91] |
| R4 : sans changement, `fresh_test` coûte < 50 appels | Confirmée | 0 |
| R4 : `resume_audit` coûte ≤ 250 appels | Indécise | 219 [189 ; 259] |

Tester sur les traces les plus récentes semblait la parade évidente ; **elle ne sert à rien ici**, tout en augmentant
le travail de la référence (24 % des factures au lieu de 20 % à la 360e). Tout auditer pendant les 200 factures qui
suivent chaque reprise fonctionne mieux, pour environ 220 appels par flux.

---

## Ce que nous changerions dans le produit
Aucun réglage par défaut n'est modifié ici. Les mesures vont dans ce sens :
- tolérance mesurée à la qualification, et A calculé sur l'horizon surveillé ;
- après un changement de document **et** après chaque reprise, tout auditer pendant 200 factures ;
- reconstruire à partir des traces récentes ;
- annoncer le plus petit changement détectable plutôt qu'un pourcentage unique.

Ces choix ont été testés un par un, pas ensemble. Leur combinaison demande une mesure de plus.

## Limites
- Simulation écrite par nous, une seule règle métier, un arbre de décision qui reçoit déjà les bons rapports entre
  champs. Les erreurs de la référence sont indépendantes ; celles d'un vrai modèle se répètent sur les mêmes cas.
- La référence est supposée connaître la nouvelle règle dès la première facture.
- Dans `gradual`, les factures concernées sont tirées au hasard. Un déploiement par fournisseur serait plus
  facile à apprendre.
- Le coût d'une personne qui audite n'est pas compté, ni le délai de paiement ajouté.
- 40 graines laissent des intervalles larges sur les parts de flux : 0 sur 40 est compatible avec 8,8 %.
- Beaucoup de prédictions ont été testées, sans correction pour comparaisons multiples. Celles de 1e et 1f suivent en
  partie d'un calcul simple : leur confirmation vérifie surtout que le simulateur se comporte comme prévu.
- « Écrit avant » n'est pas un préenregistrement chez un tiers : seul l'historique du dépôt l'atteste.

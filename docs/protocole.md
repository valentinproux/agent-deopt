# Protocole de l'étude 1 (figé avant les résultats)

## Question
Pour un agent compilé, combien d'erreurs silencieuses restent après les contrôles gratuits (gardes, sondes),
et quelle part un petit budget d'audit supprime-t-il ?

## Cadre
Simulation de contrôle de factures fournisseurs. Décisions : `pay`, `hold`, `manager`. La vérité est la règle
en vigueur. L'agent de référence l'applique avec 1 % d'erreurs ; il représente le gros modèle ou l'humain.
**Aucun LLM n'intervient dans cette étude** : elle teste la surveillance, pas un modèle.
Le programme est appris sur 2 000 traces de l'agent de référence. Le flux compte 12 000 factures ; la dérive
survient à la 4 000e. Mêmes flux et mêmes erreurs de référence pour toutes les politiques (comparaison appariée),
40 graines.

## Scénarios
| Nom | Changement | Visible par |
|---|---|---|
| `stable` | aucun | – |
| `reworded` | document de règles reformulé, règle identique | sonde (à tort) |
| `inflation` | montants +20 %, règle identique | – |
| `renamed` | champ `amount` renommé | garde |
| `new_category` | nouvelle catégorie de fournisseur, à bloquer | garde |
| `announced` | seuil de validation 10 000 → 5 000 €, document mis à jour | sonde |
| `oral` | même changement, document inchangé | audit seulement |
| `exemption` | les transporteurs passent tous par un responsable, document inchangé | audit seulement |
| `cents` | montants livrés en centimes, champ inchangé | garde de plage, en partie |

## Politiques
`reference` (tout au gros modèle), `compiled` (aucun contrôle), `guards`, `probes` (gardes + sonde du document),
`window` (probes + audit uniforme 5 %, alarme si plus de 10 % de désaccords sur les 50 derniers audits),
`audit` (probes + audit uniforme 5 % + e-detector), `audit_eur` (même budget moyen, tirage selon le montant).

## Mesures
1. Euros payés à tort après la dérive (la vérité n'était pas `pay`).
2. Taux d'erreur de décision après la dérive.
3. Part des factures envoyées à la référence, audits et replis compris.
4. Délai de détection en factures, et part de flux détectés.
5. Fausses alarmes sur `stable`, `reworded`, `inflation`.

## Hypothèses
- **H1** : sur `oral` et `exemption`, `probes` ne réduit pas les euros payés à tort par rapport à `compiled`.
- **H2** : sur ces scénarios, `audit` les réduit d'au moins 70 % en appelant la référence pour moins de 20 % des factures.
- **H3** : à budget égal, `audit_eur` perd moins d'euros que `audit`.
- **H4** : sur `stable`, moins de 5 % des flux déclenchent une fausse alarme avec `audit`.

H1 est presque vraie par construction ; elle vérifie le simulateur. H2, H3 et H4 peuvent échouer.

## Critères d'arrêt du projet
- H2 échoue nettement, même après réglage documenté : l'audit n'a pas de valeur à ce budget.
- `window` fait aussi bien que `audit` : la garantie statistique n'apporte rien en pratique, il faut le dire.
- Dans l'étude 2 (vrais LLM), la référence se trompe trop pour servir d'arbitre.

## Limites connues
Données synthétiques écrites par nous : la proportion de dérives invisibles dans la vraie vie reste inconnue,
donc les résultats sont donnés par scénario, jamais en moyenne globale. L'agent de référence est supposé
connaître la nouvelle règle, ce qui est l'hypothèse la plus forte : pour une consigne orale, seul un humain
la connaît. L'audit doit alors être lu comme une vérification humaine.

---

## Amendement 1 (31 décembre 2026, après l'étude 1, avant les mesures 1b et 1c)

**Motif.** Dans l'étude 1, la fenêtre glissante bat l'e-detector. Ces analyses sont exploratoires.

**1b, statistique seule.** Suites de Bernoulli. Trois détecteurs : fenêtre de 50, CUSUM de Bernoulli réglé
pour 10 %, e-detector. Chacun est calibré par simulation pour la même durée moyenne avant fausse alarme
(1 000 audits) à 2 % de désaccords. On compare le délai moyen à 5, 8, 15 et 30 %.
*Prédiction* : à calibrage égal, l'e-detector est proche du CUSUM et l'écart avec la fenêtre se réduit fortement.

**1c, segments.** `exemption` touche 10 % des factures : le signal est dilué. Un e-detector par catégorie de
fournisseur, dont on prend la moyenne, garde la même garantie (une moyenne d'e-detectors en est un).
Politique ajoutée : `segments`. Graines nouvelles : 1000 à 1039. Réglages identiques pour `audit` et
`segments` : tolérance 2 %, 1 000 audits.
*Prédiction* : `segments` réduit la perte de plus de 70 % sur `exemption` et perd moins de 5 points sur `oral`.

**Lecture.** Si la fenêtre reste devant `segments`, on garde la fenêtre dans le produit et on présente
l'e-detector comme une option pour qui a besoin d'une garantie.

---

## Amendement 2 (31 décembre 2026, avant tout code et toute mesure de 1d, 1e et 1f)

**Commun.** Toujours en simulation, sans LLM. Point de départ : la politique `audit` avec les réglages de
l'amendement 1 (audit 5 %, tolérance 2 %, 1 000 audits avant fausse alarme). Les prédictions viennent des
délais publiés en 1b et du calcul à la main, aucun essai n'a été lancé. Les paramètres ci-dessous sont fixés
d'avance et ne seront pas ajustés sur ces graines. « Réduction » veut toujours dire : baisse des euros payés à
tort après la dérive, par rapport à `compiled` sur les mêmes flux.

**Incertitude.** Intervalles à 95 % par bootstrap apparié : on retire les graines avec remise (10 000 tirages),
toutes les politiques d'une graine restent ensemble. **Verdict** : *confirmée* si l'estimation et tout
l'intervalle respectent le seuil, *rejetée* si aucun des deux ne le respecte, *indécise* si l'intervalle
contient le seuil. Pour une part de flux, l'intervalle est celui de Clopper-Pearson.

### 1d, taux d'audit et qualité de la référence
Graines 2000 à 2039. Audit à 1, 2, 5, 10, 20 % ; erreurs de la référence à 0, 1, 3, 5 %, aussi dans les traces
d'apprentissage. Scénarios `stable`, `oral`, `exemption`. Deux réglages de la tolérance :
- `fixe` : 2 % ;
- `qualifiée` : borne supérieure de Clopper-Pearson à 95 % du taux de désaccord mesuré sur les 40 % de traces
  gardées pour la qualification, recalculée à chaque reconstruction. Elle n'utilise que des données
  disponibles en production.

*Pourquoi* : l'e-detector surveille les désaccords, pas les erreurs du programme. Si la référence se trompe plus
que la tolérance, il doit alarmer sans aucun changement, et il aura raison du point de vue de sa définition.

- **D1** : `fixe`, audit 5 %, flux `stable` : au moins 80 % des flux ont une fausse alarme quand la référence se
  trompe à 5 %, au plus 10 % quand elle se trompe à 0 ou 1 %.
- **D2** : `qualifiée` : au plus 10 % de flux `stable` avec fausse alarme dans chacune des 20 cases.
- **D3** : à 1 % d'erreurs et 5 % d'audits, `qualifiée` perd au plus 5 points de réduction sur `oral` et
  10 points sur `exemption` par rapport à `fixe`.
- **D4** : `fixe`, 1 % d'erreurs, `oral` : réduction inférieure à 70 % avec 1 % d'audits, d'au moins 85 % avec
  5 %, et passer de 5 à 20 % rapporte moins de 8 points. Sur `exemption`, 1 % d'audits réduit de moins de 30 %.
- **D5** : à 5 % d'erreurs et 5 % d'audits, sur `oral`, la référence traite plus de 30 % des factures même avec
  `qualifiée` : le seuil de retour au programme (8 %) devient presque inatteignable.

### 1e, reconstruire tout de suite ou mettre en probation
Graines 2100 à 2199. Quand le document change : `rebuild` (actuel) passe à la référence et reconstruit.
En probation, le programme continue, le taux d'audit monte, et le même e-detector décide ; sans alarme à la fin,
le nouveau document est accepté et l'audit revient à 5 %. Budget égal pour les trois variantes, 200 audits
attendus : `probation_20` (20 % pendant 1 000 factures), `probation_50` (50 %, 400), `probation_100` (100 %, 200).
Une facture auditée reçoit la décision de la référence avant paiement.
Scénarios `reworded`, `announced`, et `announced_late` : le document change, la règle ne s'applique
que 500 factures plus tard.

- **E1** : sur `reworded`, `rebuild` reconstruit inutilement dans 100 % des flux, chaque probation dans au plus
  10 %, avec au moins 150 appels à la référence économisés par flux.
- **E2** : sur `announced`, `probation_20` fait perdre entre 50 et 250 k€ de plus que `rebuild` ;
  `probation_100` reste à moins de 15 k€ d'écart.
- **E3** : à 1 € l'appel, `probation_20` n'est rentable que si plus de 99 % des changements de document sont
  sans effet. Seuil calculé par L / (L + S), avec L les euros perdus en plus sur `announced` (surcoût d'appels
  compris) et S les appels économisés sur `reworded`.
- **E4** : sur `announced_late`, `probation_100` se termine avant le changement et perd au moins 100 k€ de plus
  que `probation_20`.

### 1f, changement progressif et changements successifs
Graines 2200 à 2299. Document inchangé dans tous les cas.
- `gradual` : le seuil passe de 10 000 à 5 000 € pour une part des factures, tirée au hasard, qui croît
  linéairement de 0 à 100 % entre la 4 000e et la 8 000e.
- `double` : seuil abaissé à la 4 000e, puis transporteurs envoyés au responsable à la 8 000e.
- `double_close` : les mêmes, le second changement à la 4 800e, donc souvent pendant la reconstruction.

Politiques : `compiled`, `window`, `audit`, et `audit_recent`, identique à `audit` mais dont la reconstruction
ne garde que la moitié la plus récente des traces collectées (400 au minimum), pour oublier l'ancienne règle.

- **F1** : sur `gradual`, `audit` réduit la perte d'au moins 70 %, mais la référence traite plus de 20 % des
  factures (environ 8 % après un changement brusque), faute de traces cohérentes pour se qualifier.
- **F2** : sur `gradual`, `audit_recent` économise au moins 5 points de part de référence, pour au plus 5 points
  de réduction en moins.
- **F3** : sur `double`, `audit` donne l'alarme entre les deux changements dans au moins 95 % des flux et après le
  second dans au moins 80 %, avec une réduction totale d'au moins 80 %.
- **F4** : sur `double_close`, `audit` réduit d'au moins 75 %, et `audit_recent` appelle moins la référence.

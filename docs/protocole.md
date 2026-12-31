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

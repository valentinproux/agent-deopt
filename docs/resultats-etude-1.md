# Étude 1 : résultats

Protocole : [`protocole.md`](protocole.md). 40 graines, 9 scénarios, 7 politiques, aucun LLM.
Chiffres : [`results/study1_summary.csv`](../results/study1_summary.csv), régénérés par `make results`.
Suite, avec les études 1d à 1g et les corrections : [`resultats-etude-1-suite.md`](resultats-etude-1-suite.md).

**Ce que mesurent les euros.** « Payé contre la règle » : la facture a été payée alors que la règle en vigueur
demandait autre chose. Sur `oral` et `exemption`, ces factures étaient dues ; il manquait la validation d'un
responsable. C'est une **exposition**, un défaut de contrôle, pas une perte. La colonne des CSV s'appelle
`euros_wrongly_paid` ; ce nom, choisi au départ, est gardé pour que les fichiers restent identiques.

**Deux niveaux de preuve.** Avec les réglages écrits avant les mesures, l'audit réduit cette exposition de **85 %** sur
`oral` et de **54 %** sur `exemption`. Avec des réglages choisis après lecture de ces résultats, puis testés sur de
nouveaux flux : 94 % et 85 % (1c, exploratoire). Ces pourcentages valent pour 8 000 factures après le changement ;
ils baissent beaucoup sur un horizon court ou un petit changement (voir la suite).

## Euros payés contre la règle après la dérive (moyenne par flux, en milliers)

| Scénario | Sans contrôle | Gardes + sonde | + fenêtre | + e-detector | + e-detector, tirage au montant |
|---|---|---|---|---|---|
| `announced` | 7 877 | 76 | 75 | 75 | 76 |
| `new_category` | 1 482 | 43 | 45 | 45 | 51 |
| `oral` | 7 877 | 7 877 | 798 | 1 192 | **653** |
| `exemption` | 1 826 | 1 826 | **546** | 844 | 1 525 |

Environ 8 % des factures passent par la référence avec audit, reconstruction comprise.

## Hypothèses

| | Verdict | Mesure |
|---|---|---|
| H1 : les contrôles gratuits ne voient pas les changements sans trace | Confirmée | 0 % de réduction sur `oral` et `exemption` |
| H2 : l'audit réduit l'exposition d'au moins 70 % avec moins de 20 % d'appels | **Partielle** | 85 % sur `oral`, 54 % sur `exemption` |
| H3 : tirer les audits selon le montant est meilleur | **Rejetée** | Meilleur sur `oral`, bien pire sur `exemption` (réduction de 16 %) |
| H4 : moins de 5 % de fausses alarmes sur `stable` | Confirmée, mais mal prouvée | 0 sur 40 laisse possible un taux de 7,2 % ; la relecture trouve 0 sur 200 |

## Le critère d'arrêt « la fenêtre fait aussi bien » est atteint
La fenêtre glissante, sans garantie, réduit davantage l'exposition que l'e-detector sur les deux scénarios
(90 % contre 85 %, 70 % contre 54 %). Dans cette configuration, la garantie statistique coûte du délai et
n'apporte rien de visible.

La comparaison mélange pourtant deux choses : la statistique et son réglage. L'e-detector tolère 4 % de
désaccords et vise au moins 5 000 audits entre deux fausses alarmes, alors qu'un flux n'en compte
que 600 environ. L'amendement 1 les sépare, sur de nouvelles graines.

## Autres constats
- `cents` bloque presque tout sans contrôle (79 % d'erreurs) sans rien payer contre la règle : les euros
  ne suffisent pas, il faut aussi lire le taux d'erreur.
- Sur un flux stable, la référence paie plus souvent contre la règle que le programme (86 k€ contre 16 k€) : le programme
  lisse les erreurs aléatoires de la référence. Auditer n'est donc pas gratuit pour la qualité.
- Une simple reformulation du document déclenche une reconstruction inutile à chaque fois.

---

# Amendement 1 : résultats (exploratoires)

> **Corrigé après relecture.** Les chiffres ci-dessous sont ceux qui ont été publiés, laissés tels quels. Deux
> conclusions étaient fausses. En 1b, la fenêtre part vide et ne peut pas sonner avant 50 audits : c'est ce
> démarrage à froid qui la faisait paraître plus lente. En 1c, la moyenne des segments imposait un seuil quatre
> fois trop strict. Mesures refaites dans [la suite](resultats-etude-1-suite.md#corrections-de-la-relecture).

## 1b, à fausses alarmes égales (environ 1 000 audits à 2 % de désaccords), départ à froid

Nombre moyen d'audits avant l'alarme, 1 000 répétitions.

| Détecteur | Désaccords à 5 % | 8 % | 15 % | 30 % |
|---|---|---|---|---|
| Fenêtre de 50 | 130 | 66 | 51 | 50 |
| CUSUM, réglé pour 10 % | **127** | **54** | **22** | **10** |
| E-detector calibré | 155 | 74 | 31 | 14 |
| E-detector, seuil théorique | 165 | 77 | 32 | 14 |

À froid, l'e-detector sonne avant la fenêtre sur les changements francs et après elle sur les changements faibles.
**Cet avantage disparaît presque en régime établi** : après 200 audits normaux, les trois détecteurs calibrés sont
proches. Nous retirons donc la phrase « l'e-detector bat la fenêtre ». L'intérêt de l'e-detector est
ailleurs : son seuil vient de la théorie, sans simulation ni connaissance de la loi des désaccords.

## 1c, un détecteur par catégorie (graines nouvelles)

Réduction des euros payés contre la règle par rapport au programme sans contrôle.

| Scénario | Fenêtre | E-detector | E-detector par segment (seuil erroné) |
|---|---|---|---|
| `oral` | 90,4 % | **93,5 %** | 86,0 % |
| `exemption` | 79,6 % | 85,3 % | **86,4 %** |

Avec ce seuil, la prédiction échouait sur `oral` : 7,5 points perdus, au lieu de 5 au plus. Avec la somme, sur de
nouvelles graines, elle tient : 3,4 points perdus sur `oral`, 4,2 gagnés sur `exemption`. Le réglage (2 %,
1 000 audits) explique donc l'essentiel du progrès depuis l'étude 1,
pas les segments. Fausses alarmes sur `stable` et `inflation` : 0 sur 40 pour chaque politique.

**Attention** : fenêtre et e-detector ne sont pas calibrés à égalité dans 1c. Seule 1b compare les statistiques.

## Décision
On garde l'e-detector global comme choix par défaut, le CUSUM comme alternative quand on peut le calibrer, et
les segments pour **localiser** un changement plutôt que pour le détecter plus vite.

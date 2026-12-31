# Étude 1 : résultats

Protocole : [`protocole.md`](protocole.md). 40 graines, 9 scénarios, 7 politiques, aucun LLM.
Chiffres : [`results/study1_summary.csv`](../results/study1_summary.csv), régénérés par `make results`.

## Euros payés à tort après la dérive (moyenne par flux, en milliers)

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
| H2 : l'audit réduit la perte d'au moins 70 % avec moins de 20 % d'appels | **Partielle** | 85 % sur `oral`, 54 % sur `exemption` |
| H3 : tirer les audits selon le montant est meilleur | **Rejetée** | Meilleur sur `oral`, bien pire sur `exemption` (perte réduite de 16 %) |
| H4 : moins de 5 % de fausses alarmes sur `stable` | Confirmée | 0 sur 40 |

## Le critère d'arrêt « la fenêtre fait aussi bien » est atteint
La fenêtre glissante, sans garantie, réduit davantage la perte que l'e-detector sur les deux scénarios
(90 % contre 85 %, 70 % contre 54 %). Dans cette configuration, la garantie statistique coûte du délai et
n'apporte rien de visible.

La comparaison mélange pourtant deux choses : la statistique et son réglage. L'e-detector tolère 4 % de
désaccords et vise au moins 5 000 audits entre deux fausses alarmes, alors qu'un flux n'en compte
que 600 environ. L'amendement 1 les sépare, sur de nouvelles graines.

## Autres constats
- `cents` bloque presque tout sans contrôle (79 % d'erreurs) sans rien payer à tort : la perte en euros
  ne suffit pas, il faut aussi lire le taux d'erreur.
- Sur un flux stable, la référence paie plus à tort que le programme (86 k€ contre 16 k€) : le programme
  lisse les erreurs aléatoires de la référence. Auditer n'est donc pas gratuit pour la qualité.
- Une simple reformulation du document déclenche une reconstruction inutile à chaque fois.

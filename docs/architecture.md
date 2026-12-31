# Architecture

```
            facture
               │
        ┌──────▼──────┐   garde rompue, document changé, alarme d'audit
        │  runtime    ├──────────────────────────────┐
        └──────┬──────┘                              │
   chemin rapide│                                    │ repli
        ┌──────▼──────┐                       ┌──────▼──────┐
        │  programme  │◄──── reconstruit ─────┤    agent    │
        │  compilé    │      à partir         │ de référence│
        └──────┬──────┘      des traces       └──────┬──────┘
               └────────────► outils ◄───────────────┘
                     (commandes, réceptions, règles)
```

| Paquet | Rôle | Dépend de |
|---|---|---|
| `deopt.contracts` | types partagés, sans logique | – |
| `deopt.world`, `program`, `monitor`, `runtime` | étude 1, simulation sans modèle | – |
| `deopt.erp` | environnement de factures : base SQLite, outils, document de règles, vérité | `contracts` |
| `deopt.llm` | accès aux modèles : local ou API, cache, plafond de dépense, faux modèle | `contracts` |
| `deopt.agent` | boucle d'agent avec outils, enregistrement des traces | `contracts`, `llm` |
| `deopt.compiler` | traces vers programme, exécution, étapes sémantiques isolées | `contracts` |
| `demo/` | API et interface web | tout |

Les paquets ne s'importent pas entre eux en dehors de cette colonne. Les traces sont des lignes JSON.

L'agent de référence lit la facture et les systèmes avec les outils `get_invoice`, `get_purchase_order`,
`get_receipts`, `get_supplier`, `read_policy`, puis termine par `submit_decision`.

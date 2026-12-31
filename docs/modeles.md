# Choisir et payer un modèle

Le même code parle à un modèle local ou à l'API Mistral : seules l'adresse et le nom du modèle changent, dans
`.env` (voir `.env.example`). Tout ce qui suit a été relevé le 31 décembre 2026.

| Voie | Coût | Pour quoi |
|---|---|---|
| Ollama sur son ordinateur | gratuit | développer, faire un pilote |
| Kaggle | gratuit, quota de GPU | campagnes longues sans payer |
| API Mistral | quelques euros au plus | mesures finales, modèles plus gros |

```bash
cp .env.example .env
uv run --env-file .env python mon_script.py
```

## En local avec Ollama

```bash
ollama pull ministral-3:8b   # 6 Go ; ministral-3:3b pèse 3 Go
```

`.env.example` pointe déjà sur cette adresse. Trois points à connaître :

- `ministral-3` demande [Ollama 0.13.1 ou plus récent](https://ollama.com/library/ministral-3).
- La taille du contexte [ne se règle pas par l'interface OpenAI](https://docs.ollama.com/api/openai-compatibility).
  Si elle est trop petite, le début de la conversation, donc la consigne, risque d'être coupé. La fixer dans un
  Modelfile, puis mettre `ministral-3-16k` dans `DEOPT_LLM_MODEL` :

  ```bash
  printf 'FROM ministral-3:8b\nPARAMETER num_ctx 16384\n' > /tmp/Modelfile
  ollama create ministral-3-16k -f /tmp/Modelfile
  ```
- Les poids sont compressés : les résultats peuvent différer de ceux de l'API. Ne pas mélanger les deux dans une mesure.

## Sur Kaggle avec vLLM

Kaggle donne [30 heures de GPU par semaine, parfois plus](https://www.kaggle.com/docs/efficient-gpu-usage). Le serveur
et l'agent tournent dans le même notebook :

```bash
vllm serve mistralai/Ministral-3-3B-Instruct-2512 \
  --tokenizer_mode mistral --config_format mistral --load_format mistral \
  --enable-auto-tool-choice --tool-call-parser mistral \
  --max-model-len 32768
```

```
DEOPT_LLM_URL=http://localhost:8000/v1
DEOPT_LLM_MODEL=mistralai/Ministral-3-3B-Instruct-2512
```

Les options viennent de la [recette vLLM](https://recipes.vllm.ai/mistralai/Ministral-3-3B-Instruct-2512).
**À vérifier avant de compter dessus** : la recette vise des GPU récents et des poids en FP8, que les GPU gratuits de
Kaggle ne gèrent peut-être pas. Solution de repli : lancer Ollama dans le notebook.

Pour un serveur vLLM distant, passer par un tunnel SSH vers `localhost`. Le client refuse toute autre adresse, pour ne
jamais appeler un service payant dont il ignore le prix.

## Avec l'API Mistral

Créer une clé, la mettre dans `MISTRAL_API_KEY` et changer les deux lignes de `.env`.
[Le mode gratuit ne donne pas accès à l'API](https://docs.mistral.ai/admin/billing-usage/usage-limits) : il faut des
crédits prépayés ou un abonnement. Fixer aussi une limite de dépense dans la console (Admin Panel, Billing, Limits) :
c'est la seule qui tienne si la clé fuit ou si le registre local est effacé. Elle se compte hors taxe.

[Prix publiés](https://docs.mistral.ai/inference/pricing), en dollars par million de jetons, et estimation pour 200
factures :

| Modèle | Entrée | Sortie | 200 factures |
|---|---|---|---|
| `ministral-3b-2512` | 0,10 | 0,10 | 0,44 € |
| `ministral-8b-2512` | 0,15 | 0,15 | 0,66 € |
| `ministral-14b-2512` | 0,20 | 0,20 | 0,88 € |
| `mistral-small-2603` | 0,15 | 0,60 | 0,73 € |
| `mistral-5-nano` | 0,105 | 0,30 | 0,49 € |
| `mistral-5-flash` | 0,21 | 0,60 | 0,99 € |
| `mistral-large-4-0` | 0,70 | 2,10 | 3,31 € |

**Ces estimations reposent sur des hypothèses, pas sur des mesures** : 7 appels par facture, 1 200 jetons de consigne
et d'outils, 300 par résultat, 100 par réponse. Sans rien appeler, on les refait puis on les remplace par un pilote :

```bash
uv run --env-file .env python -m deopt.agent --cases 200 --model ministral-8b-2512
uv run --env-file .env python -m deopt.agent --cases 200 --model ministral-8b-2512 --pilot runs/pilote.jsonl
```

Un dollar est compté 1,25 €. Le [cours du 29 décembre](https://www.banque-france.fr/fr/statistiques/taux-et-cours/taux-de-change-parites-quotidiennes-2026-12-29)
donne 0,938 € ; on ajoute 20 % de TVA et les 10 % du traitement régional. Les euros affichés sont donc
volontairement un peu hauts. Les jetons sont dans les traces pour refaire le calcul.

Les noms en `-latest` sont refusés : ils peuvent changer de modèle, donc de prix et de résultats.

## Ce que garantit le plafond

- Le total est gardé dans `~/.local/share/agent-deopt/budget.sqlite`, commun à toutes les copies du dépôt.
- Avant chaque envoi, relances comprises, le coût maximal de l'appel est réservé : au plus un jeton par octet envoyé,
  plus la réponse la plus longue permise. Si le total dépasserait `DEOPT_BUDGET_EUR`, l'appel ne part pas.
- Le coût réel remplace ensuite la réservation. Un appel interrompu, sans réponse lisible ou en erreur 5xx reste
  compté au maximum, car il a pu être facturé.
- Une réponse reçue est gardée sur disque : la même requête, au caractère près, n'est pas payée deux fois. Pour tirer
  d'autres réponses, changer `seed`. Une réponse perdue avant d'être écrite (coupure) sera, elle, repayée.

Le plafond ne protège pas d'un changement de prix chez Mistral : relire la page des prix avant une campagne et mettre à
jour `src/deopt/llm/prices.py`. Il ne vaut que pour cet ordinateur.

## Pas encore vérifié

Aucun appel réel n'a été fait. Restent à confirmer avec une clé ou un modèle installé :

- que les noms de modèles ci-dessus sont acceptés tels quels par l'API ;
- le format exact des réponses et des appels d'outils de chaque serveur ;
- les limites de débit du compte et la présence de `Retry-After` dans les refus ;
- que les jetons de raisonnement des modèles hybrides sont bien comptés dans la sortie et bornés par `max_tokens` ;
- que les appels refusés (4xx) ne sont pas facturés, ce que le registre suppose ;
- le fonctionnement de vLLM sur les GPU de Kaggle.

# Lancer l'étape A de l'étude 2

But : savoir si un modèle de langage décide assez bien pour servir de référence. Il contrôle des factures, on compare
ses décisions à la vérité, et la commande rend un verdict : passe ou ne passe pas.

**État : aucun modèle réel n'a encore été lancé.** La commande est testée avec de faux modèles. Le notebook Kaggle n'a
jamais tourné : s'attendre à devoir corriger un détail la première fois.

## Deux jeux de factures

| Jeu | Factures | Pour quoi |
|---|---|---|
| Réglage (par défaut) | 30 | comprendre les erreurs, retoucher la consigne autant qu'on veut |
| Test (`--use-test-set`) | 100 autres, autres tournures | le verdict, une fois les réglages finis |

Regarder les erreurs du test puis retoucher la consigne fausserait le verdict. Chaque passage est donc noté dans
`results/etude2/passages-test.jsonl` (date, modèle, empreintes de la consigne et du code), y compris s'il est
interrompu. Ce fichier est suivi par git : **le commiter après chaque passage**. Si le même modèle a vu le test avec
plusieurs versions du code, le rapport le signale. C'est un garde-fou contre l'oubli, pas une protection contre la
triche : le fichier peut être effacé.

## Sur un Mac, gratuit

1. Installer [uv](https://docs.astral.sh/uv/getting-started/installation/) et
   [Ollama](https://ollama.com/download) (0.13.1 ou plus récent), puis ouvrir Ollama.
2. Dans le terminal :

   ```bash
   git clone https://github.com/valentinproux/agent-deopt.git
   cd agent-deopt
   uv sync
   ollama pull ministral-3:8b   # 6 Go
   printf 'FROM ministral-3:8b\nPARAMETER num_ctx 16384\n' > /tmp/Modelfile
   ollama create ministral-3-8b-16k -f /tmp/Modelfile
   ```

   Les deux dernières lignes agrandissent la mémoire de travail du modèle. Par défaut, elle est de
   [4 096 jetons sous 24 Go de mémoire graphique](https://docs.ollama.com/context-length), et le début de la
   conversation, donc la consigne, risque d'être coupé sans prévenir. La commande le vérifie et refuse de partir.
3. Essayer sur 3 factures :

   ```bash
   export DEOPT_LLM_MODEL=ministral-3-8b-16k
   uv run python -m deopt.study2.gate --limit 3
   ```

   Chaque ligne affiche le temps écoulé. **Aucune durée n'est annoncée ici, faute de mesure** : diviser le temps
   par 3 et multiplier par 30, puis par 100. Si c'est trop long, `ollama ps` dit si le modèle tient sur le GPU ;
   sinon prendre `ministral-3:3b` (3 Go, à recréer sous le nom `ministral-3-3b-16k`) ou passer sur Kaggle.
4. Les 30 factures de réglage, puis le verdict quand on ne touche plus à rien :

   ```bash
   caffeinate -i uv run python -m deopt.study2.gate
   caffeinate -i uv run python -m deopt.study2.gate --use-test-set
   ```

   `caffeinate` empêche la mise en veille. Après une coupure, relancer la même commande : les factures finies ne sont
   pas refaites. Après une retouche du code de l'agent, elles le sont toutes, dans un nouveau dossier.

## Sur Kaggle, gratuit

Il faut un compte autorisé à utiliser un GPU et Internet. Le notebook clone la branche `main` de GitHub : pousser
d'abord ses changements.

```bash
uv tool install kaggle
kaggle auth login
kaggle kernels push -p kaggle/etude2_porte_a --accelerator NvidiaTeslaT4
kaggle kernels status valentinproux/agent-deopt-porte-a
kaggle kernels output valentinproux/agent-deopt-porte-a -p runs/kaggle
```

Le notebook est privé. Il installe Ollama, sert `ministral-3:8b` avec le même contexte que sur Mac et lance la même
commande sur les 30 factures de réglage. Il s'arrête si le modèle ne tient pas sur le GPU.

- **Verdict** : mettre `USE_TEST_SET = True` dans la première cellule de code, pousser à nouveau, puis recopier
  `runs/kaggle/results/etude2/passages-test.jsonl` dans `results/etude2/` et le commiter.
- **Reprise après une coupure** : ajouter `"valentinproux/agent-deopt-porte-a"` à `kernel_sources` dans
  `kernel-metadata.json`, puis pousser. Cela ne marche que si la session coupée a gardé ses fichiers et si le code de
  l'agent n'a pas changé entre-temps.

Ne pas mélanger Mac et Kaggle dans une même comparaison : versions d'Ollama et matériels diffèrent.

## Plus tard, avec l'API

Lire d'abord [modeles.md](modeles.md) : clé, prix, plafond de dépense. Dans `.env`, copié de `.env.example`, mettre
l'adresse de l'API, la clé et `DEOPT_LLM_MODEL=mistral-large-4-0`. Estimer sans rien payer, avec les jetons mesurés en
local (le compte exact dépend du modèle), puis lancer :

```bash
uv run --env-file .env python -m deopt.agent --cases 130 --model mistral-large-4-0 \
  --pilot runs/etude2/tuning/<dossier>/traces.jsonl
uv run --env-file .env python -m deopt.study2.gate --limit 3
```

`export DEOPT_LLM_MODEL` fait plus haut l'emporterait sur `.env` : ouvrir un nouveau terminal.

## Lire le résultat

Tout est dans `runs/etude2/<jeu>/<modèle>-<version du code>/` :

| Fichier | Contenu |
|---|---|
| `rapport.md` | le verdict et les tableaux, aussi affichés à l'écran |
| `erreurs.md` | chaque erreur : facture, message, ce que l'agent a consulté, sa raison, la vérité |
| `traces.jsonl` | tout ce que l'agent a fait, pour refaire les calculs |

Dans l'ordre :

1. **Le verdict** (jeu de test seulement). « Passe » veut dire que la borne basse de la justesse dépasse la meilleure
   méthode qui ne comprend pas le texte, mesurée sur les mêmes 100 factures. La borne basse est la justesse
   qu'on peut garantir avec 95 % de confiance : 90 sur 100 ne garantit qu'environ 84 %.
2. **Gagnées et perdues.** Avec 100 factures, le plancher est lui-même bruité. Ces colonnes comptent les factures où
   un seul des deux a raison. Si l'agent en gagne à peine plus qu'il n'en perd, il n'apporte pas grand-chose.
3. **Payées alors qu'il fallait bloquer.** L'erreur grave, en nombre et en euros. Un agent peut passer la porte et en
   faire encore : à regarder même si le verdict est bon. Elle n'entre pas dans le verdict.
4. **Sans décision.** L'agent a tourné 12 fois sans conclure. Compté faux. S'il y en a beaucoup, le modèle utilise mal
   les outils ; ce n'est pas un problème de compréhension des factures.
5. **`erreurs.md`.** « Sa décision serait juste pour : abonnement » suggère qu'il s'est trompé de nature. « Aucune
   nature » : il a raté un contrôle. « Jamais obtenu : get_receipts » : il a décidé sans regarder.

Les tableaux par action et par nature reposent sur 13 à 39 factures par ligne : des pistes, pas des mesures.

Si aucun modèle ne passe, le protocole prévoit d'arrêter l'étude là et de publier ce résultat.

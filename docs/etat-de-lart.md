# État de l'art (31 décembre 2026)

## Niveau de lecture

- **[C]** : tout le corps du texte a été parcouru.
- **[P]** : une partie seulement ; la part lue est indiquée.
- **[R]** : page de présentation (résumé, notice, page de paquet), pas l'article.
- **[N]** : non lu ; rien n'en est tiré.

La lecture a été **outillée** : des questions précises posées page par page, pas une lecture mot à mot. Tout chiffre
repris dans un document public ou en entretien est donc à recontrôler dans l'article. Presque tous ces textes sont des
prépublications. Les plus proches de nous ont une [fiche](fiches/).

## 1. Transformer un agent en programme

| Travail | Lu | Apport | Ce qu'il laisse ouvert |
|---|---|---|---|
| [Trace2Policy](https://arxiv.org/abs/2606.10457), 2606.10457 | C | Règles tirées du travail d'experts puis codées en Python, 22 jours de production chez SF Express ; les erreurs vues par les auditeurs déclenchent des corrections. **Le plus proche de nous** ([fiche](fiches/trace2policy.md)) | Tous les cas sont relus : ni budget d'audit, ni contrôle des fausses alarmes |
| [Compiling Agent Traces into Typed Workflows](https://arxiv.org/abs/2611.36322), 2611.36322 | C | Trois familles AppWorld : coût médian divisé par 98, durée par 76, 30 réussites sur 30 | Dérive non étudiée ; routage vers un agent évoqué, non mesuré |
| [TraceCompiler](https://arxiv.org/abs/2608.02680), 2608.02680 | C | Dépendances admises seulement avec une preuve ; refuse de compiler un cas ambigu | Note qu'ôter les appels de découverte peut rendre un changement d'API silencieux, sans le mesurer |
| [Compiled AI](https://arxiv.org/abs/2604.05150), 2604.05150 | C | Un modèle écrit le code une fois ; testé aussi sur 5 680 factures ([fiche](fiches/compiled-ai.md)) | Surveillance de la dérive demandée, pas décrite ni mesurée |
| [Compiling Agentic Workflows into LLM Weights](https://arxiv.org/abs/2605.22502), 2605.22502 | C | Procédure apprise par un petit modèle ; réentraînement en 30 à 50 min sur 8 H200 | Ne dit pas comment savoir que la procédure a changé |
| [AgentPRO](https://arxiv.org/abs/2611.00628), 2611.00628 | C | Optimisations JIT, adaptatives et guidées par profil, avec gardes et repli ; 41,85 % de jetons en moins | Gardes sur l'état observable ; recompilation et invalidation proposées, non réalisées |
| [AgentJIT](https://pypi.org/project/agentjit/), PyPI 0.1.10 | R | Gardes sur les entrées, retour à l'agent si une garde ou un outil échoue | Aucune mention de dérive, d'audit ni de recompilation ; mesures sur agent simulé |
| OpenWorkCompiler (GitHub baryonlabs) | lecture du code antérieure, non revérifiée (page inaccessible) | Repli sur agent ; empreinte des sorties amont pour invalider le cache | Changement sans trace dans ces sorties |

## 2. Artefacts d'agent périmés

| Travail | Lu | Apport | Limite pour nous |
|---|---|---|---|
| [Certified Wrong](https://arxiv.org/abs/2612.23811), 2612.23811 | C | Un vérificateur compilé garde l'ancien seuil et valide des commandes fausses ([fiche](fiches/certified-wrong.md)) | Le changement figure dans une note que l'agent peut lire ; pilote, deux répétitions au plus par garde |
| [When Nothing Announces the Change](https://arxiv.org/abs/2611.40585), 2611.40585 | P (deux tiers ; fin de la section 7 et annexes non lues) | 787 tâches AppWorld ; prémisses revérifiées par des sondes en lecture ([fiche](fiches/changement-non-annonce.md)) | Suppose qu'une sonde puisse voir le changement |
| [When Agent Skills Go Stale](https://arxiv.org/abs/2611.22525), 2611.22525 | C | Vérifications rejouées sans modèle, réparation ciblée, reconstruction en dernier recours ([fiche](fiches/competences-perimees.md)) | Manque 17 conflits sur 51 dans un test, hors des propriétés enregistrées |
| [SkillGuard](https://arxiv.org/abs/2605.10990), 2605.10990 | C | Contrats d'environnement ; aucun faux positif sur 599 cas sans dérive | Dérive de comportement ou sans validateur public : peut passer |
| [LifecycleSkillBench](https://arxiv.org/abs/2611.39662), 2611.39662 | C | Tâches touchées et tâches protégées ; mise à jour admise après rejeu. Traite aussi des changements de politique | Part d'un changement déjà connu ; petits échantillons |
| [SKILL.nb](https://arxiv.org/abs/2606.08049), 2606.08049 | C | Portes avant et après chaque cellule, repli du code vers le texte, rétrogradation ; migration GitLab | Rien sur une dérive que les portes ne voient pas |
| [Loud Failures, Quiet Failures](https://arxiv.org/abs/2610.10062), 2610.10062 | C | Agents : 91,3 % des pannes bruyantes repérées, 58,8 % des valeurs corrompues en silence | Porte sur l'agent, pas sur un artefact compilé |
| [PlanFence](https://arxiv.org/abs/2609.03340), 2609.03340 | P (sans la fin des annexes) | Vérifie au moment d'agir les versions des entrées d'un plan hérité | Une entrée non déclarée n'est pas vérifiée |
| [Stale Does Not Mean Unsafe](https://arxiv.org/abs/2609.29522), 2609.29522 | C | Une garde sur la fraîcheur bloque 92 à 95 % des changements bénins, une garde sur le sens aucun | Une mutation masquée par la télémétrie échappe à toute garde d'observation |
| [Policy-Invisible Violations](https://arxiv.org/abs/2604.12177), 2604.12177 | C | Des actions violent une règle dont les faits sont absents du contexte de l'agent | Règle connue de l'organisation, sans dérive dans le temps |

## 3. Surveiller et mettre à jour avec peu de vérifications

| Travail | Lu | Apport | Conséquence pour nous |
|---|---|---|---|
| [E-detectors](https://arxiv.org/abs/2203.03532), 2203.03532 | C | Détection non paramétrique, durée moyenne avant fausse alarme garantie. **Base du moniteur** ([fiche](fiches/e-detecteurs.md)) | Une moyenne à poids fixes reste un e-detector : notre version par segment est couverte |
| [Free Covariates in Budgeted Risk Monitoring](https://arxiv.org/abs/2611.00576), 2611.00576 | C | E-detectors avec budget d'étiquettes, y compris quand le risque change sans que les entrées bougent ([fiche](fiches/covariables-gratuites.md)) | **Notre problème de surveillance y est déjà posé**, pour un modèle quelconque |
| [Tracking the Risk of a Deployed Model](https://arxiv.org/abs/2110.06177), 2110.06177 | P (premier quart) | N'alerter que si le risque augmente vraiment, avec probabilité de fausse alarme bornée | Antérieur ; un programme compilé est un modèle déployé comme un autre |
| [When to Retrain](https://arxiv.org/abs/2608.19488), 2608.19488 | C | À budget de réentraînement égal, le calendrier fixe bat souvent le déclenchement sur dérive ([fiche](fiches/quand-reentrainer.md)) | **Comparaison qui manque à notre étude 1** |
| [Audit Starvation](https://www.alphaxiv.org/abs/2612.41276), 2612.41276 | R | Classer les audits par score peut négliger un type entier de fautes, parfois plus qu'un tirage au hasard | Même famille de problème que notre échec H3 sur `exemption` |
| [Adaptive Auditing of AI Systems](https://arxiv.org/abs/2605.07002), 2605.07002 | C | Audits choisis au fil de l'eau, garanties valides à tout instant | Cherche des sous-groupes défaillants ; utile pour localiser |
| [Who Drifted: the System or the Judge?](https://arxiv.org/abs/2606.15474), 2606.15474 | P (premier quart) | Un jeu d'ancrage étiqueté par des humains sépare dérive du système et dérive du juge | Piste si notre référence est un modèle |
| [Streaming Model Cascades](https://arxiv.org/abs/2604.00660), 2604.00660 | P (premier quart) | Petit modèle et grand modèle, avec budget d'appels et garanties | Oracle supposé exact ; pas de dérive dans la partie lue |
| [StepGate](https://arxiv.org/abs/2610.07816), 2610.07816 | C | Escalade par étape selon l'incertitude, budget fixé | Voit un doute, pas une certitude périmée ; changement de distribution non évalué |
| 2612.47899 | N | Service limité à deux reprises | À lire |

Autres textes ouverts, plus éloignés : [Agent Gym](https://arxiv.org/abs/2608.15591) (C, factures aussi, règles ajoutées
par des experts, pas de détection de dérive), [The Digital Apprentice](https://arxiv.org/abs/2606.04321) (C, autonomie
graduée et rétrogradation), [Self-Evolving Agents with Anytime-Valid Certificates](https://www.alphaxiv.org/abs/2607.00871.md)
(P, sans la fin des annexes, e-process sur les récompenses).

## 4. Ce que nous ne pouvons pas revendiquer

- **La compilation** de traces, **les gardes avec repli**, **les sondes** de prémisses.
- **Le constat** qu'un artefact compilé périmé valide avec assurance des décisions fausses : Certified Wrong le montre.
- **Le besoin d'étiquettes** quand la règle change sans que les entrées bougent. C'est le cas classique de la dérive
  de concept, déjà traité avec un budget et des e-detectors (2611.00576).
- **La boucle** programme, vérification humaine, accumulation d'erreurs, correction : Trace2Policy l'a en production.
- **La statistique du moniteur.**

## 5. Positionnement

**L'idée générale est prise ; chacune de nos briques aussi.** Relier Trace2Policy à un e-detector sous budget est une
combinaison naturelle, pas une découverte.

| | Programme compilé | Changement sans trace | Audit partiel à budget | Fausses alarmes contrôlées | Repli et reconstruction |
|---|---|---|---|---|---|
| Trace2Policy | oui | en principe, par la relecture | non, tout est relu | non | corrections ; repli LLM essayé, moins précis |
| 2611.00576 | non, modèle quelconque | oui | oui | oui | non |
| Certified Wrong | oui | non, la note est lisible | non | non | gardes et correction |
| 2611.22525 | en partie, compétences | non | non | mesurées, sans garantie | oui |
| AgentPRO | en partie | non | non | non | repli seulement |
| agent-deopt, étude 1 | oui, **en simulation** | oui | oui | en durée moyenne | oui |

Dans ce que nous avons lu, aucun travail ne remplit toute la ligne. C'est une absence constatée après quelques
recherches, avec un article non lu et des lectures partielles : **pas une preuve de nouveauté**.

Ce que le projet peut défendre :

1. une **intégration** complète et reproductible, du programme à la reconstruction, sur un métier précis ;
2. une **mesure** : ce que coûte chaque type de changement, en euros, et ce qu'un budget d'audit en rattrape ;
3. des **résultats négatifs publiés** : tirage au montant, segments, e-detector derrière un CUSUM bien réglé.

Formulation conseillée : « J'ai appliqué la surveillance de risque sous budget à un agent compilé, et j'ai mesuré où elle
aide et où elle échoue. »

### Objections à préparer

- **« Pourquoi ne pas reconstruire toutes les N factures ? »** Aucune réponse chiffrée aujourd'hui ; voir When to Retrain.
- **« La référence est-elle meilleure que le programme ? »** Pas toujours : chez Trace2Policy le repli sur un LLM baisse
  la précision, et sur notre flux stable la référence paie plus à tort que le programme.
- **« Que garantit votre détecteur ? »** Une durée moyenne, pas l'absence d'alarme. Avec un seuil A, la probabilité d'une
  fausse alarme en m audits est au plus m/A. Pour environ 600 audits, cela donne 12 % avec A = 5 000 et 60 % avec
  A = 1 000 : le 0 sur 40 observé est une mesure, pas la garantie.
- **« Et si personne ne sait que la règle a changé ? »** Alors l'audit ne voit rien non plus.

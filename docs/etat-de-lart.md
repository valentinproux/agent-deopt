# État de l'art (31 décembre 2026)

Niveau de lecture : **[L]** contenu parcouru en détail, **[E]** extrait ou résumé seulement.
Les articles **[E]** sont à lire en entier avant toute affirmation publique de nouveauté.

## 1. Transformer un agent en programme

| Travail | Apport | Ce qu'il laisse ouvert |
|---|---|---|
| Compiling Agent Traces into Typed Workflows, arXiv 2611.36322 **[L]** | Trois familles AppWorld, coût médian divisé par 98, latence par 76, 30/30 réussites | Dérive non mesurée ; renvoi des cas non couverts vers un agent laissé en travail futur |
| TraceCompiler, arXiv 2608.02680 **[E]** | Traces bruitées vers workflows surtout déterministes, dépendances avec preuve | Vieillissement du workflow |
| Compiled AI, arXiv 2604.05150 **[E]** | Le modèle intervient une fois, à la génération | idem |
| Compiling Agentic Workflows into LLM Weights, arXiv 2605.22502 **[E]** | Compilation dans les poids d'un petit modèle | idem |
| AgentPRO, arXiv 2611.00628 **[E]** | Optimisations JIT et guidées par profil, gardes à l'exécution, repli | Gardes sur l'état observable |
| OpenWorkCompiler (GitHub baryonlabs) **[L, code]** | Code, règles, ML, petit modèle, repli sur agent ; empreinte des sorties amont pour invalider le cache | Dérive sans trace dans les sorties amont ; recompilation continue annoncée, pas livrée |
| AgentJIT (PyPI) **[E]** | Gardes d'entrée et « bailout » vers l'agent | Changement de règle à format constant |

## 2. Artefacts d'agent périmés

| Travail | Apport | Limite pour nous |
|---|---|---|
| Certified Wrong, arXiv 2612.23811 **[L]** | Règles d'un fournisseur compilées ; un vérificateur périmé renvoie PASS et rend l'agent complaisant | Pilote, un modèle, deux répétitions au plus par garde ; ni budget d'audit ni garantie |
| When Nothing Announces the Change, arXiv 2611.40585 **[L]** | StaleWorld, 787 tâches AppWorld ; certificats faits de sondes en lecture rejouées | Il faut qu'une sonde puisse voir le changement |
| When Agent Skills Go Stale, arXiv 2611.22525 **[L, partiel]** | Vérifications rejouées puis réparation ciblée | idem |
| SkillGuard, arXiv 2605.10990 **[L]** | Contrats d'environnement, 0 faux positif sur 599 | Raisonnement comportemental et sémantique exclu |
| LifecycleSkillBench, arXiv 2611.39662 **[E]** | Banc avec tâches touchées et tâches protégées | À lire |
| SKILL.nb, arXiv 2606.08049 **[E]** | Exécution contrôlée, dérive de version GitLab | À lire |
| Loud Failures, Quiet Failures, arXiv 2610.10062 **[E]** | Pannes d'outils bruyantes ou silencieuses | Porte sur l'agent, pas sur l'artefact compilé |

## 3. Surveiller avec peu de vérifications

| Travail | Apport |
|---|---|
| E-detectors, Shin, Ramdas, Rinaldo, arXiv 2203.03532 **[E]** | Détection de changement non paramétrique, borne non asymptotique sur les fausses alarmes. **Base de notre moniteur** |
| Value of Free Covariates in Budgeted Risk Monitoring, arXiv 2611.00576 **[E]** | Où placer un budget d'audit |
| Adaptive auditing of AI systems, arXiv 2605.07002 **[E]** | Audits adaptatifs, garanties valides à tout instant |
| Who Drifted: the System or the Judge?, arXiv 2606.15474 **[E]** | Séparer la dérive du système de celle du juge |

## 4. Ce que nous ne pouvons pas revendiquer

- La compilation de traces, les gardes avec repli, les sondes de prémisses : déjà publiés.
- La statistique du moniteur : elle vient des e-detectors.

## 5. L'espace que nous visons

Les travaux de la section 2 détectent un changement **qu'une sonde peut voir**. Dans une entreprise, une
partie des règles change sans rien laisser dans les systèmes : consigne orale, pratique d'un valideur,
document jamais mis à jour. Seul l'**audit** d'une partie des décisions peut le révéler.

Nous n'avons pas trouvé de travail qui réunisse, pour un agent compilé : gardes, sondes et audits dans un
même système ; un budget d'audit explicite avec contrôle des fausses alarmes ; une mesure de la perte en
euros par type de dérive. C'est une absence constatée dans nos recherches, pas une preuve de nouveauté.

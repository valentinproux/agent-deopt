# Relecture critique de l'étude 1

Relecture du commit `da2ad7c`. Aucun fichier de `src/` n'est modifié. Les commandes de l'annexe redonnent les
chiffres marqués **[A1]** à **[A9]** ; les propriétés exactes sont dans `tests/test_relecture.py` ; le reste se lit
dans le code ou dans `results/`.

**Avis.** La statistique est correcte et les résultats se reproduisent à l'octet près. Ce sont l'interprétation et
deux comparaisons qui ne tiennent pas : les « euros perdus » n'en sont pas, l'avantage de l'e-detector sur la
fenêtre vient du démarrage à froid, et les segments ont été jugés avec un seuil quatre fois trop strict.

## Bloquant

### B1. Les « pertes » sont des factures dues, payées sans la bonne signature
- **Preuve [A1].** `experiment.py:32` compte toute facture payée alors que la vérité n'était pas `pay`. Sur `oral`
  et `exemption`, programme sans contrôle : 7,91 M€ et 1,85 M€, dont **0 €** sur des factures à bloquer. Tout
  vient de factures conformes qui devaient passer par un responsable.
- **Conséquence.** « Euros wrongly paid », « losses » et la figure à 7,9 M€ seront démontés à la première question :
  l'entreprise devait cet argent.
- **Correction.** Écrire « montants payés sans la validation requise ». Réserver « payé à tort » aux factures à
  bloquer, et y compter l'excédent facturé plutôt que le montant entier.

### B2. 1b : la fenêtre part vide, ce qui fabrique la victoire de l'e-detector
- **Preuve [A2].** `amendment1.py:37-39` commence chaque mesure de délai avec un détecteur neuf. Une fenêtre de 50
  ne peut pas sonner avant 50 audits, d'où les 51 et 50 du tableau. Avec 200 audits normaux avant le changement
  (c'est la situation de l'étude 1 : 4 000 factures à 5 %), en écartant les suites qui sonnent avant :

  | Audits avant l'alarme | 5 % | 8 % | 15 % | 30 % |
  |---|---|---|---|---|
  | Fenêtre | 115 | 51 | 23,0 | 10,4 |
  | CUSUM | 118 | 51 | 20,6 | 9,1 |
  | E-detector calibré | 119 | 54 | 22,9 | 9,8 |
  | E-detector, seuil théorique | 127 | 59 | 24,5 | 9,6 |

  Erreur type : 3 environ à 5 %, 0,2 à 0,5 à 15 et 30 %.
- **Conséquence.** « L'e-detector bat la fenêtre sur les changements francs » est faux en régime établi : ils sont
  pratiquement à égalité.
- **Correction.** Publier les deux départs, à froid et après 200 audits, et retirer la phrase.

### B3. 1c : la moyenne des segments divise le budget de fausses alarmes par quatre
- **Preuve [A9].** `monitor.py:76`. Le détecteur d'un segment n'avance que sur ses propres audits, donc
  E[M_s] ≤ N_s(t). La somme vaut au plus t, la **moyenne** au plus t/K. L'énumération exacte sur deux segments et
  cinq audits donne 2,5 et non 5. La garantie réelle est donc de K × 1 000 = 4 000 audits, contre 1 000 pour
  `audit`. Durée simulée à 2 % : 5 292 (± 143) contre 1 446 (± 41) ; avec la somme, 1 334 (± 29).
- **Preuve [A3].** À garantie égale (somme), mêmes graines que 1c :

  | Réduction | `audit` | `segments` publié | `segments`, somme |
  |---|---|---|---|
  | `oral` | 93,5 % | 86,0 % | 90,4 % |
  | `exemption` | 85,3 % | 86,4 % | **88,4 %** |

  Écart apparié à `audit` : 3,1 points perdus sur `oral` (± 0,5), 3,0 gagnés sur `exemption` (± 1,2).
- **Conséquence.** La prédiction « moins de 5 points perdus sur `oral` » est déclarée fausse à cause du seuil. À
  garantie égale elle est vraie. « Barely helped » (README) doit changer.
- **Correction.** Utiliser la somme dans `SegmentedEDetector.value`, corriger la docstring, relancer 1c et dire dans
  un amendement 2 pourquoi le verdict change. L'analyse reste exploratoire.

### B4. README : « 85% to 94% » ne vient pas du protocole
- **Preuve.** Avec les réglages figés, `audit` donne 85 % sur `oral` et **54 %** sur `exemption`
  (`study1_summary.csv`), et H2 est partielle. Les 85 à 94 % viennent de 1c, réglée après lecture des résultats
  (`study1c_summary.csv`). La figure aussi (`figures.py:18`). Le README donne la fourchette sans le dire.
- **Correction.** « Avec les réglages écrits d'avance : 85 % et 54 %. Après réglage, sur de nouveaux flux : 94 %
  et 85 %. »

## Important

### I1. Le pourcentage dépend surtout de la longueur du flux
- **Preuve [A1].** La perte s'arrête à la détection, celle du programme seul croît sans fin. Même simulation, coupée
  plus tôt après le changement :

  | Factures après le changement | 1 000 | 2 000 | 4 000 | 8 000 (publié) |
  |---|---|---|---|---|
  | `oral` | 54 % | 76 % | 88 % | 94 % |
  | `exemption` | 37 % | 58 % | 75 % | 85 % |
- **Correction.** Mettre en avant le délai et le montant exposé avant détection, et donner l'horizon avec tout
  pourcentage.

### I2. Les fausses alarmes sont sous-dites, et H4 n'était pas prouvée
- 0 sur 40 laisse possible un taux de 7,2 % (borne unilatérale à 95 %) : H4 (« moins de 5 % ») n'était pas établie.
  `inflation` et `stable` partagent leurs graines et n'ajoutent pas 40 flux indépendants.
- **Preuve [A4].** Sur 200 graines neuves, réglages de l'étude 1 : 0 fausse alarme, borne à 1,5 %. **H4 tient.**
- Avec les réglages de la figure et du README (2 %, 1 000 audits), `audit` sonne à tort sur **9 flux sur 200**
  (4,5 %, intervalle 2,1 à 8,4 %), la fenêtre sur 0. Sur `announced`, 13 flux sur 200 ont une alarme d'audit
  inutile après le changement.
- La garantie porte sur une durée **moyenne**. Avec 1 000 audits, l'inégalité de Markov borne à 60 % la probabilité
  d'une fausse alarme en 600 audits ; la simulation à 2 % donne 29 % **[A9]**.
- **Correction.** Publier ces taux et ajouter au README : « moyenne, pas probabilité par flux ».

### I3. La garantie ne vaut que si le programme respecte déjà la tolérance
- **Preuve.** La requalification accepte jusqu'à 6 désaccords sur 160 (3,75 %) et vise 8 % (`runtime.py:49`), alors
  que le détecteur tolère 4 %, ou 2 % dans 1c. Probabilité simulée d'alarme en 600 audits, tolérance 2 % **[A9]** :
  29 % si le vrai taux est 2 %, 73 % à 3 %, 95 % à 4 %.
- **Preuve [A5].** Sur 200 reconstructions `oral`, 6,5 % des programmes déployés dépassent 2 % de désaccords ; aucun
  ne dépasse 4 %. Un compilateur moins bon ferait tourner le système en boucle : alarme, reconstruction, alarme.
- **Correction.** Lier la limite de requalification à la tolérance, et compter les reconstructions en boucle.

### I4. Le programme déployé n'est pas celui qui a été testé
- La borne de Clopper-Pearson porte sur `candidate`, appris sur 60 % des traces ; `runtime.py:202` déploie un autre
  arbre, réappris sur 100 %. En pratique il est meilleur (1,34 % contre 1,86 % en moyenne **[A5]**), mais moins bon
  dans 14,5 % des cas, et sans borne.
- La borne suppose des données de même loi. **Preuve [A6]** : si la règle change à la 360e trace sur 400, le
  programme déployé a en moyenne **7,0 %** d'erreurs (14,3 % au 9e décile). L'étude ne rencontre pas ce cas :
  aucune alarme n'y précède le changement (`early_alarm` vaut 0 partout).
- **Correction.** Déployer le candidat, ou écrire que la borne porte sur la procédure ; ajouter un scénario où le
  changement tombe pendant la reconstruction.

### I5. Le tirage au montant teste une autre hypothèse
- L'espérance est `audit_rate × E[montant relatif × désaccord]`. La borne est valide si la part de désaccords **en
  euros** reste sous 4 %, pas la part en factures. **Preuve [A7]** : des désaccords limités aux 1 % de factures les
  plus grosses (1,2 % des factures, 12 % des euros) déclenchent 60 flux sur 60. L'alarme peut être souhaitable,
  mais ce n'est pas la garantie annoncée.
- Cela explique H3 **[A7]** : sur `exemption`, 8,8 % des factures sont en désaccord mais 6,0 % des euros, juste au-dessus de
  la tolérance de 4 % ; sur `oral`, 14,9 % et 22,3 %. Les transporteurs ne sont pas de petites factures : la
  catégorie est tirée indépendamment du montant. Ce sont les factures dont la décision change qui sont plus petites
  (2 875 € contre 4 584 €), car au-dessus de 10 000 € un responsable validait déjà.
- La borne suppose aussi que les montants ne sont pas prévisibles à partir du passé (pas de grosses factures
  groupées en fin de mois).
- **Correction.** Nommer la tolérance « part des euros » et corriger l'explication du README.

### I6. Les petits changements passent, par construction
- **Preuve [A8].** Réglages de 1c, scénario `oral`, seuil abaissé à une autre valeur :

  | Nouveau seuil | Décisions changées | Réduction | Fenêtre |
  |---|---|---|---|
  | 5 000 € | 14 % | 94 % | 90 % |
  | 7 000 € | 6 % | 81 % | 59 % |
  | 8 000 € | 4 % | 56 % | 24 % |
  | 9 000 € | 2 % | 21 % | 4 % |
- L'étude ne contient que des changements massifs. C'est aussi le seul terrain où l'e-detector domine nettement la
  fenêtre, sans calibrage égal toutefois.
- **Correction.** Publier cette courbe et la règle : un changement sous la tolérance n'a pas de garantie de détection.

### I7. Le programme reçoit la forme de la règle
- `program.py:31-34` fournit tous les rapports entre champs, dont montant sur réception, qui est la règle de
  blocage. **Preuve [A5]** : 1,1 % de désaccords avec ces rapports, dont 1 % vient de la référence ; **5,9 %** sans,
  donc au-dessus des deux tolérances avant tout changement.
- De plus `make_stream` fait coïncider chaque contrôle avec un scénario : la garde voit la nouvelle catégorie, la
  sonde voit le numéro de version.
- **Correction.** Le dire dans le README. L'étude 2 doit mesurer ce taux avant de fixer la tolérance.

### I8. 1b n'est pas calibrée à égalité
- **Preuve [A9].** Avec 3 000 répétitions neuves : fenêtre 1 093, CUSUM 1 037, e-detector 1 211. La grille grossière
  (`amendment1.py:48`, pas de 18 %) pénalise l'e-detector de 11 à 17 %. Le CUSUM est réglé avec le vrai taux de
  départ et une cible (10 %) au milieu des taux testés.
- « CUSUM meilleur partout » n'est pas établi à 5 % face à la fenêtre (124 ± 4 contre 127 ± 3).
- **Correction.** Calibrer par bissection à 2 % près et publier les erreurs types.

### I9. Le coût de la référence humaine est absent
- Sur `oral`, la référence doit être une personne : environ 1 000 factures sur 12 000, dont 400 d'affilée pour
  reconstruire, et chaque audit bloque le paiement. Aucun coût ni délai humain n'est compté.
- Si la référence ignore la nouvelle règle, 0 alarme sur 40 flux **[A9]**. La limite est écrite dans le
  README, mais trop bas : elle conditionne le résultat principal.
- **Correction.** Compter les heures, et remonter la condition à côté du chiffre.

## Mineur

- **M1.** `segments` avec `guards=False` lève `KeyError: 'marketplace'` sur `new_category` (`monitor.py:83`).
- **M2.** `runtime.py:89-92` : le tirage au montant lit `stream.euros`, la vérité du simulateur, même quand `cents`
  livre des centimes. Fuite limitée à cette case du tableau, effet non mesuré.
- **M3.** `renamed` : la phase de référence connaît la date du renommage (`runtime.py:185-186`), et la politique « sans
  contrôle » est quand même reconstruite. Ce scénario ne départage rien.
- **M4.** `accepts_fields` compare l'ordre des colonnes : un simple réordonnancement force une reconstruction.
- **M5.** La garantie des segments demande la tolérance dans **chaque** segment. Avec 2 % au global mais 11 % sur
  `transport`, alarme en 624 audits en moyenne **[A9]**, contre 1 446 pour le détecteur global.
- **M6.** `median_delay` ignore les flux non détectés : 4 125 pour `audit_eur` sur `exemption`, sur 32 % des flux.
- **M7.** « nine kinds of change » : il y en a huit, plus `stable`. « about two minutes » : 2 min 51 s sur 2 cœurs.
- **M8.** Gardes « free » : le contrôle l'est, pas l'envoi à la référence (3,8 % des factures sur `new_category`).
- **M9.** « They stop 0% » est vrai par construction, le protocole l'admet pour H1. Le README devrait le dire.
- **M10.** L'historique montre le protocole avant le code, mais 96 secondes avant. Dire « écrit avant », pas
  « préenregistré ».

## Ce qui tient

| Vérification | Résultat |
|---|---|
| E[M_t] ≤ t, mélange de cinq paris | Égalité exacte à la limite, par énumération des 256 suites de 8 audits, pour 2, 4 et 20 % |
| Audits dépendants du passé | Tient : seule la moyenne conditionnelle compte |
| Durée avant fausse alarme ≥ seuil | M_t − t est une surmartingale, donc E[arrêt] ≥ seuil. Simulé : 1 446 pour 1 000 ; 7 079 pour 5 000 [A9] |
| Facteurs positifs | pari × tolérance < 1 pour tout multiple gardé, et une observation négative est refusée |
| Pondération au montant | Sans biais, même avec montants et erreurs corrélés ; tolérance à lire en euros (I5) |
| Requalification | Borne d'union : la réutilisation des données est permise. Risque total ≤ 5 % par reconstruction, pour le candidat et à loi constante (I4) |
| Usage du futur | Décisions et appels identiques avant le changement, pour 8 politiques et 5 scénarios |
| Comparaison appariée | Mêmes flux, erreurs de référence et tirages. Fenêtre devant l'e-detector sur 39 graines sur 40 (`oral`), 35 et 4 égalités (`exemption`) |
| Audit qui remplace la décision | Cohérent : l'appel est compté et l'erreur de la référence est subie |
| Moment du changement [A8] | Peu d'effet, à 4 000 factures d'horizon : 87 à 89 % sur `oral`, 67 à 74 % sur `exemption`, pour un changement entre 400 et 8 000 |
| Censure de 1b | Sans effet : coupure à 20 fois la durée visée |
| `make results` | Les cinq fichiers identiques à l'octet près |
| Chiffres du README et des résultats | Tous retrouvés dans les CSV ; seule leur lecture est contestée |

Ces points sont verrouillés dans `tests/test_relecture.py` quand un test rapide le permet.

## Dix questions d'entretien

1. **Ces 7,9 M€, l'entreprise les a perdus ?**
   Non. Ce sont des factures dues, payées sans la validation que la nouvelle règle demandait. C'est un défaut de
   contrôle interne. La mesure devait s'appeler autrement.
2. **Pourquoi un e-detector si une fenêtre fait aussi bien ?**
   En détection, je n'ai pas montré d'avantage net à réglage égal. Son intérêt est un seuil donné par la théorie,
   sans simulation. Si on peut calibrer, un CUSUM ou une fenêtre conviennent.
3. **Que garantit exactement votre seuil ?**
   Une durée moyenne d'au moins 1 000 audits avant fausse alarme, si le désaccord moyen reste sous la tolérance.
   Ce n'est pas une probabilité par flux. J'ai mesuré 9 flux sur 200 avec une fausse alarme.
4. **Comment choisir la tolérance ?**
   Au-dessus du désaccord normal, ici 1,1 %, donc 2 %. Trop bas, le système reconstruit en boucle. Trop haut, il
   rate les petits changements : un seuil passé de 10 000 à 9 000 € n'est réduit que de 21 %.
5. **Et si le modèle de référence ne connaît pas la nouvelle règle ?**
   L'audit ne sert alors à rien : zéro alarme sur 40 flux. Pour une consigne orale il faut une personne. Le système
   réduit son travail à environ 8 % des factures, il ne la remplace pas.
6. **Où est le LLM ?**
   Nulle part dans l'étude 1. La référence est la règle exacte avec 1 % d'erreurs, le programme est un arbre de
   décision. J'ai testé la surveillance d'abord ; de vrais agents viennent dans l'étude 2.
7. **Votre simulateur n'avantage-t-il pas votre méthode ?**
   Si : l'arbre reçoit les rapports qui définissent la règle, et les changements testés sont gros. Sans ces
   rapports, le désaccord normal passe à 5,9 % et les tolérances choisies ne conviennent plus.
8. **Avez-vous réglé les paramètres après avoir vu les résultats ?**
   Oui, et c'est écrit dans l'amendement 1. Réglages d'avance : 85 et 54 %. Après réglage, sur de nouvelles
   graines : 94 et 85 %. Le second couple est exploratoire.
9. **Réutiliser les données entre deux requalifications, est-ce valide ?**
   Oui : j'additionne les risques de chaque essai, divisés par deux à chaque fois, sans supposer l'indépendance. La
   borne porte sur le programme testé, et suppose que la règle ne change pas pendant la collecte.
10. **Qu'est-ce qui est nouveau ?**
    Ni la compilation, ni les gardes, ni l'e-detector : tout est publié. Mon apport est l'assemblage et la mesure
    par type de changement. Je n'ai pas trouvé de travail identique, ce qui ne prouve pas qu'il n'existe pas.

## Annexe : rejouer les chiffres

À lancer depuis la racine, dans un fichier hors du dépôt : `uv run python relecture.py` (environ 7 minutes sur
2 cœurs). Les chiffres dépendent des graines indiquées.

```python
import numpy as np

import deopt.runtime as rt
from deopt.amendment1 import make, mean_time
from deopt.monitor import EDetector, SegmentedEDetector
from deopt.program import Program
from deopt.world import HOLD, PAY, Rule, make_stream, reference_decisions

STUDY, TUNED = rt.Config(), rt.Config(tolerated_disagreement=0.02, run_length=1_000)
POLICY = {p.name: p for p in (*rt.POLICIES, rt.SEGMENTS)}


def setup(scenario, seed, change=4_000, n=12_000, threshold=None):
    past = make_stream("stable", 100_000 + seed, n=2_000)
    program = Program(past.frame, reference_decisions(past.truth, 100_000 + seed), 0)
    s = make_stream(scenario, seed, n, change)
    if threshold:
        rule = Rule(manager_above=threshold)
        new = rule.decide(s.euros, s.frame["received_value"].to_numpy(), s.frame["category"])
        s.truth = np.where(np.arange(n) >= change, new, s.truth)
    return past, program, s, reference_decisions(s.truth, seed)


def loss(name, scenario, seed, change=4_000, n=12_000, threshold=None):
    past, program, s, ref = setup(scenario, seed, change, n, threshold)
    out = rt.run(s, ref, program, POLICY[name], past.euros, seed, TUNED)
    return (s.euros * ((out.decisions == PAY) & (s.truth != PAY)))[change:], s.truth[change:]


def cut(name, scenario, horizon=None, **kw):
    a, b = (
        sum(loss(p, scenario, s, **kw)[0][:horizon].sum() for s in range(1_000, 1_040))
        for p in (name, "compiled")
    )
    return round(100 * (1 - a / b), 1)


print("A1 part des factures à bloquer dans la perte, puis réduction par horizon")
for scenario in ("oral", "exemption"):
    runs = [loss("compiled", scenario, s) for s in range(1_000, 1_040)]
    print(scenario, sum(e.sum() for e, _ in runs) / 40, sum(e[t == HOLD].sum() for e, t in runs))
    print([cut("audit", scenario, h) for h in (1_000, 2_000, 4_000, 8_000)])

print("A2 délais après 0 ou 200 audits normaux")
for before in (0, 200):
    for kind, setting in (("window", 0.061), ("cusum", 3.4), ("e", 849.59), ("e", 1_000)):
        row = []
        for rate in (0.05, 0.08, 0.15, 0.30):
            rng, times = np.random.default_rng([9, before, int(rate * 1_000)]), []
            while len(times) < 1_000:
                d = make(kind, setting)
                if any([d.update(float(z)) for z in rng.random(before) < 0.02]):
                    continue
                times.append(1)
                while not d.update(float(rng.random() < rate)):
                    times[-1] += 1
            row.append(round(np.mean(times), 1))
        print(before, kind, setting, row)

print("A3 segments : moyenne publiée, puis somme")
print([cut("segments", s) for s in ("oral", "exemption")])
original = rt.SegmentedEDetector
rt.SegmentedEDetector = lambda names, b, a: SegmentedEDetector(names, b, a / len(names))
print([cut("segments", s) for s in ("oral", "exemption")])
for scenario in ("oral", "exemption"):
    total = {
        p: np.array([loss(p, scenario, s)[0].sum() for s in range(1_000, 1_040)])
        for p in ("compiled", "audit", "segments")
    }
    gap = 100 * (total["segments"] - total["audit"]) / total["compiled"].mean()
    print("points perdus face à audit", scenario, gap.mean(), "+-", gap.std() / 40**0.5)
rt.SegmentedEDetector = original

print("A4 flux avec une fausse alarme d'audit, sur 200")
for config in (STUDY, TUNED):
    for name, scenario in (("audit", "stable"), ("window", "stable"), ("audit", "announced")):
        count = 0
        for seed in range(5_000, 5_200):
            past, program, s, ref = setup(scenario, seed)
            alarms = rt.run(s, ref, program, POLICY[name], past.euros, seed, config).alarms
            count += any(k == "audit" and (scenario == "stable" or i >= 4_000) for i, k in alarms)
        print(config.run_length, name, scenario, count)


def rebuild(seed, change, n):
    s = make_stream("oral", seed, n, change)
    ref = reference_decisions(s.truth, seed)
    out = rt.Outcome(np.full(n, -1), np.zeros(n, bool))
    return s, ref, *rt._reference_phase(s, ref, STUDY, 0, out)


print("A5 candidat et programme déployé, puis arbre sans les rapports")
pairs = []
for seed in range(200):
    s, ref, deployed, stop = rebuild(seed, 0, 6_000)
    candidate = Program(s.frame.iloc[: int(0.6 * stop)], ref[: int(0.6 * stop)], 0)
    t = make_stream("oral", 90_000 + seed, 8_000, 0)
    truth = reference_decisions(t.truth, 90_000 + seed)
    pairs.append([(p.run(t.frame) != truth).mean() for p in (candidate, deployed)])
c, d = np.array(pairs).T
print(c.mean(), d.mean(), (d > c).mean(), (d > 0.02).mean(), (d > 0.04).mean())


class NoRatio(Program):
    def _features(self, f):
        flags = [f[k] == v for k in self._text for v in self.known[k]]
        return np.column_stack([f[k] for k in self._numeric] + flags).astype(float)


for kind in (Program, NoRatio):
    rates = []
    for seed in range(40):
        past, _, s, ref = setup("stable", seed)
        labels = reference_decisions(past.truth, 100_000 + seed)
        rates.append((kind(past.frame, labels, 0).run(s.frame) != ref).mean())
    print(kind.__name__, np.mean(rates))

print("A6 changement à la 360e trace d'une reconstruction")
errors = []
for seed in range(100):
    program = rebuild(seed, 360, 3_000)[2]
    t = make_stream("oral", 90_000 + seed, 6_000, 0)
    errors.append((program.run(t.frame) != t.truth).mean() if program else np.nan)
print(np.nanmean(errors), np.nanquantile(errors, 0.9))

print("A7 désaccords sur les 1 % de factures les plus grosses")
past, count = make_stream("stable", 1, 2_000).euros, 0
rng = np.random.default_rng(5)
for seed in range(60):
    e = make_stream("stable", 7_000 + seed).euros
    p, big = rt._amount_probability(e, past, STUDY), e > np.quantile(past, 0.99)
    z = 0.05 * e / past.mean() / p * ((rng.random(len(e)) < p) & big)
    detector = EDetector(0.05 * 0.04, 5_000 / 0.05)
    count += any(detector.update(v) for v in z)
print(count, big.mean(), (e * big).mean() / past.mean())
for scenario in ("oral", "exemption"):
    rows = []
    for seed in range(40):
        past, program, s, ref = setup(scenario, seed)
        wrong, e = (program.run(s.frame) != ref)[4_000:], s.euros[4_000:]
        moved = (make_stream("stable", seed).truth != s.truth)[4_000:]
        weighted = (e * wrong).mean() / past.euros.mean()
        rows.append((wrong.mean(), weighted, e[moved].mean(), e.mean()))
    print(scenario, "factures, euros, montant changé, montant moyen", np.mean(rows, axis=0))

print("A8 petits changements, puis moment du changement")
for threshold in (7_000, 8_000, 9_000):
    print(threshold, [cut(p, "oral", threshold=threshold) for p in ("audit", "window")])
for change in (400, 2_000, 4_000, 8_000):
    print(change, [cut("audit", s, change=change, n=change + 4_000) for s in ("oral", "exemption")])

print("A9 durée moyenne avant alarme, erreur type, part de suites en alarme en 600 audits")


def length(rates, bound=0.02, goal=1_000, shares=(1.0,), runs=1_000):
    rng, k = np.random.default_rng(77), len(shares)
    bets = (np.array([1.5, 2, 3, 5, 10]) - 1) / (1 - bound)
    state, alive, times = np.zeros((runs, k, 5)), np.arange(runs), np.zeros(runs)
    for t in range(1, 60_000):
        row, g = np.arange(len(alive)), rng.choice(k, len(alive), p=shares)
        z = rng.random(len(alive)) < np.asarray(rates)[g]
        state[row, g] = (state[row, g] + 1) * (1 + bets * (z[:, None] - bound))
        ring = state.mean((1, 2)) >= goal
        times[alive[ring]] = t
        state, alive = state[~ring], alive[~ring]
        if not len(alive):
            break
    return round(times.mean()), round(times.std() / runs**0.5), (times < 600).mean()


FOUR = (0.4, 0.3, 0.2, 0.1)
print("global", length([0.02]), length([0.04], 0.04, 5_000))
print("segments, moyenne puis somme", length([0.02] * 4, shares=FOUR), end=" ")
print(length([0.02] * 4, goal=250, shares=FOUR))
print("transport à 11 %", length([0.01, 0.01, 0.01, 0.11], shares=FOUR))
print("taux réel 3 et 4 %", length([0.03]), length([0.04]))
for kind, setting in (("window", 0.061), ("cusum", 3.4), ("e", 849.59)):
    print(kind, mean_time(kind, setting, 0.02, 3_000, seed=31))
count = 0
for seed in range(1_000, 1_040):
    past, program, s, _ = setup("oral", seed)
    ref = reference_decisions(make_stream("stable", seed).truth, seed)
    count += len(rt.run(s, ref, program, POLICY["audit"], past.euros, seed, TUNED).alarms) > 0
print("référence ignorante, flux avec alarme", count)
```

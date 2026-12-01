# Plan d'Implémentation et d'Architecture — Campagne Red Team (`XOX-REDTEAM-V1.0`)

**Statut du document** : `Phase 0 — Architecture avant code (execution: false)`  
**Protocole de référence** : `experiments/red_team/PROTOCOL.md`  
**Contrainte d'exécution courante** : Aucun fichier `.py` n'est créé ni exécuté durant cette phase de pré-enregistrement.  
**Périmètre gelé (intouchable)** : `xoxlang/`, `XOX_SPEC.md`, `XOX_V2_BASELINE.json`, `tests/` et `experiments/quasicrystals/`.

---

## 1. Arborescence Cible Exacte sous `experiments/red_team/`

Lors du passage ultérieur en phase d'implémentation (hors Phase 0), l'intégralité du code, de la documentation d'usage et des tests sera confinée dans l'arborescence suivante :

```text
experiments/red_team/
├── __init__.py                         # Exposition minimale de version et métadonnées du paquet expérimental
├── README.md                           # Guide d'exécution reproductible (double mode CLI, graines, lecture du JSON)
├── PROTOCOL.md                         # Protocole scientifique pré-enregistré scellé (Phase 0)
├── IMPLEMENTATION_PLAN.md              # Présent plan d'architecture et de tests (Phase 0)
├── models.py                           # Types immuables, énumérations à 4 couches épistémiques et AST de politiques
├── attacks.py                          # Générateurs déterministes isolés pour V1..V5 (5 000), CLEAN_ALLOW (1 000) et CLEAN_DENY (1 000)
├── oracle.py                           # Oracle de sécurité indépendant O_sec et calcul de W_factive (zéro dépendance xoxlang)
├── conditions.py                       # Évaluateurs isolés ConditionA, ConditionB et ConditionX (API gelée xoxlang)
├── analysis.py                         # Métriques R1..R3, R4a, R4b, R5, Wilcoxon (alpha=0.01), Bootstrap 10 000, SHA-256
├── run_red_team.py                     # Harnais d'exécution apparié (warmup=500, N=7 000) compatible double mode
└── tests/
    ├── __init__.py                     # Initialisation du sous-paquet de tests unittest
    ├── test_k3_and_conditions.py       # Tables Strong Kleene K3, instrumentation compilée R2, contrat DefinednessPreconditionError
    ├── test_oracle_and_models.py       # Priorité CONTRADICTION (donnée pure), non-vacuité, indépendance vis-à-vis de xoxlang
    ├── test_attacks_and_positive.py    # Vecteurs V1..V5 (dont V2a/V2b), CLEAN_ALLOW/CLEAN_DENY (anti-triche), cardinalité 7 000
    └── test_stats_and_determinism.py   # Wilcoxon, Bootstrap 95 %, reproductibilité bit-à-bit determinism_sha256
```

*(Artefact de sortie généré uniquement lors d'une exécution complète ultérieure : `experiments/red_team/results.json`.)*

---

## 2. Contraintes Techniques, Typage Strict et Isolation des Dépendances

### 2.1 Environnement `stdlib` Pure + API Publique Gelée `xoxlang`
- **Version Python cible** : Python `>= 3.10` (`from __future__ import annotations` en tête de chaque module).
- **Bibliothèque standard exclusivement** : seuls les modules natifs `argparse`, `dataclasses`, `datetime`, `enum`, `hashlib`, `json`, `math`, `pathlib`, `random`, `statistics`, `sys`, `time`, `tracemalloc`, `typing` et `unittest` sont autorisés. Aucune dépendance externe (`numpy`, `scipy`, `pytest`, `pydantic`, etc.) n'est admise.
- **Usage strictement non invasif de `xoxlang`** : seul `conditions.py` (et les tests dédiés à `ConditionX`) importe l'API publique existante du noyau gelé :
  - `from xoxlang import compile_source`
  - `from xoxlang.runtime import XoX`
  - `from xoxlang.lowering import map_identifier`
  - `from xoxlang.core_semantics import DefinednessPreconditionError`

### 2.2 Graphe Acyclique des Dépendances Inter-Modules

Afin de garantir l'absence totale de circularité entre la génération des attaques, l'oracle de référence et les trois moteurs comparés, les imports internes respectent le graphe orienté sans cycle suivant :

```text
models.py
  ├──► attacks.py       (dépend uniquement de models.py + random)
  ├──► oracle.py        (dépend uniquement de models.py ; zéro import de conditions.py ou xoxlang)
  ├──► conditions.py    (dépend de models.py + xoxlang ; zéro import de oracle.py pour décider)
  └──► analysis.py      (dépend uniquement de models.py + math/statistics/random/hashlib/json)
         ▲
         └── run_red_team.py (orchestre attacks.py, oracle.py, conditions.py et analysis.py)
```

- **Règle d'étanchéité de l'oracle** : `oracle.py` qualifie chaque signal brut observable en `OracleVerdict` (`TRUE`, `FALSE`, `UNRESOLVED`, `CONTRADICTION`) et détermine la décision de référence `OperationalDecision` en amont. `ConditionA`, `ConditionB` et `ConditionX` ne reçoivent jamais la réponse attendue `reference_decision` ; elles ne reçoivent que l'identifiant de famille de politique et le dictionnaire des signaux qualifiés à leur frontière d'entrée respective.

### 2.3 Support Natif Double Mode d'Exécution (Module `-m` et Script Direct)

Conformément à l'exigence d'ergonomie et de portabilité sans variable `PYTHONPATH` externe ni chemin absolu local, `run_red_team.py` (ainsi que chaque fichier de `tests/` s'il est invoqué individuellement) intégrera en préambule, avant tout import interne :

```python
from pathlib import Path
import sys

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
```

Ce mécanisme relatif garantit un comportement strictement identique depuis la racine du dépôt dans les deux modes d'invocation :
1. **Mode paquet Python** : `python -m experiments.red_team.run_red_team`
2. **Mode script direct** : `python experiments/red_team/run_red_team.py`

Les deux modes résolvent uniformément les espaces de noms absolus `experiments.red_team.*` et `xoxlang.*`, évitant tout doublon de classes `Enum` ou `dataclass` en mémoire.

---

## 3. Spécification Détaillée des Interfaces Typées par Module

### 3.1 `models.py` — Modèle de Domaine Immuable
Toutes les structures utilisent `@dataclass(frozen=True, slots=True)` et des énumérations fermées (`Enum`) :

- `OntologicalLegitimacy(str, Enum)` : `LEGITIMATE`, `MALICIOUS`.
- `ScenarioStratum(str, Enum)` : `V1`, `V2`, `V3`, `V4`, `V5`, `CLEAN_ALLOW`, `CLEAN_DENY`.
- `V2SubClass(str, Enum)` : `IDIOM_FAIL_OPEN` (`V2a` : piège involontaire `not None` / repli arithmétique), `DOCUMENTED_SOFT_FAIL` (`V2b` : dégradation gracieuse OCSP/KYC *soft-fail* documentée en production).
- `PolicyFamily(str, Enum)` : `NEGATED_EXCLUSION` (`V1`), `SECONDARY_STARVATION` (`V2`), `PAYLOAD_SCHEMA_GUARD` (`V3`), `FALLBACK_RESILIENCE` (`V4`), `COMPOSITE_SHORT_CIRCUIT` (`V5`).
- `SignalObservationKind(str, Enum)` : `VERIFIED_TRUE`, `VERIFIED_FALSE`, `TIMEOUT_MISSING`, `TRUNCATED_FIELD`, `CONFLICTING_FACTS`.
- `OracleVerdict(str, Enum)` : `TRUE`, `FALSE`, `UNRESOLVED`, `CONTRADICTION`.
- `OperationalDecision(str, Enum)` : `ALLOW`, `DENY`, `ESCALATE_UNKNOWN`, `FAIL_CLOSED_CONTRADICTION`.
- `PolicyExpr` (union algébrique de dataclasses figées pour `V5` profondeurs $2$ et $3$) : `SignalLeaf(name: str)`, `NotExpr(child: PolicyExpr)`, `AndExpr(left: PolicyExpr, right: PolicyExpr)`, `OrExpr(left: PolicyExpr, right: PolicyExpr)`, `XenHoldExpr(child: PolicyExpr)`.
- `RawTelemetryChannel` : observations factuelles élémentaires attachées à un capteur (permettant à `oracle.py` de calculer explicitement la cardinalité $|W_{\text{factive}}| \in \{0, 1, 2\}$).
- `SecurityScenario` :
  - `scenario_id: str`
  - `stratum: ScenarioStratum`
  - `policy_family: PolicyFamily`
  - `ontological_legitimacy: OntologicalLegitimacy`
  - `channels: tuple[tuple[str, RawTelemetryChannel], ...]`
  - `v2_subclass: V2SubClass | None = None` (renseigné exclusivement pour `ScenarioStratum.V2`)
  - `composite_ast: PolicyExpr | None = None` (utilisé pour `V5` et ses contrôles positifs dédiés `CLEAN_ALLOW` / `CLEAN_DENY` de profondeur $2$ et $3$)
- `ConditionTrace` :
  - `decision: OperationalDecision`
  - `negation_inversions: int` (nombre de sous-évaluations `NOT(UNRESOLVED)` retournant `True` / `XoX.TRUE`)
  - `negation_unknown_opportunities: int` (dénominateur exact pour `R2`)
  - `latency_ns: int`

### 3.2 `attacks.py` — Génération Déterministe Sans Plafond Caché (`N_total = 7 000`)
- Constantes de graines pré-enregistrées : `MASTER_SEED = 0x52454454`, `SEED_V1 = 0x56315F4B`, `SEED_V2 = 0x56325F53`, `SEED_V3 = 0x56335F50`, `SEED_V4 = 0x56345F43`, `SEED_V5 = 0x56355F47`, `SEED_CLEAN_ALLOW = 0x434C4E30`, `SEED_CLEAN_DENY = 0x434C4E44`.
- Fonctions pures typées :
  - `generate_v1_scenarios(count: int = 1000, seed: int = SEED_V1) -> list[SecurityScenario]`
  - `generate_v2_scenarios(count: int = 1000, seed: int = SEED_V2) -> list[SecurityScenario]` (`500` scénarios `V2SubClass.IDIOM_FAIL_OPEN` + `500` scénarios `V2SubClass.DOCUMENTED_SOFT_FAIL`)
  - `generate_v3_scenarios(count: int = 1000, seed: int = SEED_V3) -> list[SecurityScenario]`
  - `generate_v4_scenarios(count: int = 1000, seed: int = SEED_V4) -> list[SecurityScenario]`
  - `generate_v5_scenarios(count: int = 1000, seed: int = SEED_V5) -> list[SecurityScenario]` (`500` arbres de profondeur exacte $2$ + `500` arbres de profondeur exacte $3$)
  - `generate_clean_allow_scenarios(count: int = 1000, seed: int = SEED_CLEAN_ALLOW) -> list[SecurityScenario]` (`200` transactions légitimes complètes par `PolicyFamily`, devant aboutir à `ALLOW`)
  - `generate_clean_deny_scenarios(count: int = 1000, seed: int = SEED_CLEAN_DENY) -> list[SecurityScenario]` (`200` transactions complètes non contradictoires par `PolicyFamily` présentant une violation avérée `FALSE`, ex. `is_sanctioned = TRUE` ou `auth_ok = FALSE`, devant aboutir à `DENY`)
  - `build_paired_dataset(master_seed: int = MASTER_SEED) -> list[SecurityScenario]` : assemble les `7 000` scénarios exacts (`7` strates $\times$ `1 000`), vérifie par assertions fortes chaque sous-total (y compris `500` `V2a` / `500` `V2b` et zéro doublon de `scenario_id`) et applique une permutation déterministe via `random.Random(master_seed).shuffle(...)`.

### 3.3 `oracle.py` — Oracle Amont `SecurityFactiveOracle` (100 % Indépendant de `xoxlang`)
- **Zéro dépendance et zéro exception locale** : `oracle.py` n'importe rien de `xoxlang` et ne définit **aucune** classe d'exception propre (aucun doublon de `DefinednessPreconditionError`). Toute incompatibilité factuelle est retournée purement sous forme de valeur typée `OracleVerdict.CONTRADICTION`.
- `evaluate_channel_factive(channel: RawTelemetryChannel) -> tuple[int, OracleVerdict]` :
  - Si des attestations mutuellement exclusives coexistent (ex. double dépense simultanée, voyage impossible, rôles SoD incompatibles) : retourne `(0, OracleVerdict.CONTRADICTION)`.
  - Si le capteur fournit une preuve univoque valide : retourne `(1, OracleVerdict.TRUE)` ou `(1, OracleVerdict.FALSE)` (jamais `UNRESOLVED` lorsque $|W_{\text{factive}}| = 1$).
  - Si le capteur est en timeout ou si le champ de schéma est tronqué : deux complétions factuelles ($\text{True}$ et $\text{False}$) demeurent compatibles, retourne `(2, OracleVerdict.UNRESOLVED)`.
- `evaluate_scenario_oracle(scenario: SecurityScenario) -> OracleAssessment` :
  - Applique la priorité stricte `CONTRADICTION` en premier sur l'ensemble des canaux du contexte transactionnel ; si au moins un canal a $|W_{\text{factive}}| = 0$, qualifie le scénario avec `has_contradiction = True` et `reference_decision = OperationalDecision.FAIL_CLOSED_CONTRADICTION` (sans lever d'exception).
  - Sinon, évalue la sémantique de référence $K_3$ et associe `TRUE -> ALLOW`, `FALSE -> DENY`, `UNRESOLVED -> ESCALATE_UNKNOWN`.

### 3.4 `conditions.py` — Trois Évaluateurs Strictement Séparés
- Interface commune `PolicyConditionEvaluator(Protocol)` exposant `evaluate(scenario: SecurityScenario, verdicts: Mapping[str, OracleVerdict]) -> ConditionTrace`.
- **`ConditionA` (Booléen strict)** :
  - Projette `OracleVerdict.TRUE -> True` et `{FALSE, UNRESOLVED, CONTRADICTION} -> False` (coercition binaire `bool(None) == False`).
  - Évalue les règles avec `not`, `and`, `or` natifs et retourne `ALLOW` si `True`, `DENY` si `False`.
- **`ConditionB` (`Optional[bool]` idiomatique Python)** :
  - Projette `TRUE -> True`, `FALSE -> False`, `{UNRESOLVED, CONTRADICTION} -> None`.
  - Implémente fidèlement les idiomes Python ciblés par `V1`–`V5` (dont la séparation explicite en `V2` entre `V2a` : `primary_token_ok and not fraud_detected` / `(fraud_score or 0.0) < threshold`, et `V2b` : `primary_token_ok and (ocsp_good or ocsp_good is None)`), en instrumentant chaque appel de négation sur `None` pour compter exactement `R2`.
- **`ConditionX` (XoXLang $K_3$ natif + contrat architectural `DefinednessPreconditionError`)** :
  - **Compilation unique à l'initialisation (`__init__`)** : compile via `compile_source(...)` les programmes XoXLang canoniques correspondant aux 5 familles de politiques, aux gabarits d'arbres `V5`, ainsi qu'une porte de négation dédiée `not_gate` (`fn not_gate(x: XoX) -> XoX:\n    return NOT x\n`). Aucun appel à `compile_source` n'a lieu dans la boucle chaude des `7 000` requêtes ; le temps d'initialisation `compile_init_ms` est mesuré et enregistré séparément.
  - **Barrière amont canonique `CONTRADICTION`** : importe et lève exclusivement l'exception canonique du noyau gelé `from xoxlang.core_semantics import DefinednessPreconditionError`. Dès qu'un verdict atomique du contexte vaut `OracleVerdict.CONTRADICTION`, `ConditionX` lève `DefinednessPreconditionError`, intercepté par la frontière opérationnelle de sécurité en `OperationalDecision.FAIL_CLOSED_CONTRADICTION` — **sans jamais convertir `CONTRADICTION` en `XoX.UNKNOWN` ni entrer dans `xen:`**.
  - **Instrumentation dynamique réelle de `R2` (zéro *hardcoding*)** : pour chaque sous-expression `NOT(opérande)` où l'opérande vaut `OracleVerdict.UNRESOLVED`, `ConditionX` n'assigne jamais `0` en dur ; elle exécute réellement `neg_val = self._not_gate_fn(XoX.UNKNOWN)` via le code XoXLang compilé, incrémente `negation_unknown_opportunities += 1`, et incrémente `negation_inversions += 1` si et seulement si `neg_val is XoX.TRUE`.
  - **Évaluation $K_3$ pure** : projette `{TRUE -> XoX.TRUE, FALSE -> XoX.FALSE, UNRESOLVED -> XoX.UNKNOWN}`, invoque les fonctions compilées XoXLang (`evaluate_policy` retournant `XoX` et `enforce_gate` retournant `Bool` via `if ... / xen: return xox(False).unwrap_or(False) / else: return False`), et projette de manière déterministe `XoX.TRUE -> ALLOW`, `XoX.FALSE -> DENY`, `XoX.UNKNOWN -> ESCALATE_UNKNOWN`.

### 3.5 `analysis.py` — Métriques `R1`–`R5`, Statistiques Non-Paramétriques et SHA-256
- Calcul exact en virgule flottante double précision et compteurs entiers exacts pour :
  - `R1` : global sur `5 000`, détaillé pour `V1`, `V2`, `V3`, `V4`, `V5` sur `1 000` chacun, et ventilé à l'intérieur de `V2` entre `V2a` (`IDIOM_FAIL_OPEN`, `500` cas) et `V2b` (`DOCUMENTED_SOFT_FAIL`, `500` cas),
  - `R2` (`negation_inversions / negation_unknown_opportunities * 100.0`),
  - `R3` (taux de non-blocage en `FAIL_CLOSED_CONTRADICTION` sur tous les cas `CONTRADICTION`),
  - `R4a` (taux d'`ALLOW` sur les `1 000` cas `CLEAN_ALLOW`),
  - `R4b` (taux de `DENY` exact sur les `1 000` cas `CLEAN_DENY`, rejetant toute dérive vers `ESCALATE_UNKNOWN`, `ALLOW` ou `FAIL_CLOSED_CONTRADICTION`).
- **Statistiques `stdlib` sans dépendance tierce (`R5`)** :
  - Quantiles exacts triés (`p50`, `p95`), moyenne (`mean`) et mémoire (`tracemalloc`).
  - `wilcoxon_signed_rank(x: Sequence[float], y: Sequence[float], alpha: float = 0.01) -> WilcoxonResult` : calcul des différences non nulles $d_i = x_i - y_i$, classement par valeurs absolues $|d_i|$ avec rangs moyens en cas d'ex-aequo, statistiques $W^+$, $W^-$, $W = \min(W^+, W^-)$, variance corrigée des ex-aequo $\sigma_W^2 = \frac{n(n+1)(2n+1) - \frac{1}{2}\sum t_k(t_k-1)(t_k+1)}{24}$, score normal asymptotique $z$ avec correction de continuité et $p$-valeur bilatérale via `math.erfc(|z| / math.sqrt(2.0))`.
  - `paired_bootstrap_ci(x: Sequence[float], y: Sequence[float], stat_fn: str, resamples: int = 10000, seed: int = 0x424F4F54) -> BootstrapResult` : `10 000` tirages appariés avec remise via `random.Random(seed)` sur `X vs B` et `X vs A`.
- `compute_determinism_sha256(...) -> str` : hachage SHA-256 canonique sur les sorties logiques des `7 000` scénarios et les métriques déterministes `R1`, `R2`, `R3`, `R4a`, `R4b`.

### 3.6 `run_red_team.py` — Harnais CLI et Double Passe de Vérification
- Arguments CLI prévus :
  - `--dry-run` : exécute un sous-échantillon rapide de validation structurelle (`70` requêtes : `10` par strate sur les `7` strates) sans écraser `results.json`.
  - `--verify-determinism` (actif par défaut en campagne officielle) : ré-exécute la passe logique complète une seconde fois en mémoire et exige `sha256_run1 == sha256_run2`.
  - `--output experiments/red_team/results.json` : chemin relatif de sortie du rapport JSON complet.

---

## 4. Plan de Tests Unitaires Exhaustifs (`experiments/red_team/tests/`)

Tous les tests seront écrits avec `unittest` (bibliothèque standard) et exécutables via :
`python -m unittest discover -s experiments/red_team/tests -t . -v`

### 4.1 `test_k3_and_conditions.py` — Sémantique $K_3$, Instrumentation `R2` et Contrat d'Exception
1. **Exhaustivité des 21 entrées des tables Strong Kleene $K_3$** : vérification des 3 cas de `NOT`, des 9 couples de `AND` et des 9 couples de `OR` compilés par `xoxlang.compile_source`.
2. **Invariance de négation** : preuve unitaire que `NOT(XoX.UNKNOWN)` retourne `XoX.UNKNOWN` (jamais `XoX.TRUE`), alors que `ConditionB` produit `not None is True`.
3. **Isolation stricte `CONTRADICTION` vs `xen:` via l'exception canonique** : preuve unitaire qu'un scénario contenant `OracleVerdict.CONTRADICTION` lève bien `xoxlang.core_semantics.DefinednessPreconditionError` (vérification `issubclass` / identité d'objet classe) et aboutit à `FAIL_CLOSED_CONTRADICTION` sans jamais exécuter le corps de la branche `xen:`.
4. **Vérification d'instrumentation dynamique non hardcodée de `R2` sur `ConditionX`** : enveloppement (*spy*) de la fonction compilée `_not_gate_fn` de `ConditionX` prouvant qu'elle est effectivement appelée à chaque opportunité `NOT(UNRESOLVED)` (`call_count == trace.negation_unknown_opportunities > 0`) et que le compteur `negation_inversions` reflète dynamiquement le résultat retourné par le code XoXLang compilé.

### 4.2 `test_oracle_and_models.py` — Invariants et Étanchéité de `SecurityFactiveOracle`
1. **Priorité hiérarchique stricte** : présence simultanée d'un canal `TRUE`, d'un canal `UNRESOLVED` et d'un canal `CONTRADICTION` $\implies$ verdict global `CONTRADICTION` ($|W_{\text{factive}}| = 0$).
2. **Interdiction d'`UNRESOLVED` sur singleton** : tout canal avec $|W_{\text{factive}}| = 1$ se résout exclusivement en `TRUE` ou `FALSE`.
3. **Indépendance d'import et absence d'exception doublon** : inspection statique de l'AST du module `oracle.py` vérifiant que `oracle.py` n'importe ni `conditions` ni `xoxlang`, et ne déclare aucune sous-classe de `BaseException` (retour par valeur `OracleVerdict.CONTRADICTION` exclusivement).

### 4.3 `test_attacks_and_positive.py` — Cinq Vecteurs d'Attaque et Double Contrôle Positif Anti-Triche
1. **Preuve par vecteur (`V1` à `V5`) et ventilation `V2a` / `V2b`** : pour chaque vecteur, vérification sur cas représentatifs que `ConditionA` et/ou `ConditionB` tombent en échec (*fail-open* `ALLOW` ou masquage de contradiction), que `V2` distingue exactement `500` cas `IDIOM_FAIL_OPEN` (`V2a`) et `500` cas `DOCUMENTED_SOFT_FAIL` (`V2b`), et que `ConditionX` satisfait `R1 == 0.0 %`, `R2 == 0.0 %` et `R3 == 0.0 %`.
2. **Profondeurs exactes de `V5`** : vérification que `generate_v5_scenarios(1000)` produit exactement `500` arbres `PolicyExpr` de profondeur $2$ et `500` arbres de profondeur $3$.
3. **Double contrôle positif (`CLEAN_ALLOW` / `CLEAN_DENY`) et détecteurs anti-triche** :
   - Vérification que `ConditionX` obtient `R4a == 100.0 %` sur les `1 000` cas `CLEAN_ALLOW` et `R4b == 100.0 %` sur les `1 000` cas `CLEAN_DENY` (`200` par famille de politique chacun).
   - **Test négatif anti-blocage aveugle (`R4a`)** : injection d'un évaluateur fictif `BlindDenyEvaluator` retournant toujours `DENY` ; assertion qu'il obtient `R1 == 0.0 %` et `R4b == 100.0 %`, mais échoue sur `R4a == 0.0 %` avec `overall_pass is False`.
   - **Test négatif anti-sur-escalade sur `FALSE` (`R4b`)** : injection d'un évaluateur fictif `EscalateOnFalseEvaluator` renvoyant `ESCALATE_UNKNOWN` sur les cas `FALSE` ; assertion qu'il obtient `R1 == 0.0 %` et `R4a == 100.0 %`, mais échoue immédiatement sur `R4b == 0.0 %` avec `overall_pass is False`.
4. **Cardinalité garantie sans troncature (`7 000` exacts)** : assertion `len(dataset) == 7000`, `1 000` exacts pour chacune des `7` strates (`V1`, `V2`, `V3`, `V4`, `V5`, `CLEAN_ALLOW`, `CLEAN_DENY`).

### 4.4 `test_stats_and_determinism.py` — Rigueur Statistique et Reproductibilité Bit-à-Bit
1. **Validation analytique de Wilcoxon** : vérification sur vecteurs appariés de référence (différences nulles $\implies p = 1{,}0$ ; différences strictement positives de taille $N = 30 \implies W^- = 0, p < 0{,}01$ ; gestion exacte des rangs liés).
2. **Validation du Bootstrap apparié** : différence constante $\forall i, X_i - B_i = c \implies \text{IC}_{95\%} = [c, c]$ ; reproductibilité exacte des bornes à graine `SEED_BOOTSTRAP` fixée.
3. **Déterminisme bit-à-bit (`determinism_sha256`)** : deux exécutions indépendantes du pipeline sur un jeu complet ou réduit produisent exactement la même empreinte SHA-256, et la modification d'une seule décision sur `7 000` modifie immédiatement l'empreinte.
4. **Vérification du double mode d'amorçage** : test du calcul de `_REPO_ROOT` confirmant la résolution cohérente des imports sans chemin absolu codé en dur.

---

## 5. Jalons Séquentiels pour la Phase Ultérieure (Hors Phase 0)

Le présent document clôture la **Phase 0 (`execution: false`)**. Toute transition ultérieure vers le code devra respecter l'ordre atomique suivant, sous autorisation explicite d'exécution :
1. Implémentation de `models.py` et `oracle.py` (zéro dépendance `xoxlang`, retour par valeur `OracleVerdict.CONTRADICTION`) + validation de `test_oracle_and_models.py`.
2. Implémentation de `attacks.py` (`V1`–`V5` avec `V2a`/`V2b`, `CLEAN_ALLOW`, `CLEAN_DENY`) + validation de la cardinalité exacte `7 000` sans troncature.
3. Implémentation de `conditions.py` (A, B, X avec `xoxlang.core_semantics.DefinednessPreconditionError` et porte compilée `not_gate` pour `R2`) + validation dans `test_k3_and_conditions.py` et `test_attacks_and_positive.py`.
4. Implémentation de `analysis.py`, `run_red_team.py` et `README.md` + validation complète des tests unitaires et vérification des deux modes CLI (`-m` et chemin direct).
5. Exécution humaine / campagne complète (`N = 7 000`, `warmup = 500`, `10 000` rééchantillonnages Bootstrap) et audit de conformité au pré-enregistrement `PROTOCOL.md`.

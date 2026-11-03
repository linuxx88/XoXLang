# Plan d'Implémentation Expérimentale Isolée (Quasi-Cristaux & K3)

**Périmètre** : `experiments/quasicrystals/`  
**Conformité Normative** : Protocole V2.1  
**Contraintes** : Noyau S1 `xoxlang/` gelé et intouché, zéro exécution de code (`execution: false`).

---

## 1. Modules Attendus & Spécification des Interfaces

### 1.1 `FibonacciGenerator` (`generators/fibonacci.py`)
- **Responsabilité** : Génération du mot fini déterministe $w_{11}$ ($F_{12}=144$ lettres) par la substitution $\sigma(L)=LS, \sigma(S)=L$, sans PRNG. Échantillonnage déterministe de fenêtres glissantes ($W \in \{3,5,8\}$) avec masquage ($M \in \{0\%, 20\%, 40\%\}$) via `SEED = 0x5F3759DF`.
- **Interface** :
  ```python
  class FibonacciGenerator:
      def __init__(self, seed: int = 0x5F3759DF): ...
      def build_canonical_word(self, steps: int = 11) -> str: ...
      def sample_windows(self, count: int = 1000, width: int = 5, mask_ratio: float = 0.2) -> list[WindowQuery]: ...
  ```

### 1.2 `PenroseP3Generator` (`generators/penrose_p3.py`)
- **Responsabilité** : Déflation récursive exacte des triangles de Robinson ($A \to A'+B'$, $B \to A'+2B'$) sur 7 générations. Assemblage des losanges P3 (épais = 2 triangles obtus $B$, mince = 2 triangles aigus $A$). Extraction de 500 patchs circulaires ($R = 3\phi^2$) bruités ($\epsilon \le 0.15s$) via `SEED = 0x1337C0DE`.
- **Interface** :
  ```python
  class PenroseP3Generator:
      def __init__(self, seed: int = 0x1337C0DE): ...
      def generate_tiling(self, generations: int = 7) -> list[Rhombus]: ...
      def sample_patches(self, count: int = 500, radius: float = 3.0 * (PHI**2), noise_max: float = 0.15) -> list[PatchQuery]: ...
  ```

### 1.3 `FactiveOracle` (`oracle.py`)
- **Responsabilité** : Calcul géométrique indépendant de l'espace des mondes admissibles $W_{\text{factive}}$ et classification hiérarchique :
  1. `CONTRADICTION` si $|W_{\text{factive}}| = 0$ (arrêt fail-closed)
  2. `TRUE` si $\forall \omega \in W_{\text{factive}}, P(\omega) = \text{True}$ ($|W_{\text{factive}}| \ge 1$)
  3. `FALSE` si $\forall \omega \in W_{\text{factive}}, P(\omega) = \text{False}$ ($|W_{\text{factive}}| \ge 1$)
  4. `UNRESOLVED` si $\exists \omega_1, \omega_2 \in W_{\text{factive}}, P(\omega_1) \neq P(\omega_2)$ ($|W_{\text{factive}}| \ge 2$)
- **Interface** :
  ```python
  class FactiveOracle:
      def evaluate_query(self, query: SpatialQuery) -> OracleVerdict: ...
  ```

### 1.4 `ConditionA` (`baselines/baseline_a_classic.py`)
- **Responsabilité** : Baseline binaire dure classique. Tranche par seuil euclidien médian sans modéliser l'incertitude.
- **Interface** :
  ```python
  class ConditionA:
      def classify(self, query: SpatialQuery) -> bool: ...
  ```

### 1.5 `ConditionB` (`baselines/baseline_b_structured.py`)
- **Responsabilité** : Baseline binaire structurée avec sentinelles (`Optional[bool]`), énumérations et levée manuelle d'exceptions.
- **Interface** :
  ```python
  class ConditionB:
      def classify(self, query: SpatialQuery) -> StructuredResult: ...
  ```

### 1.6 `ConditionX` (`baselines/condition_x_xox.py`)
- **Responsabilité** : Évaluation native avec le noyau S1 `xoxlang` (logique $K_3$, constructeurs `True`, `False`, `Unknown`, `xen:`, `unwrap_or`). Strictement aucun contournement ni modification de `xoxlang/`.
- **Interface** :
  ```python
  class ConditionX:
      def classify(self, query: SpatialQuery) -> XoXResult: ...
  ```

### 1.7 `StatisticalAnalysis` (`analysis.py`)
- **Responsabilité** : Évaluation appariée des 5 000 requêtes. Calcul du test des rangs signés de Wilcoxon ($\alpha=0.01$), Bootstrap apparié à 95% (10 000 itérations), vérification des métriques M1-M5 et rapport de conformité PASS/FAIL.
- **Interface** :
  ```python
  class StatisticalAnalysis:
      def compute_paired_metrics(self, results_a: list, results_b: list, results_x: list, oracle: list) -> BenchmarkReport: ...
  ```

---

## 2. Dépendances et Isolation du Noyau

- **Dépendances Externes** : Aucune bibliothèque externe hors de la bibliothèque standard Python (`math`, `random`, `time`, `tracemalloc`, `dataclasses`, `typing`).
- **Dépendance XoXLang** : `ConditionX` importe exclusivement l'API publique de `xoxlang` gelé (`xoxlang.runtime.XoX`, etc.).
- **Immutabilité de S1** : Interdiction absolue d'éditer le répertoire `xoxlang/`.

---

## 3. Plan de Tests Unitaires Prévu

Avant tout benchmark comparatif complet, une suite de tests unitaires isolée (`experiments/quasicrystals/tests/`) validera chaque composant :
1. `test_fibonacci.py` : Longueur exacte 144, fréquences des lettres (89 L, 55 S), déterminisme du générateur.
2. `test_penrose.py` : Conservation d'aire sur déflation $A \to A'+B'$ et $B \to A'+2B'$, comptage exact des losanges.
3. `test_oracle.py` : Détection correcte de `CONTRADICTION`, exclusion de vacuité, détection de `UNRESOLVED` sur cas frontières.
4. `test_conditions.py` : Comportement des trois conditions sur cas nominaux et cas dégénérés.

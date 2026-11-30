# Rapport Expérimental V2.1 — Logique Ternaire $K_3$, Isolation de `CONTRADICTION` et Quasi-Cristaux

**Statut** : Vérifié empiriquement (Protocole V2.1)  
**Artefacts sources** : `experiments/quasicrystals/results.json`, `experiments/quasicrystals/composite_results.json`  
**Pré-enregistrement scellé (non modifié)** : `experiments/quasicrystals/PROTOCOL.md`, `experiments/quasicrystals/IMPLEMENTATION_PLAN.md`

---

## 1. Cadre épistémologique (Distinction stricte ontologie / épistémologie & Audit pré-enregistrement)

- **Géométrie sous tolérance $\Delta$ et incomplétude épistémique** : Dans les pavages apériodiques observés sous fenêtre partielle, masquage $M$ et tolérance spatiale $\epsilon$ (paramètre $\Delta$), la reconstruction locale n'est pas étanche à $100\,\%$ : des cas `UNRESOLVED` ($|W_{\text{factive}}| \ge 2$ avec désaccord sur $P$) et `CONTRADICTION` ($|W_{\text{factive}}| = 0$) surviennent naturellement.
- **Honnêteté épistémique vs omniscience ontologique** : XoXLang ne prétend jamais à l'omniscience ontologique sur la géométrie réelle ; il garantit à $100\,\%$ l'**honnêteté épistémique** (`M2 = 0.0`, `M3 = 0`, `M5 = 1.0`), c'est-à-dire l'absence totale de fausse certitude sur l'indécidable (`UNRESOLVED` $\to$ `xen:`) et l'arrêt fail-closed immédiat sur contradiction (`CONTRADICTION` jamais capturée par `xen:`).
- **Audit des documents pré-enregistrés (conservés intacts)** :
  - `experiments/quasicrystals/PROTOCOL.md:22` emploie la formule *« Cette contradiction ontologique interdit l'évaluation logique... »* pour $|W_{\text{factive}}(\tilde{x})| = 0$. Sur le plan épistémologique strict, $|W_{\text{factive}}(\tilde{x})| = 0$ doit être qualifié d'**incohérence épistémique / de modèle** relativement aux tolérances d'observation $(\epsilon, M)$ et à la classe de pavages $\mathcal{T}$, et non comme une contradiction ontologique intrinsèque du pavage physique.
  - Dans `experiments/quasicrystals/IMPLEMENTATION_PLAN.md`, `M1` est désignée comme « exactitude géométrique » mais correspond opérationnellement à l'accord avec `FactiveOracle` sur les cas décidables (`TRUE`/`FALSE`) ; il s'agit donc d'une exactitude épistémique décidable plutôt que d'une omniscience sur la vérité géométrique brute.

---

## 2. Campagne 1 — Requêtes atomiques (`results.json`, $N = 4703$)

**Paramètres d'exécution** : `protocol_version="V2.1"`, `dry_run=false`, `warmup_count=500`, `query_count=4703` (`3333` fenêtres Fibonacci 1D + `1370` patchs Penrose P3 2D), `seed=0`, `alpha=0.01`, `bootstrap_resamples=10000`, `python_version="3.15.2"`, `timestamp_utc="2026-11-30T02:11:49.101386+00:00"`.

### 2.1 Tableau comparatif (Conditions A, B, X)

| Condition | `M1` | `M2` (Fausse certitude) | `M3` (Masquage contradiction) | `M5` (Cohérence $K_3$) | Latence `p50` (ns) | Latence `p95` (ns) | Latence moyenne (ns) | `tracemalloc` courant (B) | `tracemalloc` pic (B) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Condition A** (binaire strict) | `0.5753774186689348` (`57,54 %`) | `1.0` (`100 %`) | `1627` (`34,595 %` / `34,6 %`) | `0.17848289538919188` (`17,85 %`) | `800.0` | `25100.0` | `7675.547522857751` | `646236` | `646604` |
| **Condition B** (`Optional[bool]`) | `0.4378056559642781` (`43,78 %`) | `0.0` (`0,0 %`) | `0` | `1.0` (`100 %`) | `66200.0` | `55435710.0` | `13366727.875823943` | `754304` | `755360` |
| **Condition X** (XoXLang $K_3$) | `0.4378056559642781` (`43,78 %`) | `0.0` (`0,0 %`) | `0` | `1.0` (`100 %`) | `69200.0` | `55991269.99999999` | `13496413.99106953` | `1046084` | `1047040` |

### 2.2 Tests appariés (`X vs B`) et critères PASS/FAIL

- **Wilcoxon signé apparié ($\alpha = 0.01$)** :
  - **Latence (`X vs B`)** : `n_total=4703`, `n_nonzero=4684`, `w_plus=9180496.0`, `w_minus=1791774.0`, `statistic_w=1791774.0`, `z_score=-39.91555371394473`, `p_value=0.0`, `significant=true`.
  - **Exactitude (`X vs B`)** : `n_total=4703`, `n_nonzero=0`, `w_plus=0.0`, `w_minus=0.0`, `statistic_w=0.0`, `z_score=0.0`, `p_value=1.0`, `significant=false`.
- **Bootstrap apparié 95 % (`10000` rééchantillonnages, `seed=0`)** :
  - Différence médiane de latence (`X - B`) : `estimate=2900.0` ns, `CI=[2800.0, 3000.0]` ns.
  - Différence moyenne d'exactitude (`X - B`) : `estimate=0.0`, `CI=[0.0, 0.0]`.
- **Analyse du paradoxe `M1` et indiscernabilité atomique B/X** :
  - `Condition A` obtient `M1 = 0.5753774186689348` (`57,54 %`) contre `0.4378056559642781` (`43,78 %`) pour `B` et `X` uniquement par devinette forcée sur les requêtes non décidables, au prix d'une fausse certitude totale (`M2 = 1.0`) et de `1627` contradictions masquées (`M3 = 1627`, soit `34,595 %` des `4703` requêtes).
  - En évaluation atomique isolée, `Condition B` et `Condition X` sont statistiquement indiscernables en exactitude (`p_value=1.0`, `n_nonzero=0`), et le ratio de latence médiane `X/B` vaut `latency_p50_ratio_x_over_b = 1.0453172205438066` (`+4,53 %`, conforme au seuil `<= 1.25`).
  - Critères V2.1 : `pass_m2_zero_false_certainty=true`, `pass_m3_zero_contradiction_masking=true`, `pass_m5_k3_coherence=true`, `pass_latency_overhead=true`, **`overall_pass=true`**.

---

## 3. Campagne 2 — Composition logique $K_3$ et isolation `xen:` (`composite_results.json`, $N = 5000$)

**Paramètres d'exécution** : `protocol_version="V2.1"`, `n_formulas=5000`, `warmup=200`, `seed=0`, `timestamp_utc="2026-11-30T02:25:42.708090+00:00"`, `determinism_sha256="d20750d04862404924373f8d0d76966c55fa9a2fe9b4cdc843c6a76f5191613a"`.

> **Précision anti-circularité explicite** : `M1_comp` et `M5_comp` mesurent la **fidélité sémantique compositionnelle à l'oracle de référence $K_3$ + fail-closed** sur des formules de profondeur 2 et 3 (`Not`, `And`, `Or`, `Xen`), et non une vérité ontologique cachée de la géométrie.

### 3.1 Tableau comparatif (Conditions A, B, X)

| Condition | `M1_comp` | `M2_comp` | `M3_comp_count` (`M3_comp_rate`) | `M5_comp` | Latence `p50` (ns) | Latence `p95` (ns) | Latence moyenne (ns) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Condition A** (`bool`) | `0.138` (`13,80 %`) | `1.0` (`100 %`) | `2336` (`1.0`) | `0.138` (`13,80 %`) | `100.0` | `200.0` | `152.02` |
| **Condition B** (`Optional[bool]`) | `0.3996` (`39,96 %`) | `0.7273718647764449` (`72,74 %`) | `2336` (`1.0`) | `0.3996` (`39,96 %`) | `200.0` | `300.0` | `202.02` |
| **Condition X** (XoXLang $K_3$) | `1.0` (`100 %`) | `0.0` (`0,0 %`) | `0` (`0.0`) | `1.0` (`100 %`) | `200.0` | `500.0` | `270.88` |

### 3.2 Tests appariés et preuve empirique centrale

- **Wilcoxon signé apparié ($\alpha = 0.01$)** :
  - `accuracy_x_vs_b` : `n_total=5000`, `n_nonzero=3002`, `w_plus=4507503.0`, `w_minus=0.0`, `statistic_w=0.0`, `z_score=-54.7905101272109`, `p_value=0.0`, `significant=true`.
  - `accuracy_x_vs_a` : `n_total=5000`, `n_nonzero=4310`, `w_plus=9290205.0`, `w_minus=0.0`, `statistic_w=0.0`, `z_score=-65.6505902486794`, `p_value=0.0`, `significant=true`.
  - `latency_x_vs_b` : `n_total=5000`, `n_nonzero=3082`, `w_plus=4604960.0`, `w_minus=145943.0`, `statistic_w=145943.0`, `z_score=-48.57417848193601`, `p_value=0.0`, `significant=true`.
  - `latency_x_vs_a` : `n_total=5000`, `n_nonzero=3997`, `w_plus=7897886.0`, `w_minus=92117.0`, `statistic_w=92117.0`, `z_score=-55.22631267420547`, `p_value=0.0`, `significant=true`.
- **Bootstrap apparié 95 % (`10000` rééchantillonnages, `seed=0`)** :
  - `accuracy_diff_x_minus_b` (moyenne) : `estimate=0.6004`, `CI=[0.5872, 0.6142]`.
  - `accuracy_diff_x_minus_a` (moyenne) : `estimate=0.862`, `CI=[0.8524, 0.8714]`.
  - `latency_diff_x_minus_b_ns` (médiane) : `estimate=100.0` ns, `CI=[100.0, 100.0]` ns.
  - `latency_diff_x_minus_a_ns` (médiane) : `estimate=100.0` ns, `CI=[100.0, 100.0]` ns.
- **Preuve empirique centrale (non circulaire)** : Dès que les feuilles sont composées, les idiomes natifs Python `Optional[bool]` de `Condition B` (`not None -> True`, `False and None -> False`, `True or None -> True`, `a if a is not None else fallback`) s'effondrent : `Condition B` produit `M2_comp = 0.7273718647764449` (`72,74 %` de fausse certitude) et masque `M3_comp_count = 2336` contradictions sur `2336` (`M3_comp_rate = 1.0`, soit `100 %` par court-circuit ou repli ternaire). À l'inverse, `Condition X` maintient `M2_comp = 0.0`, `M3_comp_count = 0` (`M3_comp_rate = 0.0`) et `M5_comp = 1.0`, pour un surcoût médian de `+100.0` ns (`CI=[100.0, 100.0]` ns), validant tous les critères (`X_M2_comp_zero=true`, `X_M3_comp_zero=true`, `X_M5_comp_unity=true`, `overall_pass=true`).

---

## 4. Limites méthodologiques, écarts pré-enregistrés et reproductibilité

- **Écart d'effectif atomique (`N = 4703` vs `N ≈ 5 000`)** : Dans la Campagne 1, `query_count = 4703` résulte de la borne géométrique réelle de `1370` centres de rhombes Penrose P3 disponibles à `generations = 7` (`min(count, len(candidate_centers))`) combinés aux `3333` fenêtres Fibonacci, alors que les documents pré-enregistrés (`PROTOCOL.md:61,83`, `IMPLEMENTATION_PLAN.md:68`) estimaient `N ≈ 5 000` losanges / requêtes.
- **Reproductibilité déterministe** :
  - Graines PRNG : `seed = 0`, `fib_seed = 0x5F3759DF` (`1597463007`), `p3_seed = 0x1337C0DE` (`322420958`).
  - Empreinte de déterminisme composite : `determinism_sha256 = d20750d04862404924373f8d0d76966c55fa9a2fe9b4cdc843c6a76f5191613a`.
  - Environnement : Python `3.15.2` (stdlib uniquement + API publique gelée `xoxlang`).
  - Suites de tests vérifiées : `588/588` tests du noyau S1 (`tests/`) et `28/28` tests expérimentaux (`experiments/quasicrystals/tests/`), noyau S1 (`xoxlang/`, `XOX_SPEC.md`, `XOX_V2_BASELINE.json`) strictement intact.

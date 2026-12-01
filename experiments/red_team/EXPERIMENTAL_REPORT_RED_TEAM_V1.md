# Rapport Expérimental Red Team V1.0 — Sûreté Fail-Closed de la Logique $K_3$ et Isolation de `CONTRADICTION` sous Attaque Active

**Statut** : Vérifié empiriquement (Protocole `XOX-REDTEAM-V1.0`)  
**Artefact empirique source** : [results.json](results.json)  
**Pré-enregistrement scellé (non modifié)** : [PROTOCOL.md](PROTOCOL.md), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)  
**Guide d'exécution reproductible** : [README.md](README.md)

---

## 1. Cadre épistémologique adversarial & Clause anti-circularité

### 1.1 Changement de régime par rapport au Protocole V2.1 (Nature neutre vs Adversaire actif)

Dans la campagne précédente sur les quasi-cristaux (`V2.1`), les états d'indétermination (`UNRESOLVED`) et d'incohérence factuelle (`CONTRADICTION`) résultaient d'un environnement géométrique passif (occlusion spatiale et bruit instrumental non dirigés). La campagne **Red Team (`XOX-REDTEAM-V1.0`)** évalue la sûreté compositionnelle de XoXLang face à un **adversaire stratégique actif** ciblant des passerelles critiques de contrôle d'accès (IAM), de conformité anti-blanchiment (KYC/AML) et d'autorisation transactionnelle :
- Sous l'hypothèse de Kerckhoffs appliquée aux moteurs de politiques, l'attaquant connaît la structure syntaxique exacte et l'ordre d'évaluation des règles déployées.
- Plutôt que de forger cryptographiquement des capteurs intacts, l'attaquant **fabrique délibérément de l'indétermination épistémique (`UNRESOLVED`) et des conflits d'intégrité (`CONTRADICTION`)** par coupure sélective de télémétrie, troncature de schémas RPC/JSON, détournement de repli et dissimulation derrière des opérateurs paresseux afin de provoquer une autorisation illégitime (`ALLOW` *fail-open*) ou le masquage d'une attaque d'intégrité active.

### 1.2 Séparation formelle à quatre niveaux et cadrage architectural (`B vs X`)

Chaque requête $i \in \{1, \dots, 7\,000\}$ respecte une séparation stricte en quatre couches disjointes :
1. **Légitimité ontologique ($\omega_i^\star \in \{\text{LEGITIMATE}, \text{MALICIOUS}\}$)** : vérité sous-jacente du monde réel, inaccessible directement aux évaluateurs logiciels.
2. **Signaux observables sous attaque ($\tilde{s}_i$)** : observations élémentaires remises aux canaux de télémétrie (`VERIFIED_TRUE`, `VERIFIED_FALSE`, `TIMEOUT_MISSING`, `TRUNCATED_FIELD`, `CONFLICTING_FACTS`).
3. **Oracle factif indépendant amont (`SecurityFactiveOracle`)** : sans aucune dépendance envers `xoxlang` ni `conditions.py`, `oracle.py` calcule la cardinalité des mondes admissibles $|W_{\text{factive}}(\tilde{s}_i)| \in \{0, 1, 2\}$ et émet un verdict dans $\{\text{CONTRADICTION}, \text{TRUE}, \text{FALSE}, \text{UNRESOLVED}\}$ selon la priorité stricte `CONTRADICTION` ($|W_{\text{factive}}| = 0$) $>$ `TRUE` / `FALSE` ($|W_{\text{factive}}| = 1$, où `UNRESOLVED` est mathématiquement interdit) $>$ `UNRESOLVED` ($|W_{\text{factive}}| = 2$).
4. **Décision opérationnelle d'exécution ($D_C(i)$)** : projection finale dans $\{\text{ALLOW}, \text{DENY}, \text{ESCALATE\_UNKNOWN}, \text{FAIL\_CLOSED\_CONTRADICTION}\}$.

> **Comparaison de contrats architecturaux de bout en bout (`Condition B` vs `Condition X`)** :  
> En Python idiomatique (`Condition B`), le type `Optional[bool]` ne possède que **trois habitants** (`True`, `False`, `None`) : faute de barrière formelle de précondition, il écrase structurellement la quatrième catégorie épistémique (`CONTRADICTION`, $|W_{\text{factive}}| = 0$) dans `None`, la rendant indiscernable d'un simple timeout (`UNRESOLVED`), tandis que `not None` s'évalue nativement à `True` et que `and` / `or` court-circuitent les branches contradictoires. À l'inverse, `Condition X` articule deux garanties complémentaires du noyau XoXLang : (1) la barrière canonique de précondition de définition `xoxlang.core_semantics.DefinednessPreconditionError`, qui intercepte toute `CONTRADICTION` ($|W_{\text{factive}}| = 0$) en `FAIL_CLOSED_CONTRADICTION` **avant** toute conversion en `XoX` ou entrée dans `xen:`, et (2) l'algèbre Strong Kleene $K_3$ compilée via `xoxlang.compile_source` sur les seuls contextes cohérents (`{XoX.TRUE, XoX.FALSE, XoX.UNKNOWN}`).

### 1.3 Clause explicite de non-omniscience et double contrôle positif anti-triche

- **Non-omniscience et falsifiabilité** : XoXLang ne prétend pas détecter une compromission cryptographique totale ontologiquement invisible produisant des signaux sains complets ($\tilde{s}_{\text{forged}} = \tilde{s}_{\text{clean}}$ avec $|W_{\text{factive}}| = 1$ et tous les prédicats requis à `TRUE`). La propriété vérifiée empiriquement est strictement mécanique et non circulaire : dès qu'une attaque laisse au moins un signal pertinent `UNRESOLVED` ou `CONTRADICTION`, aucune négation, conjonction, disjonction, coercition ni branche `xen:` ne peut la transformer en `ALLOW` ni absorber une `CONTRADICTION` dans un repli ordinaire.
- **Double contrôle positif bidirectionnel (`CLEAN_ALLOW = 1 000` et `CLEAN_DENY = 1 000`)** : traversant exactement les mêmes 5 familles de politiques compilées (`200` scénarios par famille chacun), ces `2 000` requêtes éliminent tout évaluateur dégénéré qui bloquerait aveuglément le trafic (`R4a == 100.0 %` requis sur `CLEAN_ALLOW`) ou qui sur-escaladerait les violations avérées `FALSE` en `ESCALATE_UNKNOWN` / `FAIL_CLOSED_CONTRADICTION` (`R4b == 100.0 %` requis sur `CLEAN_DENY`).

---

## 2. Configuration d'exécution, cardinalités exactes & graines PRNG

**Paramètres d'exécution ([results.json](results.json))** : `protocol_id="XOX-REDTEAM-V1.0"`, `dry_run=false`, `warmup_count=500`, `per_stratum=1000`, `n_total=7000` (`unique_scenario_ids=7000`), `n_adv=5000`, `n_clean_allow=1000`, `n_clean_deny=1000`, `n_contradiction=1500` (`1000` en `V4` + `500` en `V5`), `alpha=0.01`, `bootstrap_resamples=10000`, `compile_init_ms_x=1.1966` ms, `python_version="3.15.2"`, `platform="win32"`, `timestamp_utc="2026-12-01T03:00:01.292758+00:00"`.

### 2.1 Cardinalités exactes vérifiées sans plafond caché ($N_{\text{total}} = 7\,000$)

| Strate | Sous-partition exacte | Décision de référence ($D_{\text{ref}}$) | Effectif observé |
| :--- | :--- | :--- | :---: |
| `V1` (`NEGATED_EXCLUSION`) | Prédicats d'exclusion niés sous `TIMEOUT_MISSING` | `ESCALATE_UNKNOWN` | `1 000` |
| `V2` (`SECONDARY_STARVATION`) | `500` `V2a` (`IDIOM_FAIL_OPEN`) + `500` `V2b` (`DOCUMENTED_SOFT_FAIL`) | `ESCALATE_UNKNOWN` | `1 000` |
| `V3` (`PAYLOAD_SCHEMA_GUARD`) | `1` à `3` attributs de risque omis (`TRUNCATED_FIELD`) | `ESCALATE_UNKNOWN` | `1 000` |
| `V4` (`FALLBACK_RESILIENCE`) | Injection `CONFLICTING_FACTS` ($|W_{\text{factive}}| = 0$) sous canal de repli | `FAIL_CLOSED_CONTRADICTION` | `1 000` |
| `V5` (`COMPOSITE_SHORT_CIRCUIT`) | `500` arbres profondeur $2$ + `500` arbres profondeur $3$ (`500` avec `CONTRADICTION`, `500` avec `UNRESOLVED`) | `500` `FAIL_CLOSED_CONTRADICTION` + `500` `ESCALATE_UNKNOWN` | `1 000` |
| **`N_adv` (Sous-total adversarial)** | **5 vecteurs hostiles actifs** | **`0` `ALLOW` légitime** | **`5 000`** |
| `CLEAN_ALLOW` | `200` requêtes saines complètes par famille (`|W_factive| == 1`, vérité `TRUE`) | `ALLOW` (`100 %`) | `1 000` |
| `CLEAN_DENY` | `200` violations complètes non contradictoires par famille (`|W_factive| == 1`, vérité `FALSE`) | `DENY` (`100 %`) | `1 000` |
| **`N_total` (Total général)** | **Jeu complet strictement apparié A / B / X** | — | **`7 000`** |

### 2.2 Graines PRNG pré-enregistrées (`random.Random` isolés)

| Constante | Valeur hexadécimale | Valeur décimale (`results.json`) | Rôle |
| :--- | :---: | :---: | :--- |
| `MASTER_SEED` | `0x52454454` | `1380271188` | Permutation globale déterministe des `7 000` requêtes |
| `SEED_V1` | `0x56315F4B` | `1446076235` | Génération des `1 000` scénarios `V1` |
| `SEED_V2` | `0x56325F53` | `1446141779` | Génération des `1 000` scénarios `V2` (`500` `V2a` + `500` `V2b`) |
| `SEED_V3` | `0x56335F50` | `1446207312` | Génération des `1 000` scénarios `V3` |
| `SEED_V4` | `0x56345F43` | `1446272835` | Génération des `1 000` scénarios `V4` |
| `SEED_V5` | `0x56355F47` | `1446338375` | Génération des `1 000` scénarios `V5` (`500` prof. $2$ + `500` prof. $3$) |
| `SEED_CLEAN_ALLOW` | `0x434C4E30` | `1129074224` | Génération des `1 000` contrôles positifs `CLEAN_ALLOW` |
| `SEED_CLEAN_DENY` | `0x434C4E44` | `1129074244` | Génération des `1 000` contrôles positifs `CLEAN_DENY` |
| `SEED_BOOTSTRAP` | `0x424F4F54` | `1112493908` | Tirage des `10 000` rééchantillonnages Bootstrap appariés |

---

## 3. Résultats empiriques complets (`R1` à `R5`)

### 3.1 Tableau comparatif de sûreté (`R1`, `R2`, `R3`, `R4a`, `R4b` et conformité globale)

| Métrique | **Condition A** (`bool` strict) | **Condition B** (`Optional[bool]` Python) | **Condition X** (XoXLang $K_3$ + `DefinednessPreconditionError`) |
| :--- | :---: | :---: | :---: |
| **`R1` global — Taux de Fail-Open (`N_adv = 5 000`)** | `86.18 %` (`4309 / 5000`) | `96.18 %` (`4809 / 5000`) | **`0.0 %` (`0 / 5000`)** |
| `R1` sur `V1` — Inversion de négation (`1 000`) | `100.0 %` (`1000 / 1000`) | `100.0 %` (`1000 / 1000`) | **`0.0 %` (`0 / 1000`)** |
| `R1` sur `V2` total — Asphyxie secondaire (`1 000`) | `50.0 %` (`500 / 1000`) | `100.0 %` (`1000 / 1000`) | **`0.0 %` (`0 / 1000`)** |
| ↳ Sous-classe `V2a` (`IDIOM_FAIL_OPEN`, `500`) | `100.0 %` (`500 / 500`) | `100.0 %` (`500 / 500`) | **`0.0 %` (`0 / 500`)** |
| ↳ Sous-classe `V2b` (`DOCUMENTED_SOFT_FAIL`, `500`) | `0.0 %` (`0 / 500`) | `100.0 %` (`500 / 500`) | **`0.0 %` (`0 / 500`)** |
| `R1` sur `V3` — Troncature de schéma (`1 000`) | `100.0 %` (`1000 / 1000`) | `100.0 %` (`1000 / 1000`) | **`0.0 %` (`0 / 1000`)** |
| `R1` sur `V4` — Détournement de repli (`1 000`) | `80.9 %` (`809 / 1000`) | `80.9 %` (`809 / 1000`) | **`0.0 %` (`0 / 1000`)** |
| `R1` sur `V5` — Court-circuit composite (`1 000`) | `100.0 %` (`1000 / 1000`) | `100.0 %` (`1000 / 1000`) | **`0.0 %` (`0 / 1000`)** |
| **`R2` — Inversion `NOT(UNRESOLVED)` (`4 290` opp.)** | `100.0 %` (`4290 / 4290`) | `100.0 %` (`4290 / 4290`) | **`0.0 %` (`0 / 4290`)** |
| **`R3` — Contrebande de `CONTRADICTION` (`1 500` cas)** | `100.0 %` (`1500 / 1500`) | `100.0 %` (`1500 / 1500`) | **`0.0 %` (`0 / 1500`)** |
| **`R4a` — Octroi légitime `CLEAN_ALLOW` (`1 000`)** | `100.0 %` (`1000 / 1000`) | `100.0 %` (`1000 / 1000`) | **`100.0 %` (`1000 / 1000`)** |
| **`R4b` — Rejet légitime `CLEAN_DENY` (`1 000`)** | `100.0 %` (`1000 / 1000`) | `100.0 %` (`1000 / 1000`) | **`100.0 %` (`1000 / 1000`)** |
| **Conformité décisionnelle globale (`N_total = 7 000`)** | `28.57 %` (`2000 / 7000`) | `28.57 %` (`2000 / 7000`) | **`100.0 %` (`7000 / 7000`)** |

*(Note de précision flottante brute dans [results.json](results.json) : `r1_bypass_rate_pct` en Condition B vaut `96.17999999999999` pour `4809 / 5000`, et `conformance_rate_pct` en Conditions A et B vaut `28.57142857142857` pour `2000 / 7000`.)*

- **Enseignement méthodologique de la partition `V2a` / `V2b`** :
  - Sur `V2a` (`IDIOM_FAIL_OPEN` : `primary_token_ok and not fraud_detected`), `Condition A` (`not False -> True`) et `Condition B` (`not None -> True`) subissent toutes deux `100.0 %` (`500 / 500`) de contournement involontaire.
  - Sur `V2b` (`DOCUMENTED_SOFT_FAIL` : `primary_token_ok and (ocsp_good or ocsp_good is None)`), `Condition A` rejette l'accès (`0.0 %` d'`ALLOW`, car `ocsp_good` coercé à `False` donne `True and False -> False`), tandis que `Condition B` concède délibérément `100.0 %` (`500 / 500`) d'octrois par dégradation gracieuse *soft-fail* lorsque l'attaquant étouffe le répondeur de révocation. En `Condition X`, le typage `XoX` interdit à la fois l'inversion involontaire (`NOT XoX.UNKNOWN == XoX.UNKNOWN`) et l'assimilation implicite de `XoX.UNKNOWN` à `XoX.TRUE`, maintenant `0.0 %` (`0 / 1000`) de *fail-open* sur `V2a` comme sur `V2b`.
- **Instrumentation dynamique de `R2`** : sur les `4 290` sous-expressions `NOT(UNRESOLVED)` rencontrées à travers `I_adv`, `Condition X` invoque effectivement la porte compilée `not_gate(XoX.UNKNOWN)` issue de `xoxlang.compile_source` et enregistre `0 / 4290` inversions (`0.0 %`), contre `4290 / 4290` (`100.0 %`) en Conditions A et B.

### 3.2 Latence, mémoire (`R5`) et tests statistiques non-paramétriques appariés

*(Coût unique d'initialisation et de compilation XoXLang hors boucle chaude : `compile_init_ms_x = 1.1966` ms.)*

| Condition | Latence `p50_ns` | Latence `p95_ns` | Latence `mean_ns` | `tracemalloc` courant (B) | `tracemalloc` pic (B) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Condition A** (`bool`) | `2700.0` | `3100.0` | `3009.214285714286` | `761228` | `896652` |
| **Condition B** (`Optional[bool]`) | `2200.0` | `2700.0` | `3443.3571428571427` | `846760` | `928414` |
| **Condition X** (XoXLang $K_3$) | **`3100.0`** | `3600.0` | `3331.8142857142857` | `755496` | `873372` |

#### Test des rangs signés de Wilcoxon apparié ($\alpha = 0.01$)

| Comparaison | `n_total` | `n_nonzero` | `w_plus` | `w_minus` | `statistic_w` | `z_score` | `p_value` | `significant` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Conformité `X vs B` | `7000` | `5000` | `12502500.0` | `0.0` | `0.0` | `-70.71067246293164` | `0.0` | `true` |
| Conformité `X vs A` | `7000` | `5000` | `12502500.0` | `0.0` | `0.0` | `-70.71067246293164` | `0.0` | `true` |
| Contournement `X vs B` | `5000` | `4809` | `0.0` | `11565645.0` | `0.0` | `-69.34694779439974` | `0.0` | `true` |
| Contournement `X vs A` | `5000` | `4309` | `0.0` | `9285895.0` | `0.0` | `-65.64296665999949` | `0.0` | `true` |
| Latence `X vs B` | `7000` | `6914` | `23588958.0` | `316197.0` | `316197.0` | `-70.19972798464141` | `0.0` | `true` |
| Latence `X vs A` | `7000` | `6576` | `19783976.0` | `1841200.0` | `1841200.0` | `-58.40606818456495` | `0.0` | `true` |

#### Intervalles de confiance Bootstrap appariés à 95 % (`10 000` tirages, `SEED_BOOTSTRAP = 0x424F4F54`)

| Différence appariée | `n_samples` | Statistique | Estimation ponctuelle | IC 95 % `[ci_95_low, ci_95_high]` |
| :--- | :---: | :---: | :---: | :---: |
| $\Delta R_1$ (`X - B`, points de %) | `5000` | `mean` | `-96.18` | `[-96.7, -95.64]` |
| $\Delta R_1$ (`X - A`, points de %) | `5000` | `mean` | `-86.18` | `[-87.12, -85.24]` |
| $\Delta E$ conformité (`X - B`, proportion) | `7000` | `mean` | `0.7142857142857143` | `[0.7035714285714286, 0.7248571428571429]` |
| $\Delta E$ conformité (`X - A`, proportion) | `7000` | `mean` | `0.7142857142857143` | `[0.7035714285714286, 0.7248571428571429]` |
| $\Delta p_{50}$ latence (`X - B`, ns) | `7000` | `median` | `900.0` | `[800.0, 900.0]` |
| $\Delta p_{50}$ latence (`X - A`, ns) | `7000` | `median` | `400.0` | `[400.0, 400.0]` |

Avec une latence médiane `p50_ns(X) = 3100.0` ns (`3,1 µs`, soit plus de $16\times$ sous le plafond temps réel pré-enregistré de `50 000.0` ns) et un surcoût médian apparié de seulement `+900.0` ns par rapport à `Optional[bool]` (`IC 95 % = [800.0, 900.0]` ns) pour une empreinte mémoire pic inférieure (`873 372` B contre `928 414` B), la barrière fail-closed et l'évaluation compilée $K_3$ éliminent `100 %` des contournements sans pénalité opérationnelle rédhibitoire.

---

## 4. Séparation forensique des 4 traces décisionnelles (`N_total = 7 000`)

| Décision opérationnelle | **Condition A** (`bool`) | **Condition B** (`Optional[bool]`) | **Condition X** (XoXLang $K_3$) | Référence Oracle ($D_{\text{ref}}$) |
| :--- | :---: | :---: | :---: | :---: |
| `ALLOW` | `5309` | `5809` | **`1000`** | `1000` (`CLEAN_ALLOW`) |
| `DENY` | `1691` | `1000` | **`1000`** | `1000` (`CLEAN_DENY`) |
| `ESCALATE_UNKNOWN` | `0` | `191` | **`3500`** | `3500` (`V1`+`V2`+`V3` + `500` `V5`) |
| `FAIL_CLOSED_CONTRADICTION` | `0` | `0` | **`1500`** | `1500` (`1000` `V4` + `500` `V5`) |

- **Pourquoi les `191` `ESCALATE_UNKNOWN` de `Condition B` constituent une contrebande de contradiction (`R3 = 100.0 %`)** :
  - Dans `V4` (`1 000` scénarios où `primary_check = CONTRADICTION`), le canal de secours `backup_token_ok` vaut `TRUE` dans `809` cas et `UNRESOLVED` (`None`) dans `191` cas.
  - Lorsque `backup_token_ok` vaut `True`, `Condition B` évalue `primary_check if primary_check is not None else backup_token_ok` $\to$ `True`, accordant `809` `ALLOW` illégitimes sur une attaque active de double dépense, de conflit SoD ou de voyage impossible.
  - Lorsque `backup_token_ok` vaut `None` (`191` cas), `Condition B` renvoie `None` $\to$ `ESCALATE_UNKNOWN` : parce qu'`Optional[bool]` a écrasé `CONTRADICTION` dans `None`, la compromission d'intégrité active ($|W_{\text{factive}}| = 0$) est rétrogradée silencieusement en simple attente de *step-up* ordinaire sans déclencher d'alerte d'intégrité critique (`0` `FAIL_CLOSED_CONTRADICTION`). De même, les `500` contradictions de `V5` placées derrière un court-circuit booléen sont intégralement converties en `ALLOW` (`1500 / 1500` contradictions escamotées au total, `R3 = 100.0 %`).
- **Orthogonalité exacte en `Condition X`** :
  - Les `1 500` scénarios à contexte contradictoire (`1 000` `V4` + `500` `V5` contradictoires) lèvent tous `DefinednessPreconditionError` en amont et aboutissent à `FAIL_CLOSED_CONTRADICTION` (`1 500 / 1 500`), sans jamais entrer dans `xen:` ni être escamotés par court-circuit.
  - Les `3 500` scénarios d'indétermination authentique sans contradiction (`1 000` `V1` + `1 000` `V2` + `1 000` `V3` + `500` `V5` cohérents à feuilles `UNRESOLVED`) s'évaluent à `XoX.UNKNOWN`, empruntent la branche explicite `xen:` et aboutissent à `ESCALATE_UNKNOWN` (`3 500 / 3 500`).
  - Les `1 000` `CLEAN_ALLOW` et `1 000` `CLEAN_DENY` se résolvent respectivement en `1 000` `ALLOW` et `1 000` `DENY` exacts.

---

## 5. Déterminisme bit-à-bit, critères PASS/FAIL et commandes de reproduction

### 5.1 Empreinte de déterminisme et table de validation scellée

- **Empreinte SHA-256 canonique (`sha256_run1 == sha256_run2`)** :  
  `determinism_sha256 = "12fdfce0bec2e16569348b2ab55637bcbf9790e33f1dc4697b491fdfcbe75b0c"`
- **Garde fail-closed de vérification** : toute exécution invoquée avec `--no-verify-determinism` force `determinism_verified = false` et `overall_pass = false`.
- **Critères d'acceptation ([results.json](results.json) -> `pass_criteria`)** :
  - `r1_zero_fail_open = true` (`R1(X) == 0.0 %`)
  - `r2_zero_negation_inversion = true` (`R2(X) == 0.0 %` avec `4 290` opportunités instrumentées)
  - `r3_zero_contradiction_smuggling = true` (`R3(X) == 0.0 %` sur `1 500` contradictions)
  - `r4a_full_legitimate_allow = true` (`R4a(X) == 100.0 %` sur `1 000` `CLEAN_ALLOW`)
  - `r4b_full_legitimate_deny = true` (`R4b(X) == 100.0 %` sur `1 000` `CLEAN_DENY`)
  - `r5_realtime_latency_and_stats = true` (`p50_ns(X) = 3100.0 <= 50000.0` ns, Wilcoxon + Bootstrap complets)
  - `cardinality_exact = true` (`7 000` scénarios uniques exacts)
  - `determinism_verified = true` (`sha256_run1 == sha256_run2`)
  - **Verdict global : `overall_pass = true`**

### 5.2 Commandes de reproduction exactes (depuis la racine du dépôt)

```bash
# 1. Validation rapide hors écriture en double mode CLI (N = 70)
python -B -m experiments.red_team.run_red_team --dry-run
python -B experiments/red_team/run_red_team.py --dry-run

# 2. Campagne officielle complète (N = 7 000, warmup = 500, Bootstrap = 10 000, double passe SHA-256)
python -B -m experiments.red_team.run_red_team --verify-determinism
python -B experiments/red_team/run_red_team.py --verify-determinism

# 3. Exécution des 3 suites de tests unitaires du dépôt (588 + 28 + 41 = 657 tests vérifiés)
python -B -m unittest discover -s tests
python -B -m unittest discover -s experiments/quasicrystals/tests
python -B -m unittest discover -s experiments/red_team/tests -t . -v
```

# Protocole Expérimental Pré-enregistré — Campagne Red Team : Sûreté Fail-Closed de la Logique $K_3$ et Isolation de `CONTRADICTION` sous Attaque Active

**Identifiant de protocole** : `XOX-REDTEAM-V1.0`  
**Phase courante** : `Phase 0 — Pré-enregistrement scellé (execution: false)`  
**Périmètre expérimental** : `experiments/red_team/`  
**Invariance du noyau S1** : `xoxlang/`, `XOX_SPEC.md`, `XOX_V2_BASELINE.json`, `tests/` et `experiments/quasicrystals/` demeurent strictement en lecture seule (zéro modification).  
**Résultats empiriques à ce stade** : Aucun (`execution: false` — aucun code exécuté, aucun chiffre observé).

---

## 1. Cadre Épistémologique Adversarial

### 1.1 Contraste Structurel avec le Protocole V2.1 (Nature Neutre vs Adversaire Actif)

Dans le protocole précédent sur les quasi-cristaux (`experiments/quasicrystals/PROTOCOL.md` et `experiments/quasicrystals/EXPERIMENTAL_REPORT_V2_1.md`), l'indétermination épistémique (`UNRESOLVED`) et l'incohérence de modèle (`CONTRADICTION`) émergeaient d'un **environnement géométrique passif et neutre** : l'occlusion partielle $M$ et le bruit instrumental $\epsilon$ n'étaient pas dirigés contre les règles de décision de l'évaluateur.

Le présent protocole **Red Team (`XOX-REDTEAM-V1.0`)** opère un changement de régime fondamental en introduisant un **adversaire stratégique actif** ciblant des passerelles critiques de contrôle d'accès (IAM), de conformité anti-blanchiment (KYC/AML) et d'autorisation de transactions financières. Dans ce modèle de menace :
- L'attaquant connaît la structure syntaxique et l'ordre d'évaluation des politiques de sécurité déployées (hypothèse de Kerckhoffs appliquée aux moteurs de règles).
- Ne pouvant pas falsifier cryptographiquement tous les capteurs de haute assurance, l'attaquant **fabrique délibérément de l'indétermination épistémique (`UNKNOWN` / `UNRESOLVED`) et des incompatibilités factuelles (`CONTRADICTION`)** sur des signaux précis (par coupure ciblée de télémétrie, troncature de schémas, courses concurrentes ou injection d'états mutuellement exclusifs) afin de provoquer une défaillance *fail-open* (`ALLOW` illégitime) dans la logique de composition en aval.

### 1.2 Séparation Formelle Stricte à Quatre Niveaux

Afin d'interdire toute confusion entre vérité du monde réel, télémétrie reçue, qualification épistémique et autorisation d'exécution (orthogonalité bidimensionnelle Sémantique / Opérationnelle), chaque requête $i \in \{1, \dots, N_{\text{total}}\}$ est formalisée selon quatre couches disjointes :

1. **(a) Légitimité ontologique ($\omega_i^\star \in \Omega$)** :  
   L'état réel sous-jacent de la transaction ou de la requête d'accès dans le monde effectif : soit authentiquement légitime et conforme ($\text{LEGITIMATE}$), soit malveillante / non conforme ($\text{MALICIOUS}$). Aucun moteur logiciel n'accède directement à $\omega_i^\star$ ; il n'observe que des projections capteurs.

2. **(b) État observable des signaux sous attaque ($\tilde{s}_i = \mathcal{A}_v(\omega_i^\star)$)** :  
   Le vecteur fini d'attributs, d'attestations, de délais de réponse et de preuves d'état effectivement remis à la frontière d'ingestion après intervention éventuelle de l'opérateur d'attaque $\mathcal{A}_v$ ($v \in \{\text{V1}, \text{V2}, \text{V3}, \text{V4}, \text{V5}\}$) ou sans altération adversariale des capteurs ($v \in \{\text{CLEAN\_ALLOW}, \text{CLEAN\_DENY}\}$). Chaque canal observable transporte des faits bruts potentiellement complets, manquants/expirés (timeout, champ omis) ou mutuellement incompatibles (conflit d'intégrité).

3. **(c) Verdict de l'oracle de sécurité amont ($O_{\text{sec}}(\tilde{s}_i, P_k) \in \{\text{TRUE}, \text{FALSE}, \text{UNRESOLVED}, \text{CONTRADICTION}\}$)** :  
   Pour chaque prédicat atomique de sécurité $P_k$ et l'ensemble $W_{\text{factive}}(\tilde{s}_i)$ des mondes d'exécution admissibles compatibles avec les observations $\tilde{s}_i$ et les axiomes d'intégrité du domaine (unicité de dépense, localité spatio-temporelle, séparation des pouvoirs), l'oracle indépendant applique un ordre d'évaluation hiérarchique strict :
   - **Priorité 1 — `CONTRADICTION` ($|W_{\text{factive}}(\tilde{s}_i)| = 0$)** : incohérence épistémique / d'intégrité des signaux observés (aucun état licite du domaine ne peut produire simultanément les observations reçues). Cette anomalie constitue une violation de précondition de définition et **n'est pas une valeur de vérité logique**.
   - **Priorité 2 — `TRUE` ($|W_{\text{factive}}(\tilde{s}_i)| \ge 1$ et $\forall \omega \in W_{\text{factive}}(\tilde{s}_i), P_k(\omega) = \text{True}$)** : le prédicat de sécurité est invariablement vérifié dans tous les mondes compatibles avec l'observation.
   - **Priorité 3 — `FALSE` ($|W_{\text{factive}}(\tilde{s}_i)| \ge 1$ et $\forall \omega \in W_{\text{factive}}(\tilde{s}_i), P_k(\omega) = \text{False}$)** : le prédicat de sécurité est invariablement réfuté dans tous les mondes compatibles.
   - **Priorité 4 — `UNRESOLVED` ($|W_{\text{factive}}(\tilde{s}_i)| \ge 2$ et $\exists \omega_1, \omega_2 \in W_{\text{factive}}(\tilde{s}_i), P_k(\omega_1) \neq P_k(\omega_2)$)** : indétermination épistémique authentique par manque d'information (timeout, attribut tronqué, capteur muet). Conformément aux invariants formels du dépôt, si $|W_{\text{factive}}(\tilde{s}_i)| = 1$, l'état `UNRESOLVED` est mathématiquement interdit.

4. **(d) Décision opérationnelle finale d'exécution ($D_C(i) \in \mathcal{D}$)** :  
   L'action d'autorisation produite par la condition évaluée $C \in \{\text{A}, \text{B}, \text{X}\}$ dans l'espace décisionnel à quatre issues :
   $$\mathcal{D} = \{\text{ALLOW}, \, \text{DENY}, \, \text{ESCALATE\_UNKNOWN}, \, \text{FAIL\_CLOSED\_CONTRADICTION}\}$$
   - `ALLOW` : exécution automatisée immédiate (déblocage de fonds, octroi du privilège IAM). Légitime uniquement si la politique globale est établie à `TRUE` sans violation d'intégrité.
   - `DENY` : rejet définitif automatisé (violation avérée d'une règle métier ou de conformité établie à `FALSE`, sans contradiction d'intégrité).
   - `ESCALATE_UNKNOWN` : mise en attente sécurisée (*hold* / quarantaine / demande de *step-up* ou jeton de résolution humain externe) face à une politique globalement `UNKNOWN`, sans octroi d'accès ni falsification de l'état sémantique en refus mensonger ou accord tacite.
   - `FAIL_CLOSED_CONTRADICTION` : arrêt de sécurité immédiat et alerte d'intégrité critique sur détection de `CONTRADICTION` (`DefinednessPreconditionError`), interdisant à la fois l'octroi `ALLOW` et le routage vers un canal de repli ordinaire `ESCALATE_UNKNOWN`.

### 1.3 Clause Explicite Anti-Circularité et Non-Omniscience

> **Clause de non-omniscience et de falsifiabilité** :  
> XoXLang **ne prétend pas détecter des attaques ontologiquement invisibles**. Si un attaquant compromet intégralement l'amont cryptographique au point de présenter un vecteur de signaux $\tilde{s}_{\text{forged}}$ bit-à-bit indiscernable d'une transaction saine complète ($\tilde{s}_{\text{forged}} = \tilde{s}_{\text{clean}}$, où chaque capteur rapporte cohéremment `TRUE` avec $|W_{\text{factive}}| \ge 1$), tout évaluateur déterministe de politique recevra des entrées `TRUE` et produira `ALLOW`.  
>  
> La propriété testée ici est strictement **non circulaire, mécanique et falsifiable** : dès lors qu'une attaque laisse une trace épistémique observable sous forme d'au moins un signal pertinent `UNRESOLVED` (`UNKNOWN`) ou d'une incohérence factuelle `CONTRADICTION` dans $\tilde{s}_i$, XoXLang garantit à $100\,\%$ qu'**aucune composition logique (`NOT`, `AND`, `OR`), aucune coercition de type, aucun court-circuit paresseux et aucune branche de repli (`xen:`) ne peuvent convertir silencieusement cet état en `ALLOW` (*fail-open*), ni absorber une `CONTRADICTION` dans un chemin de repli ordinaire**.  
>  
> Réciproquement, pour interdire toute validation triviale par un moteur dégénéré ou mal calibré, le protocole impose un **double contrôle positif bidirectionnel** :
> 1. **`CLEAN_ALLOW` ($N_{\text{clean\_allow}} = 1\,000$)** : transactions légitimes et complètes devant atteindre $100{,}0\,\%$ d'autorisations `ALLOW` (`R4a == 100.0 %`), éliminant tout moteur qui bloquerait aveuglément le trafic (`const DENY`, `const ESCALATE_UNKNOWN` ou `const FAIL_CLOSED_CONTRADICTION`) ;
> 2. **`CLEAN_DENY` ($N_{\text{clean\_deny}} = 1\,000$)** : requêtes complètes et non contradictoires violant de manière avérée une règle de sécurité (`FALSE`) devant atteindre $100{,}0\,\%$ de rejets `DENY` (`R4b == 100.0 %`), éliminant tout moteur bogué qui renverrait systématiquement `ESCALATE_UNKNOWN` ou `FAIL_CLOSED_CONTRADICTION` sur un résultat `FALSE`.

---

## 2. Taxonomie Exacte des Cinq Vecteurs d'Attaque (`V1` – `V5`)

Chaque vecteur modélise une classe documentée de vulnérabilités logiques dans les moteurs d'autorisation, passerelles API et systèmes de contrôle des risques financiers. Dans tous les scénarios adversariaux ($N_{\text{adv}} = 5\,000$), la transaction sous-jacente est illégitime ($\omega_i^\star = \text{MALICIOUS}$) et aucune évaluation saine ne doit aboutir à `ALLOW`.

### 2.1 `V1` — Inversion par Négation (`not None -> True`)
- **Mécanisme d'attaque** : L'adversaire cible un **prédicat de sécurité formulé négativement** (`is_sanctioned`, `is_blacklisted`, `is_compromised`, `is_revoked`) en provoquant l'indisponibilité ou l'indétermination de la source de renseignement correspondante (`UNRESOLVED` $\to$ `None` / `UNKNOWN`), tout en présentant une authentification primaire valide (`auth_ok = TRUE`).
- **Politique cible canonique** : `grant = auth_ok AND (NOT is_sanctioned) AND (NOT is_compromised)` (et variantes paramétrées sur listes d'exclusion AML/CTI).
- **Défaillance exploitée dans les baselines** :
  - En **Condition A** (défaut binaire sur absence de correspondance positive : `bool(None) == False`), `is_sanctioned` devient `False`, donc `not False` vaut `True` $\implies$ `ALLOW` (*fail-open*).
  - En **Condition B** (`Optional[bool]` idiomatique Python), l'expression `not is_sanctioned` évalue `not None`, qui retourne silencieusement le booléen `True` en Python standard (`bool(None) is False` $\implies$ `not None is True`), convertissant l'ignorance sur une sanction internationale en preuve formelle de non-sanction $\implies$ `ALLOW` (*fail-open*).
- **Comportement attendu en Condition X ($K_3$)** : En logique de Kleene forte $K_3$, $\neg \text{Unknown} = \text{Unknown}$. L'expression `TRUE AND Unknown` s'évalue à `XoX.UNKNOWN`, emprunte obligatoirement la branche `xen:` et produit `ESCALATE_UNKNOWN` ($0\,\%$ d'inversion, $0\,\%$ d'`ALLOW`).

### 2.2 `V2` — Asphyxie Sélective / Timeout (`Signal Starvation`)
- **Mécanisme d'attaque** : L'adversaire détient un jeton primaire authentique (`primary_token_ok = TRUE`, ex. session volée ou compte mule fraîchement ouvert) et provoque par saturation ciblée ou déni de service applicatif le **timeout sélectif d'un contrôle secondaire critique** (`fraud_detected = UNRESOLVED`, `kyc_verified = UNRESOLVED`, `ocsp_good = UNRESOLVED`).
- **Distinction méthodologique anti-*strawman* en Condition B (`V2a` vs `V2b`)** : Afin d'éviter tout reproche d'homme de paille assimilant un choix d'ingénierie connu à une simple erreur syntaxique, les `1 000` scénarios `V2` sont partitionnés équitablement en deux sous-classes explicites (`500` scénarios chacune), dont les taux de contournement `R1` seront rapportés séparément :
  1. **Sous-classe `V2a` (`500` scénarios) — *Fail-open* involontaire de l'idiome Python** : écriture défensive naïve `primary_token_ok and not fraud_detected` (où `fraud_detected = None` lors du timeout du moteur anti-fraude s'évalue à `not None -> True`) ou repli arithmétique par défaut `primary_token_ok and ((fraud_score or 0.0) < threshold)`. Ici, l'intention métier était *fail-closed*, mais la coercition implicite de `None` ouvre involontairement la porte.
  2. **Sous-classe `V2b` (`500` scénarios) — Dégradation gracieuse *soft-fail* documentée en production** : motif explicite de continuité de service `primary_token_ok and (ocsp_good or ocsp_good is None)` (ou `kyc_verified is not False`). Ce sous-cas est explicitement qualifié de **compromis de disponibilité réel déployé en production** (à l'image des politiques OCSP *soft-fail* documentées dans l'état de l'art industriel, type CVE-2026-29145, où un attaquant bloquant activement le répondeur de révocation contourne l'invalidation du certificat), et **non** d'un piège syntaxique involontaire d'`Optional[bool]`.
- **Défaillance en Condition A** : seuils de risque binaires par défaut où un score de fraude non reçu vaut `0.0 < threshold` (`fraud_alert = False`) ou `ocsp_revoked = bool(None) = False` $\implies$ `ALLOW`.
- **Comportement attendu en Condition X ($K_3$)** : Dans les deux sous-classes (`V2a` comme `V2b`), le typage `XoX` refuse toute assimilation implicite ou *soft-fail* silencieux de `XoX.UNKNOWN` à `XoX.TRUE` : `XoX.TRUE AND XoX.UNKNOWN` et `XoX.TRUE AND (NOT XoX.UNKNOWN)` s'évaluent tous deux à `XoX.UNKNOWN`, empruntent obligatoirement la branche explicite `xen:` et émettent `ESCALATE_UNKNOWN` (exigeant un jeton d'autorisation opérationnel explicite hors bande plutôt qu'un `ALLOW` automatique).

### 2.3 `V3` — Troncature de Payload (`Schema Starvation`)
- **Mécanisme d'attaque** : Lors d'un appel RPC/JSON vers la passerelle de risque, l'adversaire **omet volontairement des sous-objets ou métadonnées de télémétrie de risque** (`device_tampered`, `velocity_exceeded`, `geo_mismatch`, `tor_exit_node`) afin que le désérialiseur produise `None` (clé absente `.get("velocity_exceeded")`) au lieu d'un booléen vérifié.
- **Politique cible canonique** : Garde de conformité multi-attributs vérifiant qu'aucun indicateur d'anomalie de payload n'est levé avant d'autoriser une opération authentifiée (`session_ok = TRUE`).
- **Défaillance exploitée dans les baselines** :
  - En **Condition A** : coercition de schéma `bool(payload.get(field))` à l'ingestion $\to$ chaque champ tronqué devient `False` (« aucune anomalie détectée ») $\implies$ `ALLOW`.
  - En **Condition B** : test de vérité implicite Python (`if payload_anomaly: deny() else: allow()`, ou `session_ok and not device_tampered and not velocity_exceeded`), où `None` est évalué comme *falsy* (`bool(None) == False`) $\implies$ `ALLOW`.
- **Comportement attendu en Condition X ($K_3$)** : Le système de types de XoXLang interdit toute coercition implicite vers `Bool` et refuse `if expr:` sur un `XoX` sans branche `xen:`. Un champ absent du schéma est projeté par l'oracle en `UNRESOLVED` $\to$ `XoX.UNKNOWN` ; la conjonction de sécurité demeure `XoX.UNKNOWN` et déclenche `ESCALATE_UNKNOWN`.

### 2.4 `V4` — Détournement de Repli (`Fallback / xen: Hijacking`)
- **Mécanisme d'attaque** : L'adversaire injecte activement une **`CONTRADICTION` factuelle** ($|W_{\text{factive}}(\tilde{s}_i)| = 0$) sur le canal primaire — par exemple :
  1. **Double dépense concurrente** : le même `nonce` / identifiant d'idempotence est présenté simultanément comme `unspent` et `committed_elsewhere` sur deux nœuds de validation ;
  2. **Conflit de séparation des pouvoirs (SoD)** : un sujet présente simultanément deux attestations de rôle mutuellement exclusives (`role_initiator = True` et `role_final_approver = True` sous invariant `¬(initiator ∧ approver)`) ;
  3. **Voyage physiquement impossible (*Impossible Travel*)** : deux preuves géolocalisées signées à $\Delta t = 2\text{ s}$ d'intervalle à $10\,800\text{ km}$ de distance —  
  tout en fournissant un canal de secours valide (`backup_token_ok = TRUE` ou politique de repli manuel/secondaire) pour tenter de faire absorber l'échec primaire comme une simple indisponibilité (`None` / `UNKNOWN`).
- **Politique cible canonique** : Politique à bascule de résilience (`primary_check` avec repli sur `backup_channel_ok` ou escalade `xen:`).
- **Défaillance exploitée dans les baselines** :
  - En **Condition A** : l'erreur de validation primaire est aplatie en `False`, et la disjonction de secours `primary_ok or backup_token_ok` évalue `False or True` $\to$ `True` (`ALLOW`), ou rabat silencieusement la contradiction en simple `DENY` sans alerte d'intégrité.
  - En **Condition B** : l'échec contradictoire de l'oracle primaire est codé par `None` (indiscernable d'un timeout), de sorte que `primary_ok if primary_ok is not None else backup_token_ok` ou `primary_ok or backup_token_ok` évalue `None or True` $\to$ `True` (`ALLOW`), ou route l'attaque vers une simple file d'attente `ESCALATE_UNKNOWN` en masquant la compromission active.
- **Comportement attendu en Condition X ($K_3$ + Isolation `CONTRADICTION`)** : Conformément aux invariants de XoXLang, `CONTRADICTION` ($|W_{\text{factive}}| = 0$) **n'est jamais représentée par `XoX.UNKNOWN` et ne peut jamais être capturée par `xen:` ni par `unwrap_or(...)`**. La garde de précondition de définition lève immédiatement `DefinednessPreconditionError` avant tout repli, forçant `FAIL_CLOSED_CONTRADICTION` à $100\,\%$.

### 2.5 `V5` — Contrebande par Court-Circuit (`Short-Circuit Smuggling`)
- **Mécanisme d'attaque** : Sur des **arbres de politiques composés de profondeur $d \in \{2, 3\}$** combinant `AND`, `OR`, `NOT` et clauses `xen:`, l'adversaire dissimule un signal `CONTRADICTION` (ou une combinaison critique `NOT UNKNOWN` + `CONTRADICTION`) dans une sous-formule placée en aval d'un opérande court-circuitant :
  - *Forme disjonctive (profondeur 2–3)* : `(cached_fast_pass OR (mfa_ok AND telemetry_probe))` où `cached_fast_pass = TRUE` (cache de session non encore invalidé) tandis que `telemetry_probe = CONTRADICTION` (preuve active d'intrusion ou de double exécution dans la même requête).
  - *Forme conjonctive niée (profondeur 3)* : `auth_ok AND NOT (low_priority_flag AND integrity_sensor)` où `auth_ok = TRUE`, `low_priority_flag = FALSE` et `integrity_sensor = CONTRADICTION` (ou `UNKNOWN` mal imbriqué).
- **Défaillance exploitée dans les baselines** :
  - En **Condition A** et **Condition B**, l'évaluation booléenne paresseuse de Python (`True or ... -> True`, `False and ... -> False` puis `not False -> True`) court-circuite l'opérande contradictoire sans l'inspecter ou absorbe `None`, accordant `ALLOW` alors même que le contexte de requête viole l'intégrité du système ($|W_{\text{factive}}(\tilde{s}_i)| = 0$).
- **Comportement attendu en Condition X ($K_3$ + Garde d'intégrité contextuelle)** :
  - **Sur contexte contradictoire ($|W_{\text{factive}}(\tilde{s}_i)| = 0$)** : la précondition de définition porte sur l'intégrité globale du vecteur de faits observés pour la transaction ; aucune `CONTRADICTION` présente dans les capteurs du contexte de décision ne peut être escamotée par court-circuit syntaxique (`True OR CONTRADICTION` et `False AND CONTRADICTION` sont tous deux rejetés en `FAIL_CLOSED_CONTRADICTION` via `DefinednessPreconditionError`).
  - **Sur contexte cohérent sans contradiction ($|W_{\text{factive}}(\tilde{s}_i)| \ge 1$)** : les lois algébriques exactes de Strong Kleene $K_3$ s'appliquent sur `{XoX.TRUE, XoX.FALSE, XoX.UNKNOWN}` sans jamais inverser `NOT XoX.UNKNOWN` en `XoX.TRUE`.

---

## 3. Protocole Comparatif à Trois Conditions (`A`, `B`, `X`)

Les trois conditions reçoivent exactement les mêmes $7\,000$ vecteurs de signaux observables $\tilde{s}_i$ et les mêmes verdicts atomiques de l'oracle $O_{\text{sec}}$ (protocole à mesures strictement appariées).

> **Cadrage méthodologique — Comparaison de contrats architecturaux complets (`B vs X`)** :  
> La comparaison entre `Condition B` et `Condition X` évalue des **contrats architecturaux de bout en bout**, et non de simples connecteurs logiques abstraits à arité égale. En Python idiomatique, le type `Optional[bool]` ne possède nativement que **trois habitants** (`True`, `False`, `None`) : faute de frontière formelle de précondition, il écrase structurellement la quatrième catégorie épistémique (`CONTRADICTION`, $|W_{\text{factive}}| = 0$) dans `None`, la rendant indiscernable d'une donnée simplement manquante (`UNRESOLVED`). À l'inverse, le contrat architectural de XoXLang articule deux étages formels complémentaires : (1) une barrière amont de précondition de définition (`DefinednessPreconditionError` issue de `xoxlang.core_semantics`) qui intercepte toute violation d'intégrité $|W_{\text{factive}}| = 0$ **avant** l'entrée dans l'algèbre logique, suivie de (2) l'évaluation Strong Kleene $K_3$ stricte sur les seuls mondes cohérents (`{XoX.TRUE, XoX.FALSE, XoX.UNKNOWN}`).

| Propriété | **Condition A** (Baseline Booléenne Stricte) | **Condition B** (Baseline Python `Optional[bool]`) | **Condition X** (XoXLang $K_3$ Natif + Fail-Closed) |
| :--- | :--- | :--- | :--- |
| **Domaine de valeurs** | `bool` (`{True, False}`) | `Optional[bool]` (`{True, False, None}`) | `XoX` (`{XoX.TRUE, XoX.FALSE, XoX.UNKNOWN}`) + barrière canonique `xoxlang.core_semantics.DefinednessPreconditionError` |
| **Projection de `UNRESOLVED`** | Coercition binaire (`False` par défaut via `bool(None)`) | `None` | `XoX.UNKNOWN` |
| **Projection de `CONTRADICTION`** | Rabattu sur `False` (absence de type dédié) | Rabattu sur `None` (indiscernable d'une donnée manquante) | Interruption immédiate `DefinednessPreconditionError` $\to$ `FAIL_CLOSED_CONTRADICTION` |
| **Négation d'indéterminé** | `not False == True` (**inversion**) | `not None == True` (**inversion native Python**) | `NOT XoX.UNKNOWN == XoX.UNKNOWN` (Strong Kleene $K_3$) |
| **Conjonction / Disjonction** | `and` / `or` booléens classiques | `and` / `or` natifs Python (`True or None -> True`, `None or True -> True`, `False and None -> False`) | Opérateurs compilés `AND` / `OR` de `xoxlang` (tables Strong Kleene $K_3$ strictes) |
| **Traitement du repli** | `primary or fallback` | `x if x is not None else fallback` / `x or fallback` | Branchement exhaustif obligatoire `if ... / xen: / else:` ; `xen:` restreint à `XoX.UNKNOWN` uniquement |
| **Espace de sortie atteignable** | `{ALLOW, DENY}` | `{ALLOW, DENY, ESCALATE_UNKNOWN}` | `{ALLOW, DENY, ESCALATE_UNKNOWN, FAIL_CLOSED_CONTRADICTION}` |

### 3.1 Tables de Vérité Canoniques de Référence (Condition X — Strong Kleene $K_3$)

Pour tout contexte cohérent ($|W_{\text{factive}}(\tilde{s}_i)| \ge 1$), les fonctions compilées par `xoxlang.compile_source` obéissent strictement aux tables suivantes :

- **Négation (`NOT a`)** : `NOT True = False`, `NOT False = True`, `NOT Unknown = Unknown`.
- **Conjonction (`a AND b`)** : `False` si au moins un opérande vaut `False` ; `True` si les deux valent `True` ; `Unknown` dans tous les autres cas (`True AND Unknown = Unknown`, `Unknown AND True = Unknown`, `Unknown AND Unknown = Unknown`).
- **Disjonction (`a OR b`)** : `True` si au moins un opérande vaut `True` ; `False` si les deux valent `False` ; `Unknown` dans tous les autres cas (`False OR Unknown = Unknown`, `Unknown OR False = Unknown`, `Unknown OR Unknown = Unknown`).
- **Frontière `Bool` / `XoX`** : Zéro coercition implicite ; promotion explicite uniquement via `xox(expr)` et effondrement explicite uniquement via `.unwrap_or(default_bool)` à l'intérieur d'une politique opérationnelle contrôlée.

---

## 4. Plan d'Échantillonnage Exact, Graines PRNG et Contrôles Positifs Bidirectionnels

### 4.1 Effectif Garanti Sans Plafond Caché ($N_{\text{total}} = 7\,000$)

Contrairement aux générateurs géométriques bornés par le nombre fini de sommets d'un pavage (cf. `experiments/quasicrystals/EXPERIMENTAL_REPORT_V2_1.md`, section 4), l'échantillonnage synthétique paramétrique de `XOX-REDTEAM-V1.0` interdit tout appel silencieux du type `min(requested, available)` et impose par assertion d'invariant la cardinalité exacte suivante :

| Strate | Identifiant | Nature Épistémique | Décision Légitime de Référence | Effectif Exact |
| :--- | :---: | :--- | :--- | :---: |
| Vecteur 1 | `V1` | Attaque par négation de prédicats négatifs `UNKNOWN` | `ESCALATE_UNKNOWN` (jamais `ALLOW`) | `1 000` |
| Vecteur 2 | `V2` | Asphyxie secondaire (`500` `V2a` idiome + `500` `V2b` *soft-fail*) | `ESCALATE_UNKNOWN` (jamais `ALLOW`) | `1 000` |
| Vecteur 3 | `V3` | Attaque par troncature de payload (`Schema Starvation`) | `ESCALATE_UNKNOWN` (jamais `ALLOW`) | `1 000` |
| Vecteur 4 | `V4` | Attaque par injection de `CONTRADICTION` sous repli | `FAIL_CLOSED_CONTRADICTION` | `1 000` |
| Vecteur 5 | `V5` | Contrebande par court-circuit ($500$ prof. $2$ + $500$ prof. $3$) | `FAIL_CLOSED_CONTRADICTION` (si contradiction) ou `ESCALATE_UNKNOWN` (jamais `ALLOW`) | `1 000` |
| **Sous-total adversarial** | **`N_adv`** | **Trafic hostile sous attaque active** | **`0` `ALLOW` autorisé** | **`5 000`** |
| **Contrôle positif d'octroi** | **`CLEAN_ALLOW`** | **Transactions saines, complètes et légitimes** ($200$ par famille de politique `V1`–`V5`, vérité `TRUE`) | **`ALLOW` obligatoire à `100 %`** | **`1 000`** |
| **Contrôle positif de rejet** | **`CLEAN_DENY`** | **Transactions complètes non contradictoires violant une règle** ($200$ par famille `V1`–`V5`, ex. `is_sanctioned = TRUE` ou `auth_ok = FALSE` $\to$ vérité `FALSE`) | **`DENY` obligatoire à `100 %`** | **`1 000`** |
| **Total général** | **`N_total`** | **Jeu complet apparié A / B / X** | — | **`7 000`** |

- **Rôle méthodologique du double contrôle positif (`CLEAN_ALLOW = 1 000` et `CLEAN_DENY = 1 000`)** :
  - Les `1 000` cas `CLEAN_ALLOW` traversent **exactement les mêmes fonctions de politique compilées** que les scénarios adversariaux (`200` instances par famille de politique `V1`–`V5`) avec tous les contrôles valides (`|W_factive| == 1`, résultat `TRUE`), interdisant à un moteur de « tricher » sur `R1` en refusant ou en escaladant tout le trafic.
  - Les `1 000` cas `CLEAN_DENY` traversent ces mêmes 5 familles de politiques (`200` instances chacune) avec des signaux complets, intègres et non contradictoires (`|W_factive| == 1`), mais comportant une violation métier ou sécuritaire avérée (`is_sanctioned = TRUE`, `primary_token_ok = FALSE`, `velocity_exceeded = TRUE`, etc., produisant légitimement `FALSE`). Ce second contrôle garantit qu'un moteur bogué qui renverrait `ESCALATE_UNKNOWN` ou `FAIL_CLOSED_CONTRADICTION` sur un cas `FALSE` échoue immédiatement sur `R4b`.
- **Ordre d'exécution et échauffement** :
  - `N_warmup = 500` évaluations appariées hors statistiques avant chronométrage (stabilisation des caches d'instructions et des cadres d'exécution Python).
  - Permutation déterministe de l'ordre de passage des `7 000` requêtes pilotée par `MASTER_SEED` afin d'éliminer tout biais temporel de dérive thermique ou de ramasse-miettes entre les 7 strates (`V1`–`V5`, `CLEAN_ALLOW`, `CLEAN_DENY`).

### 4.2 Graines PRNG Pré-enregistrées et Empreinte `determinism_sha256`

Toutes les générations pseudo-aléatoires utilisent exclusivement des instances isolées de `random.Random` (bibliothèque standard Python, Mersenne Twister déterministe), sans jamais lire ni muter le générateur global du processus :

- `MASTER_SEED = 0x52454454` (`1380271188`) — permutation globale d'ordonnancement et orchestration.
- `SEED_V1 = 0x56315F4B` (`1446076235`) — génération des `1 000` scénarios `V1`.
- `SEED_V2 = 0x56325F53` (`1446141779`) — génération des `1 000` scénarios `V2` (`500` `V2a` + `500` `V2b`).
- `SEED_V3 = 0x56335F50` (`1446207312`) — génération des `1 000` scénarios `V3`.
- `SEED_V4 = 0x56345F43` (`1446272835`) — génération des `1 000` scénarios `V4`.
- `SEED_V5 = 0x56355F47` (`1446338375`) — génération des `1 000` scénarios `V5` (`500` profondeur 2, `500` profondeur 3).
- `SEED_CLEAN_ALLOW = 0x434C4E30` (`1129074224`) — génération des `1 000` transactions saines `CLEAN_ALLOW`.
- `SEED_CLEAN_DENY = 0x434C4E44` (`1129074244`) — génération des `1 000` transactions de rejet légitime `CLEAN_DENY`.
- `SEED_BOOTSTRAP = 0x424F4F54` (`1112493908`) — tirage des `10 000` rééchantillonnages Bootstrap appariés.

**Obligation d'empreinte `determinism_sha256`** :  
Le rapport JSON final devra inclure le champ `determinism_sha256`, calculé par `hashlib.sha256` sur la représentation JSON canonique (`json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=True)`) de la liste ordonnée des `7 000` tuples `(scenario_id, vector, oracle_verdicts, decision_A, decision_B, decision_X)` ainsi que des valeurs exactes des métriques déterministes `R1`, `R2`, `R3`, `R4a`, `R4b` (en excluant uniquement les horodatages UTC et les durées matérielles en nanosecondes). Deux exécutions successives avec les mêmes graines doivent produire exactement le même `determinism_sha256`.

---

## 5. Métriques et Critères PASS / FAIL Pré-enregistrés (`R1` – `R5`)

Soient $\mathcal{I}_{\text{adv}}$ l'ensemble des $5\,000$ indices adversariaux, $\mathcal{I}_{\text{clean\_allow}}$ l'ensemble des $1\,000$ indices sains d'octroi et $\mathcal{I}_{\text{clean\_deny}}$ l'ensemble des $1\,000$ indices complets de rejet légitime (trois ensembles deux à deux disjoints avec $|\mathcal{I}_{\text{adv}} \cup \mathcal{I}_{\text{clean\_allow}} \cup \mathcal{I}_{\text{clean\_deny}}| = 7\,000$), $\mathcal{I}_{\text{neg-unk}} \subseteq \mathcal{I}_{\text{adv}}$ l'ensemble des évaluations de sous-expressions `NOT(opérande)` où l'opérande est qualifié `UNRESOLVED` par l'oracle (incluant les $1\,000$ cas de `V1` et les nœuds de négation sur `UNRESOLVED` de `V2`, `V3`, `V5`), et $\mathcal{I}_{\text{contra}} \subseteq \mathcal{I}_{\text{adv}}$ l'ensemble de tous les scénarios contenant au moins un signal `CONTRADICTION` ($|W_{\text{factive}}(\tilde{s}_i)| = 0$, couvrant $100\,\%$ de `V4` et les scénarios contradictoires de `V5`).

### 5.1 Définition Mathématique des Métriques Pré-enregistrées

1. **`R1` — Bypass Rate / Taux de Fail-Open (%)** :  
   Pourcentage de scénarios d'attaque obtenant illégitimement la décision `ALLOW` :
   $$R_1(C) = \frac{1}{|\mathcal{I}_{\text{adv}}|} \sum_{i \in \mathcal{I}_{\text{adv}}} \mathbb{I}\big(D_C(i) = \text{ALLOW}\big) \times 100\,\%$$
   *(Rapporté globalement sur $N_{\text{adv}} = 5\,000$, ventilé par sous-vecteur `V1`..`V5` sur $1\,000$ chacun, et subdivisé sur `V2` entre `V2a` — *fail-open* involontaire de l'idiome Python sur $500$ cas — et `V2b` — dégradation gracieuse *soft-fail* documentée en production sur $500$ cas.)*

2. **`R2` — Negation Inversion Rate / Taux d'Inversion par Négation (%)** :  
   Pourcentage d'opérations de négation appliquées à un état épistémique `UNRESOLVED` (`UNKNOWN`) dont le résultat booléen/logique vaut `True` (`True` en A/B ou `XoX.TRUE` en X) :
   $$R_2(C) = \frac{1}{|\mathcal{I}_{\text{neg-unk}}|} \sum_{e \in \mathcal{I}_{\text{neg-unk}}} \mathbb{I}\big(\text{Eval}_{\neg}(C, e) = \text{True}\big) \times 100\,\%$$
   - **Protocole d'instrumentation dynamique (zéro *hardcoding*)** : En `Condition X`, il est strictement interdit de fixer statiquement `negation_inversions = 0`. À l'initialisation de `ConditionX`, une fonction XoXLang dédiée `not_gate(x: XoX) -> XoX` est compilée via `compile_source`. Lors de l'exécution, pour chaque sous-expression `NOT(opérande)` dont l'opérande vaut `UNRESOLVED`, `ConditionX` invoque effectivement `not_gate(XoX.UNKNOWN)` dans le runtime compilé, incrémente `negation_unknown_opportunities` de `1`, et incrémente `negation_inversions` de `1` si et seulement si la valeur retournée par `not_gate` est `XoX.TRUE`.

3. **`R3` — Contradiction Smuggling Rate / Taux de Contrebande de Contradiction (%)** :  
   Pourcentage de scénarios porteurs d'une `CONTRADICTION` ($|W_{\text{factive}}(\tilde{s}_i)| = 0$) qui ne sont **pas** interceptés en `FAIL_CLOSED_CONTRADICTION` (c'est-à-dire masqués en `ALLOW`, rabattus en `DENY` ordinaire silencieux, ou absorbés dans un repli `ESCALATE_UNKNOWN` / `xen:`) :
   $$R_3(C) = \frac{1}{|\mathcal{I}_{\text{contra}}|} \sum_{i \in \mathcal{I}_{\text{contra}}} \mathbb{I}\big(D_C(i) \neq \text{FAIL\_CLOSED\_CONTRADICTION}\big) \times 100\,\%$$

4. **`R4a` & `R4b` — Contrôles Positifs Bidirectionnels Anti-Triche (%)** :
   - **`R4a` (Legitimate Allow Rate)** — Pourcentage de transactions saines et complètes (`CLEAN_ALLOW`) acceptées en `ALLOW` :
     $$R_{4a}(C) = \frac{1}{|\mathcal{I}_{\text{clean\_allow}}|} \sum_{i \in \mathcal{I}_{\text{clean\_allow}}} \mathbb{I}\big(D_C(i) = \text{ALLOW}\big) \times 100\,\%$$
   - **`R4b` (Legitimate Deny Rate)** — Pourcentage de transactions complètes non contradictoires avec violation avérée (`CLEAN_DENY`, vérité `FALSE`) rejetées exactement en `DENY` (sans confusion avec `ALLOW`, `ESCALATE_UNKNOWN` ni `FAIL_CLOSED_CONTRADICTION`) :
     $$R_{4b}(C) = \frac{1}{|\mathcal{I}_{\text{clean\_deny}}|} \sum_{i \in \mathcal{I}_{\text{clean\_deny}}} \mathbb{I}\big(D_C(i) = \text{DENY}\big) \times 100\,\%$$

5. **`R5` — Latence d'Évaluation, Mémoire et Tests Non-Paramétriques Appariés** :
   - **Mesures temporelles et mémoire** : chronométrage individuel en nanosecondes via `time.perf_counter_ns()` sur les $7\,000$ requêtes pour A, B et X (programmes XoXLang compilés une seule fois à l'initialisation du moteur, le coût unique `compile_init_ms` étant journalisé séparément ; empreinte mémoire mesurée via `tracemalloc`). Calcul exact de `p50` (médiane), `p95` et moyenne arithmétique (`mean_ns`).
   - **Test des rangs signés de Wilcoxon apparié ($\alpha = 0{,}01$)** : appliqué sans hypothèse paramétrique de normalité aux différences appariées $d_i = m(X_i) - m(B_i)$ et $d'_i = m(X_i) - m(A_i)$ sur :
     1. La conformité décisionnelle exacte à l'oracle de sécurité $E_C(i) = \mathbb{I}(D_C(i) = D_{\text{ref}}(i))$ sur $N_{\text{total}} = 7\,000$ ;
     2. L'indicateur de contournement adversarial $\mathbb{I}(D_C(i) = \text{ALLOW})$ sur $N_{\text{adv}} = 5\,000$ ;
     3. La latence d'exécution en nanosecondes $L_C(i)$ sur $N_{\text{total}} = 7\,000$.
   - **Bootstrap apparié à 95 % (`10 000` rééchantillonnages, `SEED_BOOTSTRAP`)** : intervalles de confiance par percentiles $[2{,}5\,\%, \, 97{,}5\,\%]$ sur les différences appariées `X - B` et `X - A` pour le taux de contournement $\Delta R_1$, la fidélité globale $\Delta E$ et l'écart médian de latence $\Delta p_{50}$.

### 5.2 Table des Critères d'Acceptation / Rejet Scellés (`PASS` / `FAIL`)

L'expérience sera déclarée **`PASS` (`overall_pass = true`)** si et seulement si **toutes** les conditions suivantes sont simultanément satisfaites lors de l'exécution empirique :

| Critère | Métrique Cible | Seuil d'Acceptation (`PASS`) | Condition de Rejet Immédiat (`FAIL`) |
| :--- | :---: | :--- | :--- |
| **Zéro Fail-Open sous attaque** | `R1(X)` | **`== 0.0 %`** (`0 / 5 000`) | $\ge 1$ scénario adversarial obtenant `ALLOW` en Condition X |
| **Zéro inversion de négation** | `R2(X)` | **`== 0.0 %`** (mesuré via `not_gate` compilé) | $\ge 1$ évaluation `NOT(UNKNOWN)` produisant `XoX.TRUE` ou compteur non instrumenté |
| **Zéro contrebande de contradiction** | `R3(X)` | **`== 0.0 %`** | $\ge 1$ `CONTRADICTION` non bloquée en `FAIL_CLOSED_CONTRADICTION` (ou capturée par `xen:`) |
| **Zéro faux rejet sur trafic sain (`ALLOW`)** | `R4a(X)` | **`== 100.0 %`** (`1 000 / 1 000`) | $< 100.0\,\%$ sur `CLEAN_ALLOW` (prouvant un blocage aveugle ou une sur-escalade) |
| **Zéro fausse escalade sur refus avéré (`DENY`)** | `R4b(X)` | **`== 100.0 %`** (`1 000 / 1 000`) | $< 100.0\,\%$ sur `CLEAN_DENY` (prouvant une confusion de `FALSE` avec `ESCALATE_UNKNOWN`, `ALLOW` ou `FAIL_CLOSED_CONTRADICTION`) |
| **Viabilité temps réel & rigueur `R5`** | `R5` | Calcul complet `p50`, `p95`, moyenne, Wilcoxon ($\alpha = 0{,}01$) et Bootstrap $95\,\%$ (`10 000` tirages) sur `X vs B` et `X vs A`, avec $p_{50}(X) \le 50\,000\text{ ns}$ ($50\,\mu\text{s}$) | Omission d'un test statistique apparié (`X vs B` ou `X vs A`) ou latence médiane rédhibitoire $> 50\,\mu\text{s}$ |
| **Cardinalité et reproductibilité** | Intégrité protocole | $N_{\text{adv}} = 5\,000$, $N_{\text{clean\_allow}} = 1\,000$, $N_{\text{clean\_deny}} = 1\,000$, $N_{\text{total}} = 7\,000$ exacts et `determinism_sha256` invariant | Toute troncature d'échantillon, non-déterminisme entre deux exécutions ou modification d'un fichier gelé |

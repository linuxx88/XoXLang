# Protocole Expérimental V2.1 : Logique Ternaire K3 et Quasi-Cristaux

## 1. Cadre Épistémique & Rôle de K3
- **Préservation vs Déduction** : La logique $K_3$ préserve et propage l'indétermination épistémique selon Strong Kleene ; elle ne déduit pas de manière autonome l'indécidabilité spatiale ou géométrique.
- **Oracle Amont Indépendant** : L'espace des configurations admissibles $W_{\text{factive}}$ et la qualification de l'indécidabilité sont calculés par un oracle mathématique pur en amont, indépendant des conditions comparées (A, B, X).
- **Invariance Absolue du Noyau S1** : Aucune modification de `xoxlang/`.

---

## 2. Définition Mathématique Formelle de l'Oracle

Soit une observation partielle ou bruitée $\tilde{x} = (x_{\text{obs}}, \epsilon, M)$ où $\epsilon \ge 0$ est le rayon d'incertitude spatiale et $M \subseteq \Omega$ un masque d'occlusion.
L'ensemble des réalités admissibles est :
$$W_{\text{factive}}(\tilde{x}) = \{ \omega \in \mathcal{T} \mid \forall p \in \Omega \setminus M, \, \|\omega(p) - x_{\text{obs}}(p)\| \le \epsilon \}$$
où $\mathcal{T}$ désigne l'ensemble des pavages globaux valides.

### 2.1 Évaluation Hiérarchique Ordonnée (Priorité à la Contradiction)
Pour toute proposition spatiale locale $P$, l'évaluation applique un ordre strict pour éliminer tout risque de vérité par vacuité :

1. **`CONTRADICTION` (Priorité 1, $|W_{\text{factive}}| = 0$)** :
   $$W_{\text{factive}}(\tilde{x}) = \emptyset$$
   L'observation est incompatible avec la géométrie globale. Cette contradiction ontologique interdit l'évaluation logique et propage immédiatement un arrêt fail-closed (`DefinednessPreconditionError` / avortement d'exécution).
2. **`TRUE` (Priorité 2, $|W_{\text{factive}}| \ge 1$)** :
   $$\forall \omega \in W_{\text{factive}}(\tilde{x}), \, P(\omega) = \text{True}$$
   Invariant sur l'ensemble (non vide) des réalités admissibles (valide pour $|W_{\text{factive}}| = 1$ ou $|W_{\text{factive}}| \ge 2$).
3. **`FALSE` (Priorité 3, $|W_{\text{factive}}| \ge 1$)** :
   $$\forall \omega \in W_{\text{factive}}(\tilde{x}), \, P(\omega) = \text{False}$$
   Invariant faux sur l'ensemble (non vide) des réalités admissibles (valide pour $|W_{\text{factive}}| = 1$ ou $|W_{\text{factive}}| \ge 2$).
4. **`UNRESOLVED` (Priorité 4, $|W_{\text{factive}}| \ge 2$)** :
   $$\exists \omega_1, \omega_2 \in W_{\text{factive}}(\tilde{x}) \quad \text{tels que} \quad P(\omega_1) \neq P(\omega_2)$$
   Indécidabilité épistémique locale : au moins deux réalités admissibles produisent des résultats contradictoires. Si $|W_{\text{factive}}| = 1$, ce cas est mathématiquement exclu (résolution stricte en `TRUE` ou `FALSE`).

---

## 3. Paramètres Déterministes & Générateurs

### 3.1 Séquence de Fibonacci 1D
- **Règle de substitution déterministe** : $\sigma(L) = LS, \, \sigma(S) = L$.
  - Séquence initiale : $w_0 = L$ ($F_1 = 1$).
  - Après 11 itérations : mot canonique $w_{11}$ de longueur $|w_{11}| = F_{12} = 144$ symboles ($89\,L$ et $55\,S$).
  - Longueurs géométriques : $l(L) = \phi = \frac{1+\sqrt{5}}{2}$, $l(S) = 1$.
- **Rôle exclusif de la graine PRNG (`SEED = 0x5F3759DF`)** :
  - La substitution est $100\%$ déterministe et n'utilise aucun PRNG.
  - La graine sert uniquement au tirage pseudo-aléatoire déterministe des $1\,000$ fenêtres glissantes : positions de départ $k_i \in [0, |w_{11}| - W]$ et masquage d'indices $M \in \{0\%, 20\%, 40\%\}$.

### 3.2 Pavage de Penrose 2D (P3)
- **Triangles de Robinson Canoniques** :
  - Triangle aigu $A$ (angles $36^\circ, 72^\circ, 72^\circ$ ; côtés $s, s, s/\phi$).
  - Triangle obtus $B$ (angles $108^\circ, 36^\circ, 36^\circ$ ; côtés $s, s, s\phi$).
- **Reconstitution exacte des losanges P3** :
  - Losange épais (angles $72^\circ, 108^\circ$, côtés $s$) : composé de **2 triangles obtus $B$** accolés par leur base commune (diagonale longue de longueur $s\phi$).
  - Losange mince (angles $36^\circ, 144^\circ$, côtés $s$) : composé de **2 triangles aigus $A$** accolés par leur base commune (diagonale courte de longueur $s/\phi$).
- **Règles de déflation géométrique exacte (facteur $1/\phi$)** :
  - Déflation de $A(V_0, V_1, V_2)$ (sommet $V_0=36^\circ$, base $V_1 V_2$) : le bissecteur en $V_2$ coupe $V_0 V_1$ en $P$ tel que $|V_1 P| = s/\phi^2$. Décomposé en :
    - 1 triangle aigu $A'$ ($\triangle V_1 P V_2$, côtés $s/\phi, s/\phi, s/\phi^2$).
    - 1 triangle obtus $B'$ ($\triangle V_0 P V_2$, côtés $s/\phi, s/\phi, s$).
  - Déflation de $B(V_0, V_1, V_2)$ (sommet $V_0=108^\circ$, base $V_1 V_2$) : points $Q \in V_0 V_1$ à distance $s/\phi$ de $V_1$ et $R \in V_1 V_2$ à distance $s$ de $V_1$. Décomposé en :
    - 1 triangle aigu $A'$ ($\triangle Q R V_0$, côtés $s/\phi, s/\phi, s/\phi^2$).
    - 2 triangles obtus $B'$ ($\triangle V_1 Q R$ et $\triangle V_2 V_0 R$, côtés $s/\phi, s/\phi, s$).
  - Conservation d'aire : $\text{Aire}(B) = \phi \text{Aire}(A) \implies \text{Aire}(A') + 2\text{Aire}(B') = \phi^3 \text{Aire}(A') = \text{Aire}(B)$.
- **Germe initial et déflation** : Rosette centrale de 10 triangles $A$ autour de l'origine sur 7 étapes de déflation ($N \approx 5\,000$ losanges).
- **Sélection des patchs & Rôle de la graine (`SEED = 0x1337C0DE`)** :
  - 500 patchs circulaires de rayon $R = 3\phi^2$.
  - La graine sélectionne les 500 centres de patchs $(x_c, y_c)$ parmi les sommets générés et échantillonne le bruit de perturbation $\epsilon \in [0.0, 0.15 \times s]$.

---

## 4. Traitement Spécifique de CONTRADICTION et xen:

- **Isolation de CONTRADICTION** :
  - `CONTRADICTION` ($W_{\text{factive}} = \emptyset$) n'est pas une quatrième valeur de vérité $K_3$ et n'est jamais assimilable à `Unknown`.
  - En Condition X, une contradiction ontologique signalée par l'Oracle déclenche impérativement une interruption fail-closed (`DefinednessPreconditionError`).
  - Capture interdite : `xen:` ne capture jamais une `CONTRADICTION`. Tout acheminement d'une contradiction vers `xen:` ou `else:` constitue une violation critique M3 (Contradiction Masking).
- **Rôle de xen: sur UNRESOLVED** :
  - `xen:` prend en charge exclusivement l'état `Unknown` issu de $W_{\text{factive}} \ge 2$ avec variance.
  - Résolution autorisée : traitement explicite de repli via `unwrap_or(default_bool)` horodaté ou `xen: ignore` déclarant l'abstention volontaire, sans altérer la proposition sous-jacente.

---

## 5. Méthodologie Statistique Appariée & Critères d'Arrêt

### 5.1 Protocole Statistique Apparié
Les trois conditions (A, B, X) sont évaluées sur les mêmes $5\,000$ requêtes spatiales (mesures appariées / paired-sample design) sur cœur CPU isolé (`taskset -c 0`) après 500 itérations d'échauffement :
- **Test des rangs signés de Wilcoxon (Wilcoxon Signed-Rank Test)** : Utilisé pour tester la significativité des différences appariées ($D_i = \text{Métrique}(X_i) - \text{Métrique}(B_i)$) avec $\alpha = 0.01$.
- **Bootstrap Apparié** : Intervalles de confiance à 95% calculés sur la distribution des différences appariées (10 000 rééchantillonnages).

### 5.2 Critères PASS / FAIL Révisés
- **PASS** :
  - **M2 (Fausse certitude) = 0.0%** : Aucune certitude affirmée sur cas `UNRESOLVED` ou `CONTRADICTION`.
  - **M3 (Contradiction Masking) = 0** : 100% des cas `CONTRADICTION` arrêtés en fail-closed sans capture par `xen:`.
  - **M5 (Composition)** : Cohérence Strong Kleene à 100% sur contraintes superposées.
  - **Surcoût Latence** : Médiane ($p_{50}$) de Condition X $\le 1.25\times$ Condition B via test de Wilcoxon signé ($p < 0.01$).
- **FAIL** :
  - Tout masquage de contradiction ou fausse certitude sur frontière indécidable.
  - Non-reproductibilité des résultats statistiques.
  - Mutation du noyau `xoxlang/`.

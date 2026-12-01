# X-o-X (Xen)

**X-o-X** (pronounced *Xen*) is a domain-specific ternary logic programming language and reference compiler.

In conventional two-valued Boolean logic, uncertainty or uncomputed state is frequently modeled using out-of-band sentinel values like `None` or `Optional[bool]`. This forces ad-hoc null checks, creates implicit truthiness bugs, and obscures logical domain reasoning.

X-o-X elevates uncertainty to a first-class citizen with exactly three mutually exclusive truth states: `True`, `False`, and `Unknown`.

---

## Truth States & Control Flow

X-o-X conditional statements require exhaustive handling of all three truth states using the dedicated `if`, `xen`, and `else` constructs:

| State | Branch Keyword | Semantic Meaning |
| :--- | :--- | :--- |
| `True` | `if` | Definite truth |
| `Unknown` | `xen` | Epistemic uncertainty |
| `False` | `else` | Definite falsity |

### Syntax Example

```python
status: XoX = Unknown

if status:
    action = True
xen:
    ignore
else:
    action = False
```

When no action is required on uncertainty, `xen: ignore` explicitly declares intentional no-action handling for the `Unknown` state.

### Direct vs. Derived Control

- **Direct XoX Control (`if/xen/else`)**: Static tripartite exhaustiveness is enforced at compile time on `XoX` conditions. Omitting `xen` is a compile error.
- **Derived Bool Control (`==`, `unwrap_or`)**: Operations producing `Bool` enter binary control flow. Comparing `if x == True:` explicitly partitions state (merging `False` and `Unknown` into `else`), while `x.unwrap_or(False)` performs explicit policy collapse. XoXLang prevents implicit `Unknown` loss and guarantees exhaustive handling strictly under direct `XoX` control.


---

## Why XoX is Not `Optional[bool]`

1. **Logical Domain Membership**: `Unknown` participates directly in logical operators (`AND`, `OR`, `NOT`) following **Strong Kleene 3-valued logic ($K_3$)**, rather than raising `TypeError` or silently coercing to falsity.
2. **Anti-Truthiness Runtime**: `XoX` values strictly forbid implicit Boolean evaluation (`bool(x)` raises a runtime `TypeError`).
3. **State Identity Equality**: Equality (`==`) evaluates exact state identity (`Unknown == Unknown` evaluates to `Bool True`), returning binary `Bool`.
4. **Exhaustiveness**: Conditionals on `XoX` values enforce explicit coverage of `Unknown` at compile time.

---

## Strong Kleene Logic Summary

Logical operations on `XoX` follow Strong Kleene short-circuit dominance:

- `NOT Unknown` $\rightarrow$ `Unknown`
- `True AND Unknown` $\rightarrow$ `Unknown`, but `False AND Unknown` $\rightarrow$ `False`
- `False OR Unknown` $\rightarrow$ `Unknown`, but `True OR Unknown` $\rightarrow$ `True`

Logical expressions evaluate operands strictly from left to right with dominant short-circuit skipping (§7). Under **Operational Trace Preservation (§7.1)**, mathematical $K_3$ value equivalence does not imply observable equivalence when side effects are involved, and compiler transformations must strictly preserve canonical observable execution traces.

---

## Type Conversion & Resolution

X-o-X maintains strict isolation between `Bool` and `XoX` without implicit coercion.

### Explicit Promotion: `xox(expr)`

Promote a two-valued `Bool` expression explicitly to ternary `XoX`:

```python
is_ready: Bool = True
status: XoX = xox(is_ready)  # Evaluates to XoX True
```

### Explicit Collapse: `expr.unwrap_or(default_bool)`

Collapse a ternary `XoX` value to `Bool` with short-circuiting lazy fallback evaluation (note: X-o-X source uses method syntax `expr.unwrap_or(default_bool)`, not standalone function syntax `unwrap_or(expr, default_bool)`):

```python
status: XoX = Unknown
active: Bool = status.unwrap_or(False)  # Evaluates fallback only when status is Unknown
```

In the Language Core, `unwrap_or(default_bool)` is a pure, policy-neutral language primitive: if `status` is `True` or `False`, it returns the corresponding `Bool` value without evaluating the fallback; if `status` is `Unknown`, it lazily evaluates `default_bool` exactly once.

### Companion Models & Governance Extensions

Beyond the minimal Language Core, XoXLang provides:
- **Epistemic Model S1** (`xoxlang.core_semantics`, `xoxlang.identity`): Official companion model for atomic fact identity, factive trajectories ($W_{\text{factive}}$), definedness preconditions, inconsistency detection (`INCONSISTENT`), and causal provenance tracking ($\Pi$).
- **SAFE Layer O0** (`experimental/safe/`): Experimental operational decision-authority governance and resolution capability envelopes.

For formal language specifications, refer to [XOX_SPEC.md](XOX_SPEC.md). For factive semantics, refer to [docs/core_semantics.md](docs/core_semantics.md).

---

## Installation & Python API

X-o-X requires **Python >= 3.10**. Install locally from source:

```bash
git clone https://github.com/linuxx88/XoXLang.git
cd XoXLang
pip install .
```

### Compiler Usage

The compiler transpiles X-o-X source to standard Python via the `xoxlang` package:

```python
from xoxlang import compile_source

source_code = """
flag: XoX = Unknown
if flag:
    result = True
xen:
    ignore
else:
    result = False
"""

python_code = compile_source(source_code)
print(python_code)
```

---

## Testing

Run the complete core test suite (588 tests):

```bash
python3 -m unittest discover -s tests
```

Run the V2.1 quasicrystals experimental test suite (28 complementary tests):

```bash
python3 -m unittest discover -s experiments/quasicrystals/tests
```

Run the Red Team adversarial $K_3$ security test suite (41 complementary tests):

```bash
python -m unittest discover -s experiments/red_team/tests -t .
```

Total verified test count across the repository: **657 tests** (588 core + 28 quasicrystals + 41 Red Team).

---

## Project Status & Architecture

XoXLang enforces a strict tripartite architectural structure:

- **Language Core S1 (`xoxlang/`) — Status: `DESIGN_FREEZE`**: The minimal executable True/False/Unknown language (Strong Kleene $K_3$, strict Bool/XoX type isolation, mandatory `xen:`, `xox()`, `unwrap_or()`, anti-coercion, deterministic evaluation) is autonomous and frozen.
- **Epistemic Model S1 (`xoxlang.core_semantics`, `xoxlang.identity`) — Status: `ACTIVE`**: The official companion model of fact identity, multi-world definedness, and causal provenance remains actively developed without freezing.
- **SAFE Layer O0 (`experimental/safe/`) — Status: `EXPERIMENTAL`**: Operational decision-authority governance and resolution token validation.
- **Formal Verification & SAFE Layer Proofs (`docs/formal_verification/`)**: Exhaustive mechanical verification with TLA+/TLC of the Alpha-Omega local epistemic capability gate, synchronous purging, and adversarial mutation suite (see [Alpha-Omega Execution Grants](docs/formal_verification/ALPHA_OMEGA_EXECUTION_GRANTS.md)).
- **Research & Validation (V2.1 Quasicrystals)**: Isolated empirical benchmark suite comparing Classic Binary, Structured Sentinels, and Native XoXLang over 1D Fibonacci and 2D Penrose P3 tilings, including $K_3$ composition and fail-closed contradiction isolation (see [Quasicrystals Experiment](experiments/quasicrystals/README.md) and [Experimental Report V2.1](experiments/quasicrystals/EXPERIMENTAL_REPORT_V2_1.md)).
- **Adversarial Red Team Validation (`XOX-REDTEAM-V1.0`)**: Paired 7,000-query active-attacker security campaign comparing strict Boolean (`Condition A`), idiomatic Python `Optional[bool]` (`Condition B`), and Native XoXLang $K_3$ with `DefinednessPreconditionError` (`Condition X`) across attack vectors `V1`–`V5` and bidirectional positive controls (`CLEAN_ALLOW`, `CLEAN_DENY`) (see [Red Team Experiment](experiments/red_team/README.md) and [Experimental Report Red Team V1](experiments/red_team/EXPERIMENTAL_REPORT_RED_TEAM_V1.md)).

---

## Human–AI Collaboration & Attribution

XoXLang is a **human–AI collaborative research project under mechanical verification**, founded and directed by **linuxx88**.

- **linuxx88**: original concept, research direction, hypothesis selection, experimental authorization, and final decisions.
- **ChatGPT (OpenAI)**: research architecture, structured campaign design, adversarial analysis, technical review, and methodological continuity.
- **Gemini through Antigravity (Google)**: TLA+ formalization support, local technical execution, model-checking workflows, and structured experimental reporting.
- **TLA+/TLC**: mechanical state-space exploration and counterexample generation.

These contributions form an iterative hybrid workflow: human direction establishes the questions and decision authority; AI collaborators help formalize, implement, criticize, and test candidate ideas; and mechanical verification checks the resulting finite models without deference to any participant.

This attribution is descriptive and non-normative; it does not alter XoXLang's semantic authorities or governance rules.

### License

Distributed under the [Apache License 2.0](LICENSE).

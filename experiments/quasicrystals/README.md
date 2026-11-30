# Quasicrystals & Strong Kleene $K_3$ Experimental Suite (Protocol V2.1)

Isolated empirical campaign evaluating XoXLang's Strong Kleene $K_3$ logic, `xen:` non-capture semantics, and fail-closed `CONTRADICTION` handling against strict 2-valued (`Condition A`) and `Optional[bool]` (`Condition B`) baselines on 1D Fibonacci and 2D Penrose P3 quasicrystal queries.

## Documents & Artifacts

- [EXPERIMENTAL_REPORT_V2_1.md](EXPERIMENTAL_REPORT_V2_1.md) — Full V2.1 experimental report (epistemological framing, atomic & composite campaigns, statistical tests, and reproducibility).
- [PROTOCOL.md](PROTOCOL.md) — Pre-registered Protocol V2.1 specification.
- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) — Isolated module architecture and interface plan.
- [results.json](results.json) — Atomic campaign output ($N = 4703$ paired queries, `warmup = 500`, `seed = 0`).
- [composite_results.json](composite_results.json) — Composite $K_3$ & `CONTRADICTION` isolation output ($N = 5000$ formulas, `warmup = 200`, `seed = 0`).

## Reproducing from Repository Root

Run the experimental unit test suite (`28` tests):

```bash
python -m unittest discover -s experiments/quasicrystals/tests -v
```

Run a quick dry-run of the atomic campaign:

```bash
python -m experiments.quasicrystals.run_experiment --dry-run
```

Run the full atomic campaign:

```bash
python -m experiments.quasicrystals.run_experiment --warmup 500 --queries 5000 --output experiments/quasicrystals/results.json
```

Run the full composite $K_3$ & `CONTRADICTION` isolation benchmark:

```bash
python -m experiments.quasicrystals.composite_benchmark --queries 5000 --warmup 200 --seed 0 --output experiments/quasicrystals/composite_results.json
```

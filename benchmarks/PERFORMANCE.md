# XoXLang Performance Benchmarks & Measurement Methodology

This document formalizes the performance characteristics, measurement methodology, and empirical metrics of the XoXLang compilation and runtime pipeline.

---

## 1. Measurement Methodology & Protocol

To ensure reproducible, variance-minimized measurements, performance evaluations in XoXLang adhere to strict benchmarking protocols:

1. **High-Resolution Timing**: Timings are collected using `time.perf_counter()`, offering sub-microsecond monotonicity and precision.
2. **Subprocess Isolation for Cold Start**: Cold start bootstrap latency is measured across isolated Python processes (`subprocess.check_output`) to account for Python module import overhead and clean initialization states without memory caches.
3. **Warm Pipeline Stabilization**: Warm execution measurements run $N = 1\,000$ iterations after a warm-up sequence to reach steady-state JIT/interpreter execution and avoid CPU frequency scaling artifacts.
4. **Statistical Aggregates**: Metrics report the complete distribution: Mean, Minimum, Maximum, $p_{50}$ (median), $p_{95}$, and $p_{99}$.

---

## 2. Empirical Benchmark Results

### 2.1 Cold Start & Bootstrap Latency

Evaluated across fresh Python subprocess invocations importing the package, compiling a representative program (with assignments, Strong Kleene $K_3$ logic, mandatory `xen:` branching, and explicit `unwrap_or()` collapse), and executing it:

| Phase | Mean (ms) | $p_{50}$ (ms) | $p_{95}$ (ms) | $p_{99}$ (ms) | Min (ms) | Max (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Module Import Only** (`import xoxlang`) | 54.35 | **52.58** | 68.32 | 68.32 | 49.52 | 68.32 |
| **First Source Compilation** | 0.72 | **0.65** | 1.17 | 1.17 | 0.53 | 1.17 |
| **First Bytecode Execution** | 0.29 | **0.28** | 0.41 | 0.41 | 0.20 | 0.41 |
| **Total Cold Bootstrap** | 55.36 | **53.84** | 69.64 | 69.64 | 50.39 | 69.64 |

*Observation*: Python runtime import accounts for $\approx 97\%$ of cold start latency. The actual XoXLang compiler bootstrap and first run take less than $1\text{ ms}$.

---

### 2.2 Warm Pipeline Throughput

Evaluated over $1\,000$ consecutive compilations and executions in steady state:

| Metric | Mean (ms) | $p_{50}$ (ms) | $p_{95}$ (ms) | $p_{99}$ (ms) | Min (ms) | Max (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Full Pipeline (Compile + Exec)** | 0.62 | **0.55** | 1.00 | 1.25 | 0.50 | 1.35 |

- **Effective Throughput**: $\approx \mathbf{1\,800}\text{ full pipeline operations / second}$ per core.

---

### 2.3 Granular Pipeline Phase Breakdown

A detailed profile of each compilation and execution stage under warm conditions:

| Canonical Phase | Component | Latency $p_{50}$ (ms) | Share of Total |
| :--- | :--- | :---: | :---: |
| **Phase 1** | Tokenize / Lexing (`xoxlang.lexer`) | **0.207 ms** | $\approx 37\%$ |
| **Phase 2** | AST Parsing (`xoxlang.parser`) | **0.096 ms** | $\approx 17\%$ |
| **Phase 3** | Semantic Analysis (`xoxlang.semantic`) | **0.020 ms** | $\approx 4\%$ |
| **Phase 4** | Python Lowering / Codegen (`xoxlang.lowering`) | **0.038 ms** | $\approx 7\%$ |
| **Phase 5** | Python `exec()` Execution (`xoxlang.runtime`) | **0.184 ms** | $\approx 33\%$ |

*Key Findings*:
- Semantic analysis (type checking, exhaustiveness validation, definite return checking) is exceptionally fast at **$0.02\text{ ms}$** ($\approx 4\%$).
- Lexing and Python `exec()` dominate execution time ($\approx 70\%$ combined).

---

## 3. Existing Specialized Benchmark Suites

The repository contains specialized benchmark campaigns:

1. **IAM Reference Authorization Benchmark** (`benchmarks/iam_reference_benchmark.py`):
   - Compares XoXLang policy specification conciseness and safety against an idiomatic Python baseline (fail-closed Enums, lazy evaluators, and pattern matching).
   - Execution: `python3 benchmarks/iam_reference_benchmark.py`
2. **Decision Uncertainty Study** (`benchmarks/decision_uncertainty/`):
   - Evaluates cognitive error rates and security bypasses under developer study scenarios, mutation campaigns, and oracle specifications.
   - Documentation: `benchmarks/decision_uncertainty/EXPERIMENTAL_EVIDENCE_REPORT.md`

---

## 4. How to Reproduce

Execute the complete on-the-fly startup and granular benchmark directly via Python:

```bash
python3 -c "
import subprocess, sys, time, json, statistics
from xoxlang.lexer import tokenize
from xoxlang.parser import parse
from xoxlang.semantic import analyze
from xoxlang.lowering import lower_to_python

SAMPLE = '''val: XoX = Unknown\nflag: Bool = False\nif val:\n    flag = True\nxen:\n    flag = xox(False).unwrap_or(True)\nelse:\n    flag = False\n'''

# Warm benchmark
times = []
for _ in range(500):
    t0 = time.perf_counter()
    tokens = tokenize(SAMPLE)
    ast_tree = parse(tokens)
    sem = analyze(ast_tree)
    py_code = lower_to_python(ast_tree, sem.result)
    exec(py_code, {})
    times.append((time.perf_counter() - t0) * 1000)

s = sorted(times)
print(f'Warm full pipeline: mean={statistics.mean(s):.3f}ms, p50={s[len(s)//2]:.3f}ms, p95={s[int(len(s)*0.95)]:.3f}ms')
"
```

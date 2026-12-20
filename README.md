# Active probing to infer black-box tool contracts

Treat a stateful tool (file handle, login with lockout, bounded stack) as a black box that can only be probed with sequences of calls (reset before each probe). Learn its contract, a Mealy machine of states, inputs and outputs, from those probes. Then test whether **disagreement-driven probing** (query-by-committee) needs fewer probes than **random probing**.

**Complexity:** complex. It combines automata learning (state merging over a prefix tree), active learning and a sandboxed harness, and it is scored by exact equivalence against the hidden machine.

The learner is a blue-fringe state-merging (RPNI-style) algorithm in pure Python. A committee of randomised learners votes on which probe to run next, so probes go where hypotheses disagree. Scoring is by held-out accuracy and exact product-automaton equivalence.

## How to run
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q          # 5 tests
python run_experiments.py    # ~1.5 min, writes results.md and results.png (deterministic)
```
Files: `probe.py` (tools, learner, strategies), `test_probe.py`, `run_experiments.py`.

## Results
150-probe budget, 8 seeds, probe words of length 1 to 12. "Exact" means the learned machine is fully defined and equivalent to the hidden one. Accuracy is the exact-match rate of the output sequence on 300 fixed random held-out words. Fails = seeds that never reached exact.

| tool | strategy | probes to exact (median, fails) | held-out word acc @60 | @150 |
|---|---|---|---|---|
| file_handle | random | >150 (8/8) | 0.80 | 0.98 |
| file_handle | disagree | 70.5 (0/8) | 0.97 | 1.00 |
| login_lockout | random | >150 (8/8) | 0.92 | 0.96 |
| login_lockout | disagree | 90 (1/8) | 0.98 | 1.00 |
| bounded_stack6 | random | >150 (8/8) | 0.95 | 0.99 |
| bounded_stack6 | disagree | >150 (8/8) | 0.98 | 1.00 |

![curves](results.png)

Disagreement probing reached exact identification on file_handle in 8 of 8 seeds (median 70.5 probes) and on login_lockout in 7 of 8 (median 90). Random probing never did within 150 probes on any tool. On held-out accuracy the gap is largest early (file_handle @60: 0.97 vs 0.80). Neither strategy reached exact on bounded_stack6 in 150 probes, though disagreement reaches 1.00 held-out accuracy because deep states are rare in random held-out words.

## Limits
- Hidden machines are small (4 to 7 states, 4 to 6 inputs), deterministic and noise-free, with a free reset.
- The learner is passive state merging, not L*/L#. It never asks for equivalence queries and has no guarantee of exactness.
- Only 8 seeds per cell and no confidence intervals. The committee size (5), pool (300) and batch (3) were not tuned.
- Real tools have data arguments, time and nondeterminism. Inputs here are a fixed abstract alphabet.
- The "exact" test is strict: any unobserved transition counts as failure.

## Ideas to extend
1. Replace the learner with L* or L# (observation table or tree) and compare queries to exactness.
2. Wrap a real sandboxed tool (for example a throwaway SQLite or filesystem session) behind the same `run()` interface.
3. Add noisy or non-deterministic outputs and a repeat-probe strategy, or try an uncertainty score other than distinct-output count.

# Active probing to infer black-box tool contracts

Treat a stateful tool (file handle, login with lockout, bounded stack) as a black box that can only be probed with sequences of calls (reset before each probe). Learn its contract, a Mealy machine of states, inputs and outputs, from those probes. Then test whether **disagreement-driven probing** (query-by-committee) needs fewer probes than **random probing**.

**Complexity:** complex. It combines automata learning (state merging over a prefix tree), active learning and a sandboxed harness, and it is scored by exact equivalence against the hidden machine.

The learner is a blue-fringe state-merging (RPNI-style) algorithm in pure Python. A committee of randomised learners votes on which probe to run next, so probes go where hypotheses disagree. Scoring is by held-out accuracy and exact product-automaton equivalence.

## How to run
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q          # 15 tests
python run_experiments.py    # ~1.5 min, writes results.md and results.png (deterministic)
python run_conformance.py    # ~9 min, writes results_conformance.md and .png (deterministic)
python run_lstar.py          # ~5 min, writes results_lstar.md and .png (deterministic)
```
Files: `probe.py` (tools, learner, strategy registry), `conformance.py` (W-method, mutants), `test_probe.py`, `run_experiments.py`, `run_conformance.py`, `lstar.py` (L*), `test_lstar.py`, `run_lstar.py`.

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

## Conformance probes (W-method)
**What it adds.** `conformance.py` takes a learned Mealy hypothesis and builds a state cover (BFS access words), a transition cover (state cover plus one input) and a characterising set W (partition refinement, one separating word per inequivalent state pair). The W-method suite is `P . A^<=k . W`; `k=1` tolerates one extra hidden state. A third strategy, `conformance`, spends probes on suite words not yet asked once the hypothesis is complete, and falls back to committee disagreement while it is incomplete. Strategies now live in a registry (`STRATEGIES` in `probe.py`). The same module generates the mutation suite: every single flipped output, and every single extra hidden state (clone of a state, reached by one edge, with one flipped output), of the three tools.

**Run.** `python run_conformance.py` (200-probe budget, 8 seeds). Learning targets are one flip mutant and one extra-state mutant per tool, picked with a fixed seed. "First counterexample" is the first probe on which the previous hypothesis was defined and predicted the output wrongly. Tests cover W separating all states, 100% detection of single-output mutants (k=0) and extra-state mutants (k=1), and determinism under a fixed seed.

**Results** (`results_conformance.md`, `results_conformance.png`). Fails = seeds that never reached exact / never found a counterexample.

| hidden machine | strategy | probes to exact (median, fails) | probes to first counterexample (median, never) |
|---|---|---|---|
| file_handle+flip | random | >200 (7/8) | 4.0 (0/8) |
| file_handle+flip | disagree | 61.5 (0/8) | 5.0 (0/8) |
| file_handle+flip | conformance | 66 (3/8) | 5.0 (0/8) |
| file_handle+extra | random | >200 (7/8) | 4.0 (0/8) |
| file_handle+extra | disagree | >200 (5/8) | 5.5 (0/8) |
| file_handle+extra | conformance | >200 (6/8) | 5.5 (0/8) |
| login_lockout+flip | random | >200 (8/8) | 4.5 (0/8) |
| login_lockout+flip | disagree | 75 (1/8) | 4.0 (0/8) |
| login_lockout+flip | conformance | >200 (8/8) | 4.0 (0/8) |
| login_lockout+extra | random | >200 (8/8) | 6.0 (0/8) |
| login_lockout+extra | disagree | 117 (1/8) | 4.5 (0/8) |
| login_lockout+extra | conformance | >200 (5/8) | 4.5 (0/8) |
| bounded_stack6+flip | random | >200 (8/8) | 7.5 (0/8) |
| bounded_stack6+flip | disagree | >200 (8/8) | 7.0 (0/8) |
| bounded_stack6+flip | conformance | >200 (8/8) | 21.0 (0/8) |
| bounded_stack6+extra | random | >200 (8/8) | 6.5 (0/8) |
| bounded_stack6+extra | disagree | >200 (8/8) | 7.0 (0/8) |
| bounded_stack6+extra | conformance | >200 (8/8) | 17.0 (0/8) |

Detection when the correct spec is known (W suite with k=1 built from the spec, run against every single-fault mutant of it):

| tool | single-fault mutants | W-suite words | W-suite detects | probes to detect (mean): W suite | random |
|---|---|---|---|---|---|
| file_handle | 168 | 302 | 168/168 | 123.3 | 50.2 (cap 3000, 0 missed) |
| login_lockout | 150 | 367 | 150/150 | 110.5 | 110.1 (cap 3000, 0 missed) |
| bounded_stack6 | 140 | 586 | 140/140 | 204.9 | 763.6 (cap 3000, 24 missed) |

**Reading it.** The W suite detects 100% of planted single-fault mutants (458/458), a guarantee random words lack (24 stack mutants never found in 3000 random words). But as a learning strategy `conformance` did **not** beat committee disagreement here: committee was best or tied on every machine, and conformance was worse on login_lockout and slower to a first counterexample on the stack. Likely reason: an over-merged early hypothesis is a poor source of suite words, and the suite is ordered shortest first, so it re-probes shallow behaviour. Mean probes-to-detect for the W suite is not better than random on the two small tools, since the suite spends its first probes on short covers. The first-counterexample metric is dominated by the first few probes (almost any early hypothesis is wrong) and barely separates the strategies.

## L* observation-table baseline
**What it adds.** `lstar.py` implements Angluin's L* for Mealy machines from scratch: an observation table (access words S, suffixes E) that is made closed and consistent before every hypothesis, with Rivest-Schapire counterexample handling (binary search for the one suffix that splits a hypothesis state, added to E). Membership queries go through the sandboxed tool with a reset per probe. A shared `Ledger` (a `Tool` proxy) counts probes, symbols and resets for every learner, including the equivalence-query words; a probe also answers its own prefixes, and repeated words are not re-sent. Two equivalence oracles: 300 random words (`lstar`) or the W-method suite with k=1 from `conformance.py` (`lstar_w`). Both are registered in `probe.ACTIVE_LEARNERS`, so `run_strategy(tool, "lstar", budget, seed)` returns the same curve format as the other strategies.

**Run.** `python run_lstar.py` (8 seeds; baselines get a 300-probe budget, L* runs to completion). "Probes to exact" is the probe count when the first exactly equivalent hypothesis appeared; "incl. final certification" adds the equivalence queries that confirm it, which the state-merging learners never pay (they cannot tell they are done). Symbols and resets are medians over seeds that reached exact. Tests (`test_lstar.py`): exact recovery of hand-built machines of 2 to 8 states with the table closed, consistent and with distinct rows after every round, W-oracle recovery of the three tools, ledger totals, determinism under a fixed seed, budget respected.

**Results** (`results_lstar.md`, `results_lstar.png`):

| tool | learner | exact (seeds) | probes to exact (median) | symbols | resets | probes incl. final certification | states |
|---|---|---|---|---|---|---|---|
| file_handle | random | 4/8 | >300 | 1552.5 | 224.5 | - | - |
| file_handle | disagree | 8/8 | 70.5 | 694 | 70.5 | - | - |
| file_handle | lstar | 8/8 | 150 | 438 | 150 | 378.5 | 4.0 |
| file_handle | lstar_w | 8/8 | 150 | 438 | 150 | 402.0 | 4.0 |
| login_lockout | random | 0/8 | >300 | - | - | - | - |
| login_lockout | disagree | 8/8 | 94.5 | 856 | 94.5 | - | - |
| login_lockout | lstar | 8/8 | 157 | 587 | 157 | 375.5 | 5.0 |
| login_lockout | lstar_w | 8/8 | 155 | 537 | 155 | 445.0 | 5.0 |
| bounded_stack6 | random | 0/8 | >300 | - | - | - | - |
| bounded_stack6 | disagree | 0/8 | >300 | - | - | - | - |
| bounded_stack6 | lstar | 0/8 | >3000 | - | - | - | - |
| bounded_stack6 | lstar_w | 8/8 | 372 | 2331 | 372 | 699.0 | 7.0 |

![lstar curves](results_lstar.png)

**Reading it.** On the two small, dense tools committee disagreement is fastest to exact (70.5 and 94.5 probes against about 150 for L*), but it never knows it has finished. L* uses fewer symbols (file_handle 438 vs 694) because its probes are short, and once its final equivalence query is included it spends 375 to 445 probes to certify. On the bounded stack neither passive learner reaches exact in 300 probes, and L* with the random oracle stops early at a wrong 3-state machine (random words rarely push six times in a row, so the oracle sees no counterexample). L* with the W-method oracle recovers all 7 states in all 8 seeds (372 probes to the exact hypothesis, 699 with certification). The W-method oracle is deterministic, so its 8 seeds are identical. The last column counts only probes; wall-clock cost is not compared. The `random` row for file_handle is 4/8 at a 300 budget, so its median is shown as ">300".

## Limits
- Hidden machines are small (4 to 7 states, 4 to 6 inputs), deterministic and noise-free, with a free reset.
- The main learner is passive state merging; L* is a separate active learner (see the L* section above). The `conformance` strategy approximates an equivalence query with W-method words from the current hypothesis, but the learner itself still has no guarantee of exactness.
- Only 8 seeds per cell and no confidence intervals. The committee size (5), pool (300) and batch (3) were not tuned.
- Real tools have data arguments, time and nondeterminism. Inputs here are a fixed abstract alphabet.
- The "exact" test is strict: any unobserved transition counts as failure.

## Ideas to extend
1. Try L# (observation tree), or L* with a smarter equivalence oracle than random or W-method words.
2. Wrap a real sandboxed tool (for example a throwaway SQLite or filesystem session) behind the same `run()` interface.
3. Order the W suite by committee disagreement instead of length, or build it only from a hypothesis that passed a held-out check.
4. Add noisy or non-deterministic outputs and a repeat-probe strategy, or try an uncertainty score other than distinct-output count.

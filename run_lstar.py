"""L* vs random / disagreement state merging on identical tools. Writes results_lstar.md and .png."""
import statistics as st
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import lstar
from lstar import Ledger
from probe import TOOLS, run_strategy

BUDGET, SEEDS, CAP = 300, 8, 3000   # baselines stop at BUDGET probes; L* runs to completion (CAP safety)
LEARNERS = ["random", "disagree", "lstar", "lstar_w"]
COL = {"random": "#888", "disagree": "#1f5fa8", "lstar": "#c0504d", "lstar_w": "#2e8b57"}

def acc_at(curve, k):  # held-out accuracy of the last hypothesis built with <= k probes (0 before any)
    return next((a for p, _, a in reversed(curve) if p <= k), 0.0)

rows = ["| tool | learner | exact (seeds) | probes to exact (median) | symbols | resets | probes incl. final certification | states |",
        "|---|---|---|---|---|---|---|---|"]
fig, axes = plt.subplots(1, len(TOOLS), figsize=(13, 3.6), sharey=True)
xs = list(range(0, BUDGET + 1, 5))
for ax, (name, mk) in zip(axes, TOOLS.items()):
    for lr in LEARNERS:
        curves, costs, certs, states = [], [], [], []
        for seed in range(SEEDS):
            led, info = Ledger(mk()), {}
            c = run_strategy(led, lr, CAP if lr.startswith("lstar") else BUDGET, seed, info=info)
            curves.append(c)
            p = next((p for p, ex, _ in c if ex), None)
            if p is not None:
                costs.append(led.cost(p))
                if lr.startswith("lstar"): certs.append(info["ledger"][0]); states.append(info["states"])
        ax.plot(xs, [st.mean(acc_at(c, k) for c in curves) for k in xs], color=COL[lr], label=lr, drawstyle="steps-post")
        med = lambda i: f"{st.median(c[i] for c in costs):g}" if costs else "-"
        ok = f"{len(costs)}/{SEEDS}"
        pr = med(0) if len(costs) > SEEDS / 2 else f">{BUDGET if not lr.startswith('lstar') else CAP}"
        rows.append(f"| {name} | {lr} | {ok} | {pr} | {med(1)} | {med(2)} | "
                    f"{st.median(certs) if certs else '-'} | {st.median(states) if states else '-'} |")
        print(rows[-1], flush=True)
    ax.set_title(name, fontsize=10); ax.set_xlabel("probes sent to tool"); ax.set_xlim(0, BUDGET)
axes[0].set_ylabel("held-out word accuracy"); axes[0].legend(fontsize=8)
plt.tight_layout(); plt.savefig("results_lstar.png", dpi=130)
open("results_lstar.md", "w").write("\n".join(rows) + "\n")

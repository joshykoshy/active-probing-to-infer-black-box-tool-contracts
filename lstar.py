"""Angluin's L* for Mealy machines (observation table, Rivest-Schapire counterexamples).

Membership queries go through the sandboxed tool (reset before every probe) and are counted in a
shared Ledger together with equivalence-query probes. Importing this module registers the learners
"lstar" (random-word equivalence oracle) and "lstar_w" (W-method oracle, k=1) in probe.ACTIVE_LEARNERS.
"""
import random
import probe
from probe import Tool, predict, equivalent, rand_word

class BudgetExceeded(Exception):
    pass

class Ledger(Tool):
    """Tool proxy that records every probe: probes = words sent, symbols = their total length,
    resets = one per probe (the tool is reset before each word)."""
    def __init__(self, tool, budget=None):
        super().__init__(tool.name, tool.table, tool.start)
        self.log, self.budget = [], budget

    def run(self, word):
        if self.budget is not None and self.calls >= self.budget:
            raise BudgetExceeded
        self.log.append(len(word))
        return super().run(word)

    def cost(self, probes=None):
        """(probes, symbols, resets) for the first `probes` probes counted since the last calls reset."""
        start = len(self.log) - self.calls  # run_strategy zeroes calls after its held-out pass
        n = self.calls if probes is None else probes
        return n, sum(self.log[start:start + n]), n

class Teacher:
    """Answers membership/equivalence queries from a Ledger; distinct probes only.
    A probe also answers all its prefixes, so those are cached too."""
    def __init__(self, ledger):
        self.ledger, self.cache, self.mq, self.eq = ledger, {(): ()}, 0, 0
        self.kind = "mq"

    def q(self, w):
        w = tuple(w)
        if w not in self.cache:
            out = self.ledger.run(w)
            if self.kind == "mq": self.mq += 1
            else: self.eq += 1
            for i in range(1, len(w) + 1): self.cache[w[:i]] = out[:i]
        return self.cache[w]

# ---------- equivalence oracles (each returns a counterexample word or None) --
def random_oracle(n=300, maxlen=12, seed=0):
    def oracle(teacher, h, alphabet):
        rng = random.Random(seed)
        for _ in range(n):
            w = rand_word(rng, alphabet, maxlen)
            if predict(h, w) != teacher.q(w): return w
    return oracle

def w_oracle(k=1):
    def oracle(teacher, h, alphabet):
        from conformance import w_suite
        for w in w_suite(h, alphabet, k):
            if predict(h, w) != teacher.q(w): return w
    return oracle

# ---------- L* ---------------------------------------------------------------
class LStar:
    def __init__(self, teacher, alphabet):
        self.t, self.A = teacher, list(alphabet)
        self.S = [()]                       # access words, pairwise distinct rows
        self.E = [(a,) for a in self.A]     # distinguishing suffixes

    def row(self, s):
        return tuple(self.t.q(s + e)[-len(e):] for e in self.E)

    def closed(self):
        rows = {self.row(s) for s in self.S}
        return next((s + (a,) for s in self.S for a in self.A if self.row(s + (a,)) not in rows), None)

    def inconsistency(self):
        for i, s1 in enumerate(self.S):
            for s2 in self.S[i + 1:]:
                if self.row(s1) == self.row(s2):
                    for a in self.A:
                        r1, r2 = self.row(s1 + (a,)), self.row(s2 + (a,))
                        if r1 != r2:
                            return (a,) + self.E[next(j for j in range(len(r1)) if r1[j] != r2[j])]
        return None

    def is_closed_and_consistent(self):
        return self.closed() is None and self.inconsistency() is None

    def fix(self):
        while True:
            new = self.closed()
            if new is not None: self.S.append(new); continue
            e = self.inconsistency()
            if e is not None: self.E.append(e); continue
            return

    def hypothesis(self):
        idx = {self.row(s): i for i, s in enumerate(self.S)}
        return {i: {a: (self.t.q(s + (a,))[-1], idx[self.row(s + (a,))]) for a in self.A}
                for i, s in enumerate(self.S)}

    def add_counterexample(self, w, h):
        """Rivest-Schapire: binary search for the position where the hypothesis' state stops
        matching the target, add that single suffix to E."""
        n = next(i for i in range(1, len(w) + 1) if predict(h, w[:i])[-1] != self.t.q(w[:i])[-1])
        w = w[:n]; q = [0]
        for a in w: q.append(h[q[-1]][a][1])
        g = lambda i: self.t.q(self.S[q[i]] + w[i:])[-1]
        lo, hi = 0, n - 1           # invariant g(lo) != g(hi)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if g(mid) == g(hi): hi = mid
            else: lo = mid
        assert g(lo) != g(hi)
        self.E.append(w[hi:])

def learn_lstar(tool, oracle, budget=None, on_round=None, score=None):
    """Run L* against tool. Returns dict(hyp, states, curve, exact, ledger, mq, eq, found_at, completed).
    curve: one (probes, exact, score(h)) point per hypothesis. found_at: probes when the exact
    hypothesis was first produced (the final equivalence query that certifies it comes after)."""
    led = tool if isinstance(tool, Ledger) else Ledger(tool)
    led.budget = None if budget is None else led.calls + budget
    t = Teacher(led); L = LStar(t, tool.alphabet)
    curve, h, found, done = [], None, None, False
    try:
        while True:
            t.kind = "mq"; L.fix()
            h = L.hypothesis()
            ex = equivalent(h, tool)
            curve.append((led.calls, ex, score(h) if score else None))
            if ex and found is None: found = led.calls
            if on_round: on_round(L, h)
            t.kind = "eq"
            cex = oracle(t, h, tool.alphabet)
            if cex is None: done = True; break
            t.kind = "mq"; L.add_counterexample(cex, h)
    except BudgetExceeded:
        pass
    return dict(hyp=h, states=len(h) if h else 0, curve=curve, exact=bool(curve and curve[-1][1]),
                ledger=led.cost(), mq=t.mq, eq=t.eq, found_at=found, completed=done)

# ---------- registry ---------------------------------------------------------
def _heldout(tool, maxlen):
    held = [rand_word(random.Random(10_000 + i), tool.alphabet, maxlen) for i in range(300)]
    return held, {w: tool.run(w) for w in held}

def _active(make_oracle):
    def f(tool, budget, seed, maxlen=12, info=None):
        held, truth = _heldout(tool, maxlen); tool.calls = 0
        acc = lambda h: sum(predict(h, w) == truth[w] for w in held) / len(held)
        r = learn_lstar(tool, make_oracle(seed, maxlen), budget=budget, score=acc)
        if info is not None: info.update(r)
        return r["curve"]
    return f

probe.ACTIVE_LEARNERS["lstar"] = _active(lambda seed, maxlen: random_oracle(300, maxlen, seed))
probe.ACTIVE_LEARNERS["lstar_w"] = _active(lambda seed, maxlen: w_oracle(1))

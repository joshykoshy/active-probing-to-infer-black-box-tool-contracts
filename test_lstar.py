import random
import lstar
from lstar import Ledger, Teacher, LStar, learn_lstar, w_oracle, random_oracle
from probe import *

def random_machine(n, seed, ins=3, outs=2):
    r = random.Random(seed)
    t = {s: {f"i{a}": (f"o{r.randrange(outs)}", r.randrange(n)) for a in range(ins)} for s in range(n)}
    for s in range(n): t[s]["i0"] = (t[s]["i0"][0], (s + 1) % n)  # chain makes every state reachable
    return Tool(f"rand{n}_{seed}", t)

def exact_oracle(tool):
    """Test-only perfect equivalence oracle: shortest counterexample by product BFS."""
    def oracle(teacher, h, alphabet):
        seen, todo = {(0, tool.start): ()}, [(0, tool.start)]
        for s, t in todo:
            for a in alphabet:
                w = seen[(s, t)] + (a,)
                if a not in h[s] or h[s][a][0] != tool.table[t][a][0]: return w
                n = (h[s][a][1], tool.table[t][a][1])
                if n not in seen: seen[n] = w; todo.append(n)
    return oracle

def test_recovers_hand_built_machines_up_to_8_states_and_table_stays_closed_consistent():
    rounds = []
    def check(L, h):
        assert L.is_closed_and_consistent()
        assert len({L.row(s) for s in L.S}) == len(L.S)  # distinct rows
        rounds.append(1)
    for n in range(2, 9):
        for seed in range(3):
            t = random_machine(n, seed)
            r = learn_lstar(t, exact_oracle(t), on_round=check)
            assert r["exact"] and r["completed"] and r["states"] <= n, (n, seed)

def test_w_oracle_recovers_the_three_tools():
    for mk, n in ((file_tool, 4), (login_tool, 5), (stack_tool, 7)):
        t = mk(); r = learn_lstar(t, w_oracle(1))
        assert r["exact"] and r["states"] == n and r["found_at"] <= r["ledger"][0]

def test_ledger_totals():
    led = Ledger(login_tool()); r = learn_lstar(led, w_oracle(1))
    probes, symbols, resets = r["ledger"]
    assert probes == led.calls == r["mq"] + r["eq"] == len(led.log)
    assert symbols == sum(led.log) and resets == probes
    t = Teacher(Ledger(stack_tool()))
    t.q(("push", "push", "pop")); t.q(("push", "push")); t.q(("push",))  # prefixes are free
    assert t.ledger.cost() == (1, 3, 1)

def test_deterministic_under_fixed_seed_and_registry():
    runs = []
    for _ in range(2):
        info = {}; c = run_strategy(file_tool(), "lstar", 5000, 4, info=info)
        runs.append((c, info["ledger"], info["hyp"]))
    assert runs[0] == runs[1]
    assert "lstar" in ACTIVE_LEARNERS and "lstar_w" in ACTIVE_LEARNERS

def test_budget_is_respected():
    info = {}; run_strategy(stack_tool(), "lstar_w", 100, 0, info=info)
    assert info["ledger"][0] <= 100 and not info["completed"]

import random
from probe import *

def test_tools_deterministic_and_reset():
    t = stack_tool(); w = ("push", "push", "pop", "peek")
    assert t.run(w) == t.run(w) == ("ok", "ok", "ok", "val")

def test_learner_exact_from_exhaustive_short_traces():
    t = file_tool(); import itertools
    traces = {w: t.run(w) for n in range(1, 6) for w in itertools.product(t.alphabet, repeat=n)}
    assert equivalent(learn(traces, t.alphabet), t)

def test_wrong_machine_rejected():
    t = login_tool(); h = learn({("bad",): t.run(("bad",))}, t.alphabet)
    assert not equivalent(h, t)

def test_learner_never_contradicts_data():
    t = stack_tool(); r = random.Random(1)
    traces = {w: t.run(w) for w in (rand_word(r, t.alphabet, 10) for _ in range(80))}
    h = learn(traces, t.alphabet, random.Random(2))
    assert all(predict(h, w) == o for w, o in traces.items())

def test_strategies_run_and_learn_something():
    for s in ("random", "disagree"):
        c = run_strategy(login_tool(), s, 60, 0)
        assert c[-1][0] >= 60 and c[-1][2] > 0.3

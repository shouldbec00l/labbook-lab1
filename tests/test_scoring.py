import json, pathlib, pytest
from labbook.evaluation.scoring import (normalized_losses, evaluate, best, check_weights,
                                        blend, crossover)

DATA = json.loads((pathlib.Path(__file__).parent.parent / "data/alternatives.json").read_text(encoding="utf-8"))
W1, W2 = DATA["weight_sets"].values()


def test_min_criterion_formula():
    assert normalized_losses({"a": 10, "b": 20, "c": 30}, "min") == {"a": 0.0, "b": 0.5, "c": 1.0}


def test_max_criterion_formula():
    assert normalized_losses({"a": 10, "b": 20, "c": 30}, "max") == {"a": 1.0, "b": 0.5, "c": 0.0}


def test_all_equal_gives_zero_losses():
    assert normalized_losses({"a": 5, "b": 5}, "max") == {"a": 0.0, "b": 0.0}


def test_bad_direction():
    with pytest.raises(ValueError):
        normalized_losses({"a": 1, "b": 2}, "up")


@pytest.mark.parametrize("w", [{"x": 0.5, "y": 0.4}, {"x": 1.2, "y": -0.2}])
def test_bad_weights(w):
    with pytest.raises(ValueError):
        check_weights(w)


def test_weight_sets_valid():
    check_weights(W1); check_weights(W2)


def test_hand_checked_J_for_W1():
    _, J = evaluate(DATA, W1)
    assert J["A"] == pytest.approx(0.2) and J["B"] == pytest.approx(0.2194, abs=1e-4)
    assert J["C"] == pytest.approx(0.8875)


def test_winners_for_both_weight_sets():
    assert best(evaluate(DATA, W1)[1]) == ["A"]
    assert best(evaluate(DATA, W2)[1]) == ["B"]


def test_ties_are_all_reported():
    assert best({"a": 0.1, "b": 0.1, "c": 0.5}) == ["a", "b"]


def test_crossover_between_sets():
    t = crossover(DATA, W1, W2, "A", "B")
    assert 0 < t < 1
    _, J = evaluate(DATA, blend(W1, W2, t))
    assert J["A"] == pytest.approx(J["B"])


def test_no_crossover_when_order_fixed():
    assert crossover(DATA, W1, W2, "A", "C") is None


def test_ranking_depends_on_candidate_set():
    # прибрати B: мін/макс перераховуються, але A і C зберігають порядок
    d = json.loads(json.dumps(DATA))
    del d["alternatives"]["B"]; del d["values"]["B"]
    _, J = evaluate(d, W2)
    assert best(J) == ["A"]

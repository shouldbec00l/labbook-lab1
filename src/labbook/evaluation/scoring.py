"""Багатометрикове оцінювання: нормовані втрати та інтегральна оцінка J (менше = краще)."""
from math import isclose


def normalized_losses(values: dict[str, float], direction: str) -> dict[str, float]:
    """values: {альтернатива: значення}. min/max беруться на цій фіксованій множині.

    direction='min': (value - min) / (max - min)
    direction='max': (max - value) / (max - min)
    Якщо всі значення однакові, втрати = 0 для всіх альтернатив.
    """
    if direction not in ("min", "max"):
        raise ValueError("direction має бути 'min' або 'max'")
    lo, hi = min(values.values()), max(values.values())
    if hi == lo:
        return {k: 0.0 for k in values}
    if direction == "min":
        return {k: (v - lo) / (hi - lo) for k, v in values.items()}
    return {k: (hi - v) / (hi - lo) for k, v in values.items()}


def check_weights(weights: dict[str, float]) -> None:
    if any(w < 0 for w in weights.values()):
        raise ValueError("ваги мають бути невід'ємними")
    if not isclose(sum(weights.values()), 1.0, abs_tol=1e-9):
        raise ValueError("сума ваг має дорівнювати 1")


def evaluate(data: dict, weights: dict[str, float]):
    """Повертає (втрати[alt][criterion], J[alt])."""
    check_weights(weights)
    alts = list(data["alternatives"])
    losses = {a: {} for a in alts}
    for crit, meta in data["criteria"].items():
        col = {a: data["values"][a][crit] for a in alts}
        for a, l in normalized_losses(col, meta["direction"]).items():
            losses[a][crit] = l
    J = {a: sum(weights[c] * losses[a][c] for c in weights) for a in alts}
    return losses, J


def best(J: dict[str, float], tol: float = 1e-9) -> list[str]:
    """Усі альтернативи з мінімальним J (за рівності — усі пов'язані)."""
    m = min(J.values())
    return [a for a, v in J.items() if abs(v - m) <= tol]


def blend(w1: dict, w2: dict, t: float) -> dict:
    """Лінійна суміш наборів ваг: t*w1 + (1-t)*w2 (сума ваг залишається 1)."""
    return {k: t * w1[k] + (1 - t) * w2[k] for k in w1}


def crossover(data, w1, w2, a, b):
    """t*, при якому J_a == J_b на суміші ваг (J лінійне по t); None, якщо перетину в [0,1] немає."""
    def diff(t):
        _, J = evaluate(data, blend(w1, w2, t))
        return J[a] - J[b]
    d0, d1 = diff(0.0), diff(1.0)
    if d0 == d1 or d0 * d1 > 0:
        return None
    return -d0 / (d1 - d0)

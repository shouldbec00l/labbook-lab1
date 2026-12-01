import sys, json, csv, pathlib
root = pathlib.Path(__file__).parent
sys.path.insert(0, str(root / "src"))
sys.stdout.reconfigure(encoding="utf-8")
from labbook.evaluation.scoring import evaluate, best, crossover

data = json.loads((root / "data/alternatives.json").read_text(encoding="utf-8"))
alts, crits = list(data["alternatives"]), data["criteria"]
print("ДАНІ УМОВНІ (синтетичні), не виміри й не тарифи провайдерів.\n")
print("Альтернативи:")
for a, d in data["alternatives"].items():
    print(f"  {a}: {d}")
print("\nПоказники:")
print(f"  {'критерій':26}{'одиниця':24}{'напрям':8}" + "".join(f"{a:>8}" for a in alts))
for c, m in crits.items():
    print(f"  {m['title']:26}{m['unit']:24}{m['direction']:8}" + "".join(f"{data['values'][a][c]:>8}" for a in alts))

rows = []
for name, w in data["weight_sets"].items():
    losses, J = evaluate(data, w)
    print(f"\n=== Набір ваг {name}: {w} ===")
    print(f"  {'нормовані втрати':26}" + "".join(f"{a:>8}" for a in alts))
    for c in crits:
        print(f"  {crits[c]['title']:26}" + "".join(f"{losses[a][c]:>8.3f}" for a in alts))
    print(f"  {'J':26}" + "".join(f"{J[a]:>8.3f}" for a in alts))
    win = best(J)
    print(f"  Найкраща (мін. J): {', '.join(win)}")
    for a in alts:
        rows.append([name, a] + [round(losses[a][c], 4) for c in crits] + [round(J[a], 4), a in win])

(w1n, w1), (w2n, w2) = data["weight_sets"].items()
print("\n=== Чутливість до ваг (суміш t*W1 + (1-t)*W2) ===")
for a, b in (("A", "B"), ("A", "C"), ("B", "C")):
    t = crossover(data, w1, w2, a, b)
    print(f"  {a} vs {b}: " + ("точка рівності J при t = %.3f" % t if t is not None else "перетину на [0;1] немає, порядок не змінюється"))

print("\n=== Вигоди й витрати відносно A (синтетичні) ===")
v = data["values"]
for b in ("B", "C"):
    dl = v["A"]["latency_p95_ms"] - v[b]["latency_p95_ms"]
    da = v[b]["availability"] - v["A"]["availability"]
    dc = v[b]["monthly_cost"] - v["A"]["monthly_cost"]
    do = v[b]["ops_hours"] - v["A"]["ops_hours"]
    print(f"  {b}: затримка {-dl:+} мс, доступність {da:+.1f} в.п.; вартість {dc:+}, супровід {do:+} людино-год/міс")
    if dc > 0 and (dl > 0 or da > 0):
        print(f"     вигода/витрати: {dl / dc * 100:+.1f} мс на 100 од. вартості; {da / dc * 100:+.2f} в.п. на 100 од.")

out = root / "results"; out.mkdir(exist_ok=True)
with open(out / "evaluation.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["weights", "alt"] + list(crits) + ["J", "best"]); w.writerows(rows)

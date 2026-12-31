"""Hide the labels, check a few, and compare the estimate with the full count.

Usage: study.py dev|test [REPEATS]
"""
import csv
import io
import json
import math
import os
import random
import re
import sys
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from mergecheck.estimate import choose, estimate, middle, slices

ROOT = Path(__file__).parent.parent
HALVES = {"dev": ["Dn1"], "test": ["Dn2", "Dn7"]}
SHOPS = {"Dn1": "Abt and Buy", "Dn2": "Amazon and Google", "Dn7": "Walmart and Amazon"}
BUDGETS = (50, 100, 200)


def load(d):
    z = zipfile.ZipFile(ROOT / f"data/{d}.zip")
    rows = lambda f: list(csv.DictReader(io.StringIO(z.read(f"{d}/{f}.csv").decode("utf8", "replace"))))
    text = lambda r: " ".join(v or "" for k, v in r.items() if k != "id").lower()
    a, b = ({r["id"]: text(r) for r in rows(t)} for t in ("tableA", "tableB"))
    pairs = [(r["left_id"], r["right_id"], int(r["label"])) for f in ("train_set", "valid_set", "test_set") for r in rows(f)]
    return a, b, pairs


def scorers(a, b):
    """Three plain matchers: shared words, shared rare words, shared letter triples."""
    words = {("a", k): set(re.findall(r"\w+", v)) for k, v in a.items()} | {("b", k): set(re.findall(r"\w+", v)) for k, v in b.items()}
    seen = Counter(w for ws in words.values() for w in ws)
    rare = {w: math.log(len(words) / n) for w, n in seen.items()}
    weight = {k: math.sqrt(sum(rare[w] ** 2 for w in ws)) or 1 for k, ws in words.items()}
    three = {k: {t[i:i + 3] for t in [" ".join(sorted(ws))] for i in range(len(t) - 2)} for k, ws in words.items()}
    jac = lambda x, y: len(x & y) / (len(x | y) or 1)
    return {
        "words": lambda i, j: jac(words["a", i], words["b", j]),
        "rare words": lambda i, j: sum(rare[w] ** 2 for w in words["a", i] & words["b", j]) / weight["a", i] / weight["b", j],
        "letters": lambda i, j: jac(three["a", i], three["b", j]),
    }


def cases(half):
    """Every matcher with three cuts: the best one, one that merges half as many, one that merges twice as many."""
    for d in HALVES[half]:
        a, b, pairs = load(d)
        for name, f in scorers(a, b).items():
            rows = sorted(((f(i, j), y) for i, j, y in pairs), key=lambda r: -r[0])
            real, best, tp = sum(y for _, y in rows), (0, 0), 0
            for n, (s, y) in enumerate(rows, 1):
                tp += y
                if n == len(rows) or rows[n][0] < s:
                    best = max(best, (2 * tp / (n + real), n))
            for how, n in (("best", best[1]), ("strict", best[1] // 2), ("loose", best[1] * 2)):
                yield f"{d} {name} {how}", rows, rows[n - 1][0]


def ours(rows, cut, budget, rnd, step=10):
    parts, at = slices([s for s, _ in rows], cut)
    order = [rnd.sample(range(p.size), min(p.size, budget)) for p in parts]
    while budget:
        n = min(step, budget)
        budget -= n
        for k, g in enumerate(choose(parts, n)):
            for i in order[k][parts[k].checked:parts[k].checked + g]:
                parts[k].same += rows[at[k] + i][1]
            parts[k].checked += g
    r = estimate(parts, seed=rnd.random(), draws=1000)
    return r.precision, r.recall


def wilson(y, n, z=1.96):
    if not n:
        return None
    p, d = y / n, 1 + z * z / n
    m, h = (p + z * z / 2 / n) / d, z / d * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return p, max(0, m - h), min(1, m + h)


def plain(rows, cut, budget, rnd):
    """Check pairs picked at random."""
    got = [rows[i] for i in rnd.sample(range(len(rows)), budget)]
    m, t = [y for s, y in got if s >= cut], [s >= cut for s, y in got if y]
    return wilson(sum(m), len(m)), wilson(sum(t), len(t))


def halves(rows, cut, budget, rnd):
    """Half of the checks among the merges, half among the rest, likely pairs first. Range by drawing the checks again."""
    n = sum(s >= cut for s, _ in rows)
    k = min(budget // 2, n)
    up = [y for _, y in rnd.sample(rows[:n], k)]
    w = [s * s + 1e-4 for s, _ in rows[n:]]
    total = sum(w)
    down = [y * total / v for (_, y), v in rnd.choices(list(zip(rows[n:], w)), w, k=budget - k)]
    recall = lambda u, d: (lambda t, f: t / (t + f) if t + f else 1.0)(sum(u) / len(u) * n, sum(d) / len(d))
    again = [recall(rnd.choices(up, k=len(up)), rnd.choices(down, k=len(down))) for _ in range(300)]
    return wilson(sum(up), len(up)), (recall(up, down), *middle(again, 0.95)[1:])


def one(job):
    name, rows, cut, repeats = job
    n = sum(s >= cut for s, _ in rows)
    tp, real = sum(y for _, y in rows[:n]), sum(y for _, y in rows)
    truth = tp / n, tp / real
    out = {"case": name, "pairs": len(rows), "true": real, "merged": n, "precision": round(truth[0], 3), "recall": round(truth[1], 3)}
    for budget in BUDGETS:
        for who, f in (("mergecheck", ours), ("random", plain), ("half and half", halves)):
            rnd = random.Random(f"{name}{budget}{who}")
            got = [f(rows, cut, budget, rnd) for _ in range(repeats)]
            r = {}
            for k, what in enumerate(("precision", "recall")):
                ok = [g[k] for g in got if g[k]]
                if not ok:
                    r[what] = {"none": repeats}
                    continue
                r[what] = {"none": repeats - len(ok), "miss": round(sum(abs(g[0] - truth[k]) for g in ok) / len(ok), 4), "inside": round(sum(g[1] - 1e-9 <= truth[k] <= g[2] + 1e-9 for g in ok) / len(ok), 3), "width": round(sum(g[2] - g[1] for g in ok) / len(ok), 3)}
            out[f"{who} {budget}"] = r
    return out


def summary(res):
    out = {}
    for budget in BUDGETS:
        for who in ("mergecheck", "random", "half and half"):
            for what in ("precision", "recall"):
                rs = [r[f"{who} {budget}"][what] for r in res]
                ok = [r for r in rs if "miss" in r]
                out[f"{budget} {who} {what}"] = {k: round(sum(r[k] for r in ok) / len(ok), 3) for k in ("miss", "inside", "width")} | {"no answer": round(sum(r["none"] for r in rs) / len(rs), 1), "worst inside": min(r["inside"] for r in ok)}
    return out


if __name__ == "__main__":
    half, repeats = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 200
    jobs = [(*c, repeats) for c in cases(half)]
    with ProcessPoolExecutor(min(8, os.cpu_count())) as pool:
        res = list(pool.map(one, jobs))
    s = summary(res)
    (ROOT / f"study/{half}.json").write_text(json.dumps({"repeats": repeats, "summary": s, "cases": res}, indent=1) + "\n")
    for k, v in s.items():
        print(k, v)
    for r in res:
        print(r["case"], r["merged"], r["true"], r["precision"], r["recall"], "| at 100:", r["mergecheck 100"])

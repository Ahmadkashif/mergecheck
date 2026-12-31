"""Estimate how many merges are wrong and how many matches were missed, from a few checked pairs.

All pairs are put in order of their score and cut into slices. In every slice an unknown share of the pairs are true
matches. One thing is assumed: the share does not rise as the score falls. Under that rule the checks in one slice
also say something about its neighbours, which is what makes a few checks go a long way.
"""
import math
import random
from bisect import bisect_left
from dataclasses import dataclass
from itertools import accumulate

GRID = 160
TOP_SLICES = 3
FIRST, GROW = 1, 2
PRECISE = 1  # how much more the range on wrong merges counts
SPEEDS = (2, 4, 8)  # how fast the odds of a match fall down the list
FLOOR = 0.1  # the smallest share looked at is a tenth of a pair in the whole list


@dataclass
class Slice:
    size: int
    merged: bool
    high: float  # scores of the first and last pair
    low: float
    checked: int = 0
    same: int = 0


@dataclass
class Result:
    precision: tuple  # best guess, low end, high end
    recall: tuple
    wrong: tuple  # merges that are wrong, as a number of pairs
    missed: tuple


def slices(scores, cut):
    """Slices of the pairs, best score first. scores must be sorted downwards. Returns slices and their start places."""
    n = sum(s >= cut for s in scores)
    k = min(TOP_SLICES, n)
    edges = [round(i * n / k) for i in range(k)] if k else []
    size, at = max(10, n // FIRST), n
    while at < len(scores):
        edges.append(at)
        at += size
        size = round(size * GROW)
    if len(edges) > k + 1 and len(scores) - edges[-1] < (edges[-1] - edges[-2]) / 2:
        edges.pop()  # a short tail joins the slice before it
    out = [Slice(b - a, a < n, scores[a], scores[b - 1]) for a, b in zip(edges, edges[1:] + [len(scores)])]
    return out, edges


class Belief:
    """What the checks say about the share of true matches in every slice.

    From one slice to the next the odds of a match drop by an unknown amount. Several speeds of falling are tried,
    and each counts as much as it fits the checks.
    """

    def __init__(self, parts):
        self.parts = parts
        total = sum(s.size for s in parts)
        lo, hi = math.log(FLOOR / total), math.log(1000)
        h = (hi - lo) / (GRID - 1)
        odds = [math.exp(lo + h * i) for i in range(GRID)]
        self.p = [o / (1 + o) for o in odds]
        self.first = [math.sqrt(p * (1 - p)) for p in self.p]
        logs = [(math.log(p), math.log1p(-p)) for p in self.p]
        like = []
        for s in parts:
            ll = [s.same * a + (s.checked - s.same) * b for a, b in logs]
            m = max(ll)
            like.append([math.exp(x - m) for x in ll])
        place, at = [], 0
        for s in parts:
            place.append(at + s.size / 2)
            at += s.size
        self.like, self.ways = like, []
        for speed in SPEEDS:
            keep = [0.0] + [math.exp(-h / (speed * max(0.1, math.log(b / a)))) for a, b in zip(place, place[1:])]
            # back[k][i]: how well slices k, k+1, ... fit if slice k has share number i
            back, fit, after = [None] * len(parts), 0.0, [1.0] * GRID
            for k in reversed(range(len(parts))):
                row = [a * b for a, b in zip(like[k], after)]
                top = max(row)
                fit += math.log(top)
                back[k] = row = [x / top for x in row]
                if k:
                    q, run, norm, after = keep[k], 0.0, 0.0, []
                    for x in row:
                        run, norm = run * q + x, norm * q + 1
                        after.append(run / norm)
            fit += math.log(sum(a * b for a, b in zip(self.first, back[0])))
            self.ways.append([fit, keep, back])
        top = max(w[0] for w in self.ways)
        for w in self.ways:
            w[0] = math.exp(w[0] - top)
        self.sums = {}

    def spread(self):
        """For every slice: mean share, its variance, and the variance of a single check."""
        one, two, total = [0.0] * len(self.parts), [0.0] * len(self.parts), sum(w[0] for w in self.ways)
        for fit, keep, back in self.ways:
            ahead = self.first
            for k in range(len(self.parts)):
                w = [a * b for a, b in zip(ahead, back[k])]
                t = sum(w)
                one[k] += fit / total * sum(x * p for x, p in zip(w, self.p)) / t
                two[k] += fit / total * sum(x * p * p for x, p in zip(w, self.p)) / t
                if k + 1 < len(self.parts):
                    q, run, norm, norms = keep[k + 1], 0.0, 0.0, []
                    for _ in range(GRID):
                        norm = norm * q + 1
                        norms.append(norm)
                    step = [a * b / c for a, b, c in zip(ahead, self.like[k], norms)]
                    ahead = []
                    for x in reversed(step):
                        run = run * q + x
                        ahead.append(run)
                    top = max(ahead)
                    ahead = [x / top for x in reversed(ahead)]
        return [(m, max(q - m * m, 1e-18), max(m - q, 1e-18)) for m, q in zip(one, two)]

    def draw(self, rnd):
        """One possible state of the world: true matches in every slice."""
        w = rnd.choices(range(len(self.ways)), [x[0] for x in self.ways])[0]
        if w not in self.sums:
            _, keep, back = self.ways[w]
            lift = [[a * b for a, b in zip(back[0], self.first)]] + [[x * q ** (GRID - 1 - i) for i, x in enumerate(row)] for q, row in zip(keep[1:], back[1:])]
            self.sums[w] = [list(accumulate(r)) for r in lift]
        i, out = GRID - 1, []
        for sums, s in zip(self.sums[w], self.parts):
            i = min(bisect_left(sums, rnd.random() * sums[i], 0, i + 1), i)
            out.append(s.same + rnd.binomialvariate(s.size - s.checked, self.p[i]))
        return out


def choose(parts, count):
    """How many of the next checks to spend in each slice, to narrow both answers most."""
    spread = Belief(parts).spread()
    size = [s.size for s in parts]
    true = sum(n * m for n, (m, _, _), s in zip(size, spread, parts) if s.merged)
    missed = sum(n * m for n, (m, _, _), s in zip(size, spread, parts) if not s.merged)
    merged = sum(s.size for s in parts if s.merged) or 1
    all_true = max(true + missed, 1e-9)
    care = [(missed / all_true**2) ** 2 + PRECISE * (1 / merged) ** 2 if s.merged else (true / all_true**2) ** 2 for s in parts]
    var, give = [v for _, v, _ in spread], [0] * len(parts)
    for _ in range(count):
        gain = [c * n * n * v * v / (v + e) if s.checked + g < s.size else -1 for c, n, v, (_, _, e), s, g in zip(care, size, var, spread, parts, give)]
        k = max(range(len(parts)), key=gain.__getitem__)
        if gain[k] < 0:
            break
        give[k] += 1
        var[k] -= var[k] ** 2 / (var[k] + spread[k][2])
    return give


def middle(values, sure):
    values = sorted(values)
    at = lambda q: values[min(len(values) - 1, max(0, round(q * (len(values) - 1))))]
    return at(0.5), at((1 - sure) / 2), at((1 + sure) / 2)


def estimate(parts, sure=0.95, draws=2000, seed=0):
    b, rnd = Belief(parts), random.Random(seed)
    merged = sum(s.size for s in parts if s.merged)
    prec, rec, wrong, missed = [], [], [], []
    for _ in range(draws):
        true = b.draw(rnd)
        t = sum(x for x, s in zip(true, parts) if s.merged)
        f = sum(true) - t
        wrong.append(merged - t)
        missed.append(f)
        prec.append(t / merged if merged else 1.0)
        rec.append(t / (t + f) if t + f else 1.0)
    return Result(*(middle(v, sure) for v in (prec, rec, wrong, missed)))

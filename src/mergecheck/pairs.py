"""The list of pairs, and the sheet with the pairs a person has checked."""
import csv
import math
import random
from pathlib import Path

from .estimate import choose, slices

YES, NO = {"yes", "y", "1", "true", "same"}, {"no", "n", "0", "false", "different"}
OWN = ["pair", "same", "score", "cut"]
csv.field_size_limit(10**8)


class PairError(ValueError):
    pass


class Pairs:
    def __init__(self, rows, cut, column="score"):
        """rows: dicts with a score."""
        self.rows, self.cut = rows, cut
        if not rows:
            raise PairError("there are no pairs")
        if column not in rows[0]:
            raise PairError(f"there is no column {column!r}. Columns: {', '.join(map(str, rows[0]))}")
        self.scores = []
        for n, r in enumerate(rows, 1):
            try:
                self.scores.append(float(r[column]))
            except (TypeError, ValueError):
                raise PairError(f"pair {n} has no number as its score: {r[column]!r}") from None
            if not math.isfinite(self.scores[-1]):
                raise PairError(f"pair {n} has no number as its score: {r[column]!r}")
        self.column = column
        self.order = sorted(range(len(rows)), key=lambda i: (-self.scores[i], i))
        self.parts, self.starts = slices([self.scores[i] for i in self.order], cut)
        if not self.parts[0].merged:
            raise PairError(f"no pair reaches the cut of {cut}. The best score is {max(self.scores)}")
        self.place = {i: k for k, (a, p) in enumerate(zip(self.starts, self.parts)) for i in self.order[a:a + p.size]}

    def answer(self, checks):
        """Put the answers in. checks: rows of the sheet."""
        for p in self.parts:
            p.checked = p.same = 0
        seen = set()
        for line, r in enumerate(checks, 2):
            try:
                i, score, cut = int(r["pair"]) - 1, float(r["score"]), float(r["cut"])
            except (KeyError, TypeError, ValueError):
                raise PairError(f"line {line} of the sheet cannot be read") from None
            if not 0 <= i < len(self.rows) or score != self.scores[i]:
                raise PairError(f"line {line} of the sheet does not belong to these pairs")
            if cut != self.cut:
                raise PairError(f"the sheet was made for a cut of {cut:g}, not {self.cut:g}. Start a new sheet for another cut")
            if i in seen:
                raise PairError(f"pair {i + 1} is in the sheet twice")
            seen.add(i)
            a = (r.get("same") or "").strip().lower()
            if a not in YES | NO:
                raise PairError(f"line {line} of the sheet still needs an answer: yes or no in the column 'same'")
            part = self.parts[self.place[i]]
            part.checked += 1
            part.same += a in YES
        return seen

    def pick(self, count, seen, seed=1):
        """The next pairs to check, in mixed order so that the score gives nothing away."""
        out = []
        for k, g in enumerate(choose(self.parts, count)):
            p, a = self.parts[k], self.starts[k]
            order = random.Random(f"{seed} {k}").sample(self.order[a:a + p.size], p.size)
            out += [i for i in order if i not in seen][:g]
        random.Random(f"{seed} {len(seen)}").shuffle(out)
        return out


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_sheet(path, pairs, picked):
    """Add the picked pairs to the sheet, with an empty place for the answer."""
    path = Path(path)
    extra = [c for c in pairs.rows[0] if c is not None and c != pairs.column and c not in OWN]
    fresh = not path.exists() or path.stat().st_size == 0
    ends_well = fresh or path.read_bytes().endswith(b"\n")
    with open(path, "a", encoding="utf-8", newline="") as f:
        if not ends_well:
            f.write("\n")
        w = csv.writer(f, lineterminator="\n")
        if fresh:
            w.writerow(["pair", "same", *extra, "score", "cut"])
        for i in picked:
            w.writerow([i + 1, "", *(pairs.rows[i][c] for c in extra), repr(pairs.scores[i]), repr(pairs.cut)])

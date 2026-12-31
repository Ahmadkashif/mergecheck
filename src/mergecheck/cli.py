"""Command line: mergecheck next, mergecheck report, mergecheck demo."""
import argparse
import json
import sys
from pathlib import Path

from .estimate import estimate
from .pairs import PairError, Pairs, read, write_sheet


def share(r):
    return f"{r[0]:.0%} (between {r[1]:.0%} and {r[2]:.0%})"


def count(r):
    return f"{r[0]:,} (between {r[1]:,} and {r[2]:,})"


def report(pairs, sure=0.95):
    r = estimate(pairs.parts, sure)
    merged, done = sum(p.size for p in pairs.parts if p.merged), sum(p.checked for p in pairs.parts)
    return r, "\n".join([
        f"{len(pairs.rows):,} pairs, {merged:,} merged, {done} checked", "",
        f"Merges that are right     {share(r.precision)}",
        f"True matches found        {share(r.recall)}",
        f"Wrong merges              {count(r.wrong)}",
        f"Matches missed            {count(r.missed)}", "",
        f"The range is meant to hold the true value {sure * 100:g} times out of 100.",
        *(["With fewer than 100 checks it can be too narrow. Run next for more."] if done < 100 and done < len(pairs.rows) else [])])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mergecheck", description="How often a record matcher is wrong, after checking only a few pairs.")
    sub = ap.add_subparsers(dest="do", required=True)
    n = sub.add_parser("next", help="pick the next pairs to check")
    n.add_argument("--count", type=int, default=10, help="how many pairs to add (10)")
    r = sub.add_parser("report", help="estimate from the answers so far")
    r.add_argument("--sure", type=float, default=0.95, help="how sure the range must be (0.95)")
    r.add_argument("--json", action="store_true")
    for p in (n, r):
        p.add_argument("pairs", help="CSV with one candidate pair per line, merged or not")
        p.add_argument("--cut", type=float, required=True, help="pairs with this score or more are merged")
        p.add_argument("--checks", default="checks.csv", help="the sheet with your answers (checks.csv)")
        p.add_argument("--score", default="score", help="name of the score column (score)")
    d = sub.add_parser("demo", help="run on two real shops and write demo/index.html")
    d.add_argument("--out", default="demo/index.html")
    a = ap.parse_args(argv)
    if a.do == "demo":
        from .demo import run
        return run(Path(a.out))
    try:
        pairs = Pairs(read(a.pairs), a.cut, a.score)
        sheet = Path(a.checks)
        seen = pairs.answer(read(sheet) if sheet.exists() else [])
        if a.do == "next":
            if a.count < 1:
                raise PairError("--count must be at least 1")
            picked = pairs.pick(a.count, seen)
            write_sheet(sheet, pairs, picked)
            print(f"{len(picked)} pairs added to {sheet}. Write yes or no in the column 'same', then run report, or next for more.")
            return 0
        if not seen:
            raise PairError(f"no answers yet in {sheet}. Run next first")
        if not 0 < a.sure < 1:
            raise PairError("--sure must be between 0 and 1")
        res, text = report(pairs, a.sure)
        print(json.dumps({"checked": len(seen), **vars(res)}, indent=1) if a.json else text)
        return 0
    except (OSError, UnicodeDecodeError, PairError) as e:
        print(f"mergecheck: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

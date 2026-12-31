"""Check 100 of 43,418 real pairs from two shops, then compare with the full answer."""
import csv
import json
from html import escape
from pathlib import Path

from .cli import report
from .estimate import estimate
from .pairs import Pairs

DATA = Path(__file__).parent / "data"
CUT = 0.631717
CHECKS, ROUND = 100, 10

CSS = """
:root{--ink:#2b1b3d;--soft:#6f6280;--bg:#f1eef6;--card:#fff;--line:#d9d1e4;--hot:#d9480f;--plum:#6b3fa0;--pale:#cdbbe6}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.55 Georgia,'Times New Roman',serif}
main{max-width:940px;margin:0 auto;padding:40px 22px 60px}h1{font-size:44px;line-height:1.1;margin:0 0 12px;letter-spacing:-.5px}
h2{font-size:25px;margin:44px 0 6px}p{margin:6px 0 14px;max-width:68ch}.soft,small{color:var(--soft)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:24px 0}.card{background:var(--card);border-radius:14px;padding:20px 22px;border:1px solid var(--line)}
.big{font-size:46px;line-height:1.1;font-weight:bold;color:var(--plum)}.card b{color:var(--hot)}
svg{width:100%;height:auto;display:block}svg text{font:13px Georgia,serif;fill:var(--soft)}
table{border-collapse:collapse;width:100%;background:var(--card);border:1px solid var(--line)}th,td{padding:9px 12px;text-align:right;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}
th{font-weight:normal;color:var(--soft);vertical-align:bottom}th:first-child,td:first-child{text-align:left}tr.me td{font-weight:bold;color:var(--plum)}tr.m td{background:#f7f3fc}
.wrap{overflow-x:auto}
@media(max-width:640px){h1{font-size:33px}.two{grid-template-columns:1fr}th,td{padding:7px 7px;font-size:14px}main{padding:26px 14px 40px}}
"""


def chart(steps, what, truth):
    """The range after every round of checks, with the true value as a line."""
    w, h, left, top, foot = 440, 256, 44, 12, 40
    x = lambda i: left + (w - left - 14) * (i + 0.5) / len(steps)
    y = lambda v: top + (h - top - foot) * (1 - v)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Range after every ten checks">']
    for v in (0, 0.5, 1):
        out.append(f'<line x1="{left}" x2="{w}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e6e0ee"/><text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{v:.0%}</text>')
    for i, (n, r) in enumerate(steps):
        mid, lo, hi = getattr(r, what)
        out.append(f'<rect x="{x(i) - 9:.1f}" y="{y(hi):.1f}" width="18" height="{max(2, y(lo) - y(hi)):.1f}" rx="5" fill="#cdbbe6"/><circle cx="{x(i):.1f}" cy="{y(mid):.1f}" r="4.5" fill="#6b3fa0"/><text x="{x(i):.1f}" y="{h - 20}" text-anchor="middle">{n}</text>')
    out.append(f'<line x1="{left}" x2="{w}" y1="{y(truth):.1f}" y2="{y(truth):.1f}" stroke="#d9480f" stroke-width="2" stroke-dasharray="6 4"/><text x="{(w + left) / 2}" y="{h - 4}" text-anchor="middle">pairs checked</text></svg>')
    return "".join(out)


def walk(seed=1):
    """Check the pairs in rounds, taking each answer from the public labels."""
    with open(DATA / "shops.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    pairs, sheet, steps = Pairs([{"score": r["score"]} for r in rows], CUT), [], []
    while len(sheet) < CHECKS:
        seen = pairs.answer(sheet)
        sheet += [{"pair": i + 1, "same": "yes" if rows[i]["same"] == "1" else "no", "score": rows[i]["score"], "cut": CUT} for i in pairs.pick(ROUND, seen, seed)]
        pairs.answer(sheet)
        steps.append((len(sheet), estimate(pairs.parts)))
    merged = [r["same"] == "1" for r in rows if float(r["score"]) >= CUT]
    real = sum(r["same"] == "1" for r in rows)
    truth = {"merged": len(merged), "real": real, "right": sum(merged), "precision": sum(merged) / len(merged), "recall": sum(merged) / real}
    return pairs, steps, truth


def page(pairs, steps, truth):
    r = steps[-1][1]
    study = json.loads((DATA / "results.json").read_text())
    s, pct = study["summary"], lambda v: f"{v:.0%}"
    parts = "".join(
        f'<tr class="{"m" if p.merged else ""}"><td>{p.high:.2f} to {p.low:.2f}</td><td>{"merged" if p.merged else "left apart"}</td><td>{p.size:,}</td><td>{p.checked}</td><td>{p.same}</td></tr>'
        for p in pairs.parts)
    names = {"mergecheck": "mergecheck", "half and half": "Half and half", "random": "Random pairs"}
    table = ""
    for n in (50, 100, 200):
        for who, label in names.items():
            a, b = s[f"{n} {who} precision"], s[f"{n} {who} recall"]
            table += f'<tr class="{"me" if who == "mergecheck" else ""}"><td>{n} checks, {escape(label)}</td><td>{100 * a["miss"]:.1f}</td><td>{pct(a["inside"])}</td><td>{100 * b["miss"]:.1f}</td><td>{pct(b["inside"])}</td><td>{pct(b["worst inside"])}</td></tr>'
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>mergecheck</title><style>{CSS}</style><main>
<h1>Check {CHECKS} pairs, not {len(pairs.rows):,}</h1>
<p>A simple program compared products from two shops and merged {truth["merged"]:,} pairs that looked the same. How many of those merges are wrong, and how many did it miss? mergecheck picked {CHECKS} pairs to look at, and worked out both from the answers.</p>
<div class="two">
<div class="card">Merges that are right<div class="big">{pct(r.precision[0])}</div>somewhere between {pct(r.precision[1])} and {pct(r.precision[2])}<br><b>The full count says {pct(truth["precision"])}</b></div>
<div class="card">True matches found<div class="big">{pct(r.recall[0])}</div>somewhere between {pct(r.recall[1])} and {pct(r.recall[2])}<br><b>The full count says {pct(truth["recall"])}</b></div></div>
<p class="soft">These are real products with public answers. mergecheck saw only the {CHECKS} answers it asked for. This is one run, and over many runs the first number is off by about 5 points and the second by about 11.</p>
<h2>The range narrows as you check</h2><p>Each bar is the range after ten more checks. The dashed line is the true value, which you would not know.</p>
<div class="two"><div class="card">Merges that are right{chart(steps, "precision", truth["precision"])}</div><div class="card">True matches found{chart(steps, "recall", truth["recall"])}</div></div>
<h2>Where it looked</h2><p>All pairs are sorted by score and cut into slices. The checks go where one more answer helps most. Pairs far down the list are almost never a match, but there are so many of them that a few still need a look.</p>
<div class="wrap"><table><tr><th>Score</th><th>The program</th><th>Pairs</th><th>Checked</th><th>Were the same</th></tr>{parts}</table></div>
<h2>Does the range tell the truth?</h2><p>Two shop pairs were kept aside and scored once: Amazon with Google, and Walmart with Amazon. Three simple matchers with three cuts each gave {study["cases"]} cases, and each was tried {study["repeats"]} times. A 95% range should hold the true value 95 times out of 100.</p>
<div class="wrap"><table><tr><th></th><th>Right merges: off by, points</th><th>range holds the truth</th><th>Found matches: off by, points</th><th>range holds the truth</th><th>worst case</th></tr>{table}</table></div>
<p><small>Half and half: half of the checks on merged pairs, half on the rest with likely pairs first. Random pairs often gave no answer at all: with 50 checks, no true match turned up in {s["50 random recall"]["no answer"]:.0f} of 100 tries, and those tries are left out of its row. With only 50 checks mergecheck's own range on found matches is too sure of itself in the worst case, so check 100 or more.</small></p>
<h2>What it cannot see</h2><p>It only knows the pairs in your list. A true match that never made it into the list is not counted as missed. It also trusts your answers, and it expects that a higher score means a match is more likely.</p>
<p><small>No AI model is used. Data: "Datasets for Supervised Matching in Clean-Clean Entity Resolution" by George Papadakis, Zenodo record 8164151, CC BY 4.0. Only scores worked out from it and its yes or no labels are used here.</small></p>
</main></html>
"""


def run(out):
    pairs, steps, truth = walk()
    print(report(pairs)[1])
    print(f"\nThe full count says {truth['precision']:.0%} right and {truth['recall']:.0%} found: {truth['merged'] - truth['right']:,} wrong merges, {truth['real'] - truth['right']:,} missed.")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(pairs, steps, truth), encoding="utf-8")
    print(f"Page written to {out}")
    return 0

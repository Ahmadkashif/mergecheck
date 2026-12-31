import csv
import json
import random
import re

import pytest

from mergecheck.cli import main
from mergecheck.demo import CUT, walk
from mergecheck.estimate import Slice, choose, estimate, slices
from mergecheck.pairs import PairError, Pairs, read


def world(n=4000, seed=3, top=0.9, half=400):
    """Synthetic pairs whose chance of being the same falls with the score."""
    rnd = random.Random(seed)
    rows, truth = [], []
    for i in range(n):
        rows.append({"left": f"a{i}", "right": f"b{i}", "score": f"{1 - i / n:.6f}"})
        truth.append(rnd.random() < top * 0.5 ** (i / half))
    return rows, truth


def check(pairs, truth, total, seed=1, step=10):
    sheet = []
    while len(sheet) < total:
        seen = pairs.answer(sheet)
        got = pairs.pick(step, seen, seed)
        if not got:
            break
        sheet += [{"pair": i + 1, "same": "yes" if truth[i] else "no", "score": pairs.scores[i], "cut": pairs.cut} for i in got]
    pairs.answer(sheet)
    return sheet


# 1. picking

def test_picks_are_new_and_as_many_as_asked():
    rows, truth = world()
    sheet = check(Pairs(rows, 0.9), truth, 120)
    assert len(sheet) == len({r["pair"] for r in sheet}) == 120


def test_small_list_runs_out_and_the_answer_is_then_exact():
    rows, truth = world(60, half=15)
    p = Pairs(rows, 0.8)
    assert len(check(p, truth, 500)) == 60
    r = estimate(p.parts)
    tp = sum(truth[:13])
    assert r.precision == (tp / 13,) * 3 and r.recall == (tp / sum(truth),) * 3


def test_checks_go_to_both_sides_of_the_cut():
    rows, truth = world()
    p = Pairs(rows, 0.9)
    check(p, truth, 100)
    up = sum(s.checked for s in p.parts if s.merged)
    assert 15 < up < 85


def test_slices_cover_every_pair_once():
    for n, cut in ((1, 0.5), (7, 0.5), (1000, 0.01), (1000, 0.999), (12345, 0.7)):
        scores = [1 - i / n for i in range(n)]
        parts, at = slices(scores, cut)
        assert sum(p.size for p in parts) == n and all(p.size > 0 for p in parts)
        assert sum(p.size for p in parts if p.merged) == sum(s >= cut for s in scores)


def test_equal_scores_do_not_break_it():
    rows = [{"score": "1"}] * 50 + [{"score": "0"}] * 950
    p = Pairs(rows, 1)
    check(p, [True] * 50 + [False] * 950, 60)
    r = estimate(p.parts)
    assert r.precision[1] > 0.7 and r.recall[2] == 1


# 2 and 3. the estimate and its range

def test_range_holds_the_truth_on_synthetic_pairs():
    ok = [0, 0]
    for seed in range(60):
        rows, truth = world(seed=seed)
        p = Pairs(rows, 0.9)
        n = sum(s.size for s in p.parts if s.merged)
        check(p, truth, 100, seed)
        r, tp = estimate(p.parts), sum(truth[:n])
        ok[0] += r.precision[1] <= tp / n <= r.precision[2]
        ok[1] += r.recall[1] <= tp / sum(truth) <= r.recall[2]
    assert min(ok) >= 52


def test_more_checks_give_a_narrower_range():
    rows, truth = world()
    wide = []
    for total in (30, 300):
        p = Pairs(rows, 0.9)
        check(p, truth, total)
        r = estimate(p.parts)
        wide.append((r.precision[2] - r.precision[1], r.recall[2] - r.recall[1]))
    assert wide[1][0] < wide[0][0] / 1.5 and wide[1][1] < wide[0][1] / 1.5


def test_no_match_found_below_the_cut_is_not_taken_as_none_missed():
    parts = [Slice(500, True, 1, 0.8, 40, 38), Slice(50000, False, 0.8, 0, 40, 0)]
    r = estimate(parts)
    assert r.missed[2] > 100 and r.recall[1] < 0.9


def test_all_wrong_merges():
    parts = [Slice(100, True, 1, 0.8, 50, 0), Slice(900, False, 0.8, 0, 50, 0)]
    r = estimate(parts)
    assert r.precision[2] < 0.1 and r.wrong[0] >= 97


def test_surer_range_is_wider_and_same_input_gives_same_answer():
    parts = [Slice(100, True, 1, 0.8, 20, 15), Slice(900, False, 0.8, 0, 20, 1)]
    a, b = estimate(parts, 0.8), estimate(parts, 0.99)
    assert b.recall[2] - b.recall[1] > a.recall[2] - a.recall[1]
    assert estimate(parts) == estimate(parts)


def test_choose_never_asks_for_more_than_there_is():
    parts = [Slice(3, True, 1, 0.8), Slice(4, False, 0.8, 0)]
    assert choose(parts, 50) == [3, 4]


# 4. wrong use

@pytest.fixture
def files(tmp_path):
    rows, truth = world(500, half=60)
    src = tmp_path / "pairs.csv"
    with open(src, "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    return src, tmp_path / "checks.csv", truth


def fill(sheet, truth):
    rows = read(sheet)
    for r in rows:
        r["same"] = r["same"] or ("yes" if truth[int(r["pair"]) - 1] else "no")
    with open(sheet, "w", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)


def test_command_line_round_trip(files, capsys):
    src, sheet, truth = files
    base = [str(src), "--cut", "0.9", "--checks", str(sheet)]
    for _ in range(3):
        assert main(["next", *base]) == 0
        fill(sheet, truth)
    assert len(read(sheet)) == 30 and read(sheet)[0]["left"].startswith("a")
    capsys.readouterr()
    assert main(["report", *base]) == 0
    text = capsys.readouterr().out
    assert "30 checked" in text and "fewer than 100" in text
    assert main(["report", *base, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["checked"] == 30


def test_empty_answer_stops_it(files, capsys):
    src, sheet, _ = files
    base = [str(src), "--cut", "0.9", "--checks", str(sheet)]
    main(["next", *base])
    assert main(["report", *base]) == 2 and "needs an answer" in capsys.readouterr().err
    assert main(["next", *base]) == 2 and len(read(sheet)) == 10


def test_another_cut_stops_it(files, capsys):
    src, sheet, truth = files
    main(["next", str(src), "--cut", "0.9", "--checks", str(sheet)])
    fill(sheet, truth)
    assert main(["report", str(src), "--cut", "0.8", "--checks", str(sheet)]) == 2
    assert "Start a new sheet" in capsys.readouterr().err


def test_answers_from_other_pairs_and_doubles_stop_it():
    rows, _ = world(100)
    p = Pairs(rows, 0.9)
    good = {"pair": 1, "same": "yes", "score": p.scores[0], "cut": 0.9}
    with pytest.raises(PairError, match="does not belong"):
        p.answer([good | {"score": 0.123}])
    with pytest.raises(PairError, match="does not belong"):
        p.answer([good | {"pair": 101}])
    with pytest.raises(PairError, match="twice"):
        p.answer([good, good])


@pytest.mark.parametrize("rows, cut, says", [
    ([], 0.5, "no pairs"), ([{"x": "1"}], 0.5, "no column"), ([{"score": "nan"}], 0.5, "no number"),
    ([{"score": "high"}], 0.5, "no number"), ([{"score": "0.2"}], 0.5, "reaches the cut")])
def test_bad_lists(rows, cut, says):
    with pytest.raises(PairError, match=says):
        Pairs(rows, cut)


def test_everything_merged():
    p = Pairs([{"score": "1"}] * 40, 0.5)
    check(p, [True] * 40, 20)
    r = estimate(p.parts)
    assert r.recall == (1, 1, 1) and r.missed == (0, 0, 0)


# 5. the public data

def test_demo_truth_is_the_case_from_the_study():
    pairs, steps, truth = walk()
    assert (len(pairs.rows), truth["merged"], truth["real"]) == (43418, 858, 763)
    assert round(truth["precision"], 3) == 0.538 and round(truth["recall"], 3) == 0.606
    assert [n for n, _ in steps] == list(range(10, 101, 10)) and pairs.cut == CUT


def test_demo_page_stands_alone(tmp_path, capsys):
    out = tmp_path / "d/index.html"
    assert main(["demo", "--out", str(out)]) == 0
    html = out.read_text()
    assert "43,418" in html and not re.search(r'(src|href)=|https?://|@import', html)

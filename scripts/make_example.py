"""Write the scores and answers of one kept-aside case for the demo. No product text is copied."""
from study import ROOT, cases

rows, cut = next((r, c) for name, r, c in cases("test") if name == "Dn7 rare words best")
with open(ROOT / "src/mergecheck/data/shops.csv", "w") as f:
    f.write("score,same\n" + "".join(f"{s:.6f},{y}\n" for s, y in rows))
print(len(rows), "pairs, cut", cut)

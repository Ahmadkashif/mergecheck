# mergecheck

A program that joins records it thinks are the same will join some wrong ones and miss some right ones, and without a list of right answers you cannot tell how many. mergecheck picks about 100 pairs for you to look at, and from your answers it works out both numbers, each with a range.

![The demo page](demo/screenshot.png)

## Quick start

```
uv run mergecheck demo          # two real shops, offline, about a second
```

With your own pairs, you need a CSV with one candidate pair per line and the score your matcher gave it. Include the pairs that were not merged.

```
uv run mergecheck next pairs.csv --cut 0.8      # adds 10 pairs to checks.csv
# write yes or no in the column "same", and run next again for 10 more
uv run mergecheck report pairs.csv --cut 0.8
```

The demo prints:

```
43,418 pairs, 858 merged, 100 checked

Merges that are right     62% (between 49% and 74%)
True matches found        70% (between 38% and 84%)
Wrong merges              327 (between 224 and 435)
Matches missed            231 (between 102 and 836)
```

The full count for this case is 54% right and 61% found, with 396 wrong merges and 301 missed.

## How it works

1. All pairs are sorted by score and cut into slices: three for the merged pairs, then slices that double in size for the rest.
2. One thing is assumed: the share of true matches does not rise as the score falls. So an answer in one slice also says something about its neighbours.
3. Each round of checks goes to the slices where one more answer narrows the two ranges most.
4. The estimate draws 2,000 possible sets of true matches that fit your answers. The middle one is the best guess, and the range holds 95% of them.

It uses only the Python standard library. No AI model is used.

## Measured results

The method was built on one pair of shops (Abt and Buy). Two other pairs were kept aside, Amazon with Google and Walmart with Amazon, and scored once after the code was frozen (`study/frozen.sha256`). Before that I had seen only their pair counts and first lines. Three plain matchers, each with a strict, a best and a loose cut, gave 18 cases. Each was tried 100 times.

| Checks | Way of picking | Right merges: off by | Range holds the truth | Found matches: off by | Range holds the truth | Worst case |
|---|---|---|---|---|---|---|
| 50 | **mergecheck** | 7.1 points | 93% | 15.8 points | 93% | 74% |
| 50 | half and half | 7.2 | 96% | 23.5 | 65% | 34% |
| 50 | random pairs | 25.8 | 97% | 30.9 | 97% | 91% |
| 100 | **mergecheck** | 4.9 | 96% | 11.0 | 95% | 88% |
| 100 | half and half | 5.0 | 95% | 15.7 | 80% | 59% |
| 100 | random pairs | 20.5 | 97% | 24.2 | 97% | 91% |
| 200 | **mergecheck** | 3.7 | 95% | 7.8 | 96% | 89% |
| 200 | half and half | 3.6 | 96% | 10.6 | 88% | 80% |
| 200 | random pairs | 14.0 | 96% | 16.4 | 97% | 93% |

- A 95% range should hold the truth 95 times out of 100. "Worst case" is the lowest of the 18 cases, for found matches.
- **Half and half** spends half of the checks on merged pairs and half on the rest, likely pairs first. For the share of right merges it is just as good as mergecheck. The gain is in the share of matches found, the harder number.
- **Random pairs** often give no answer. With 100 checks, no true match turned up in about 9 of 100 tries. Those tries are left out of its rows, which flatters it.

To repeat this: `bash scripts/fetch.sh`, then `uv run python scripts/study.py test 100` (about a minute).

## Limits

- The range on matches found stays wide: 47 points on average with 100 checks, 38 with 200.
- With 50 checks the range is too narrow in some cases. The tool says so below 100.
- It knows only the pairs in your list. A true match that never got into the list is not counted as missed.
- It needs a score for each pair, and a higher score must mean a match is more likely. It does not test this.
- It takes your answers as right.
- Measured only on shop products with simple matchers. These matchers are weak on this data. With a very good matcher the simple ways may do as well.

## Data

Product pairs from "Datasets for Supervised Matching in Clean-Clean Entity Resolution" by George Papadakis, CC BY 4.0. The repo holds only scores and yes or no labels for one case. See [DATA_LICENSES.md](DATA_LICENSES.md).

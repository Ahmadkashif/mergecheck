# Data sources

| Source | What is used | Licence | In this repo |
|---|---|---|---|
| George Papadakis, "Datasets for Supervised Matching in Clean-Clean Entity Resolution", https://doi.org/10.5281/zenodo.8164151 | Dn1 (Abt and Buy), Dn2 (Amazon and Google), Dn7 (Walmart and Amazon): product pairs with yes or no labels | Creative Commons Attribution 4.0, https://creativecommons.org/licenses/by/4.0/. The licence field of the record reads "cc-by-4.0" (https://zenodo.org/api/records/8164151) | Only `src/mergecheck/data/shops.csv`: for the 43,418 pairs of Dn7, a score I worked out and the label. No product text |

- Fetched on 2026-12-31, once, with a generic client name (`scripts/fetch.sh`).
- Changes made: the product text was turned into a score, then left out.
- `study/` holds only counts and averages.
- The pairs in the tests are synthetic.

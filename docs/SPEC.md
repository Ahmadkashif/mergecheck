# mergecheck: spec

**User.** Someone who joins records that a computer thinks are the same, such as products from two shops, and has no list of right answers.

## Acceptance criteria

1. Given scored pairs and the cut above which they are merged, it picks the pairs most worth checking by hand, in small rounds, and never the same one twice.
2. From the answers it estimates the share of merges that are right and the share of true matches that were found, each with a range, and the numbers of wrong merges and missed matches.
3. The range means what it says: in repeated tries on public data it holds the true value about 95 times out of 100.
4. It stops with a clear message if the answers do not belong to the pairs, the cut was changed half way, or an answer is missing.
5. Measured on product sets kept aside, against picking pairs at random and against a stronger simple way.

## Out of scope

Matching the records. True matches that are not in the list of pairs at all. Mistakes made by the person who checks.

# Status: done

- **Tests:** `23 passed` (`uv run pytest`)
- **Demo:** `uv run mergecheck demo`, about a second, offline

| Criterion | Evidence |
|---|---|
| 1. Picks pairs, never twice | `test_picks_are_new_and_as_many_as_asked`, `test_checks_go_to_both_sides_of_the_cut`, `test_choose_never_asks_for_more_than_there_is` |
| 2. Two shares, two counts, each with a range | `test_small_list_runs_out_and_the_answer_is_then_exact`, `test_no_match_found_below_the_cut_is_not_taken_as_none_missed`, `test_all_wrong_merges` |
| 3. The range holds the truth | `study/test.json`: 95% for matches found and 96% for right merges with 100 checks. `test_range_holds_the_truth_on_synthetic_pairs` |
| 4. Wrong use stops with a message | `test_empty_answer_stops_it`, `test_another_cut_stops_it`, `test_answers_from_other_pairs_and_doubles_stop_it`, `test_bad_lists` |
| 5. Compared on sets kept aside | `study/test.json`, README |

## Known gaps

- With 50 checks the range on matches found held the truth only 74% of the time in the worst case.
- The range on matches found stays wide.
- True matches missing from the list of pairs are not seen.
- Not tried with a strong matcher, or on anything but products.

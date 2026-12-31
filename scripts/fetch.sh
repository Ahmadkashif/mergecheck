#!/bin/bash
# Fetch the three product sets, about 22 MB, one at a time. Stops at the first refusal.
mkdir -p data
for d in Dn1 Dn2 Dn7; do
  [ -s data/$d.zip ] && continue
  curl -fsSL -A "dataset-fetch/0.1" -o data/$d.zip "https://zenodo.org/api/records/8164151/files/$d.zip/content" || { rm -f data/$d.zip; echo "stopped at $d"; exit 1; }
  sleep 2
done

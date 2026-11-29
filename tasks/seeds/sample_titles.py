#!/usr/bin/env python3
"""Stratified uniform sample of Wikipedia titles: equal quota per category group.

Usage: python3 sample_titles.py [wiki_titles.tsv] [N=60] [SEED=20261129]
Groups are visited in a seeded random order, one draw (without replacement, no
title repeated across groups) per group per round, until N titles are drawn.
With 18 groups and N=60 every group gets 3 and the first 6 in the order get 4.
"""
import csv, gzip, json, random, sys

path = sys.argv[1] if len(sys.argv) > 1 else "wiki_titles.tsv"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 60
SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 20261129

opener = gzip.open if path.endswith(".gz") else open
by_group = {}
with opener(path, "rt", encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
        by_group.setdefault(row["group"], []).append(row)

rng = random.Random(SEED)
groups = sorted(by_group)
for g in groups:                      # deterministic order before shuffling
    by_group[g].sort(key=lambda r: r["title"])
    rng.shuffle(by_group[g])
order = groups[:]
rng.shuffle(order)

picked, used = [], set()
while len(picked) < N:
    progressed = False
    for g in order:
        if len(picked) >= N:
            break
        while by_group[g]:
            r = by_group[g].pop()
            if r["title"] not in used:
                used.add(r["title"])
                picked.append(r)
                progressed = True
                break
    if not progressed:
        break

print(f"seed={SEED} n={len(picked)} groups={len(groups)}", file=sys.stderr)
with open("wiki_sample.jsonl", "w", encoding="utf-8") as out:
    for i, r in enumerate(picked):
        rec = {"n": i + 1, "wiki_title": r["title"], "wiki_category": r["group"],
               "source_category": r["source_category"], "depth": int(r["depth"])}
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f'{i+1:2d}\t{r["group"]}\t{r["title"]}\t[{r["source_category"]}, d{r["depth"]}]')

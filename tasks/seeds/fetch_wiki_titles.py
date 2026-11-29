#!/usr/bin/env python3
"""Download article titles from Wikipedia categories (subcategory recursion depth <= MAX_DEPTH).

Output: wiki_titles.tsv  with columns: group, root_category, depth, source_category, title
A "group" is one sampling stratum; some groups merge two closely related root categories.
"""
import json, sys, time, urllib.parse, urllib.request

API = "https://en.wikipedia.org/w/api.php"
UA = "CategorySampler/1.0 (generic research script; python-urllib)"
MAX_DEPTH = 2

GROUPS = {
    "Combinatorial optimization": ["Combinatorial optimization"],
    "NP-hard/NP-complete problems": ["NP-hard problems", "NP-complete problems"],
    "Unsolved problems in mathematics": ["Unsolved problems in mathematics"],
    "Abstract strategy games": ["Abstract strategy games"],
    "Combinatorial game theory": ["Combinatorial game theory"],
    "Packing problems": ["Packing problems"],
    "Graph invariants": ["Graph invariants"],
    "Cellular automata": ["Cellular automata"],
    "Lossless compression algorithms": ["Lossless compression algorithms"],
    "Heuristics/Metaheuristics": ["Heuristic algorithms", "Metaheuristics"],
    "Mathematical games/Recreational mathematics": ["Mathematical games", "Recreational mathematics"],
    "Coding theory": ["Coding theory"],
    "Tiling puzzles": ["Tiling puzzles"],
    "Scheduling algorithms": ["Scheduling algorithms", "Optimal scheduling"],
    "Integer sequences": ["Integer sequences"],
    "Extremal graph theory/Ramsey theory": ["Extremal graph theory", "Ramsey theory"],
    "Discrepancy theory": ["Discrepancy theory"],
    "Sorting algorithms": ["Sorting algorithms", "Sorting networks"],
}

def api(params):
    params = dict(params, format="json", formatversion="2", maxlag="5")
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(12):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            if "error" in data:
                raise RuntimeError(str(data["error"])[:200])
            return data
        except Exception as e:  # rate limit / lag / transient
            wait = 10 * (attempt + 1)
            print(f"  retry {attempt+1} after {wait}s: {str(e)[:120]}", file=sys.stderr)
            time.sleep(wait)
    raise SystemExit("API unreachable: " + url)

CACHE_PATH = "wiki_category_cache.json"  # resumable: one entry per fetched category
try:
    CACHE = json.load(open(CACHE_PATH, encoding="utf-8"))
except FileNotFoundError:
    CACHE = {}

def members(cat):
    if cat not in CACHE:
        CACHE[cat] = _members(cat)
        json.dump(CACHE, open(CACHE_PATH, "w", encoding="utf-8"))
    return CACHE[cat]

def _members(cat):
    pages, subcats, cont = [], [], {}
    while True:
        d = api({"action": "query", "list": "categorymembers", "cmtitle": "Category:" + cat,
                 "cmlimit": "500", "cmtype": "page|subcat", "cmprop": "title|type|ns", **cont})
        for m in d.get("query", {}).get("categorymembers", []):
            if m["type"] == "subcat":
                subcats.append(m["title"].split(":", 1)[1])
            elif m["ns"] == 0:
                pages.append(m["title"])
        time.sleep(1.0)
        if "continue" in d:
            cont = d["continue"]
        else:
            return pages, subcats

def main(out):
    rows = []
    for group, roots in GROUPS.items():
        seen_cats, seen_titles = set(), set()
        frontier = [(r, r, 0) for r in roots]
        while frontier:
            cat, root, depth = frontier.pop(0)
            if cat in seen_cats:
                continue
            seen_cats.add(cat)
            pages, subcats = members(cat)
            for t in pages:
                if t not in seen_titles:
                    seen_titles.add(t)
                    rows.append((group, root, depth, cat, t))
            if depth < MAX_DEPTH:
                frontier += [(s, root, depth + 1) for s in subcats]
        print(f"{group}: {len(seen_titles)} titles from {len(seen_cats)} categories", file=sys.stderr)
    with open(out, "w", encoding="utf-8") as f:
        f.write("group\troot_category\tdepth\tsource_category\ttitle\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    print(f"wrote {len(rows)} rows to {out}", file=sys.stderr)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "wiki_titles.tsv")

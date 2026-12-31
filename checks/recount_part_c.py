"""Independent recount of the Part C scores from the files kept in this repository.

It needs no language model, no key, no GCF download and none of the project's own code: only the standard library,
the 240 kept answers in reports/<snapshot>/part_c_answers/ and the comparison table part_c_pairs.csv, which holds for
every fact what was read, what GCF published on the day of the download and whether the two agree.

    python checks/recount_part_c.py reports/2026-12-28

1. Every value in the comparison table is traced to the kept answer it came from.
2. Every pair is judged again by separate code, with the rules as docs/PART_C_METHOD.md states them.
3. The scores by run and by field, the averages and the share of facts that stayed the same are counted again and
   compared with the published tables.

Not covered: whether a quote is on the cited page, because the page texts are not in the repository.
The exit code is 0 when everything agrees.
"""
import csv
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

folder = Path(sys.argv[1])
GOOD = ("agrees", "both none")
SETS, NUMBERS = ("countries", "result_areas"), ("direct_beneficiaries", "lifetime_co2_t")
problems, checked = [], 0


def table(name):
    with open(folder / name, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def same(what, mine, published, tolerance=0.0):
    global checked
    checked += 1
    if abs(float(mine) - float(published)) > tolerance:
        problems.append(f"{what}: recounted {mine}, published {published}")


def words(text):
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()
    return " ".join(re.findall(r"[a-z0-9]+", text.replace("&", " and ")))


def alike(a, b):
    a, b = words(a), words(b)
    return bool(a and b) and (a == b or SequenceMatcher(None, a, b).ratio() >= 0.9)


def judge(field, read, published):
    """The outcome for one pair, from the two values as they are written in the table."""
    if not read or not published:
        return "both none" if not read and not published else ("missing" if not read else "extra")
    if field in SETS:
        good = set(read.split("; ")) == set(published.split("; "))
    elif field in NUMBERS:
        a, b = (float(v.replace(",", "")) for v in (read, published))
        good = abs(a - b) <= 0.05 * abs(b)
    elif field == "gcf_funding":
        money = [(part.split(" ")[0], float(part.split(" ")[1].replace(",", ""))) for part in published.split("; ")]
        code, amount = read.split(" ")[0], float(read.split(" ")[1].replace(",", ""))
        good = any(code == c and abs(amount - v) <= 0.005 * v for c, v in money)
    elif field == "title":
        good = alike(read, published)
    elif field == "entity":                             # written in the table as "full name (short name)"
        full, short = re.match(r"(.*) \(([^()]*)\)$", published).groups()
        good = (alike(re.sub(r"\([^)]*\)", " ", read), full) or words(short) in words(read).split()
                or words(full) in words(read))
    else:
        good = words(read) == words(published)
    return "agrees" if good else "differs"


# 1. every value of the model in the table comes from the kept answer
answers, unreadable = {}, []
for path in sorted((folder / "part_c_answers").glob("*/run*/*.json")):
    record = json.loads(path.read_text(encoding="utf-8"))
    key = (f"model, {record['way']} pages", str(record["run"]), record["ref"])
    try:
        payload = json.loads(record["text"])
        answers[key] = payload.get("fields", payload)
    except ValueError:
        unreadable.append(path)
        answers[key] = {}
pairs = table("part_c_pairs.csv")
unused = 0
for row in pairs:
    if row["system"] == "rules":
        continue
    item = answers[(row["system"], row["run"], row["ref"])].get(row["field"])
    value = item.get("value") if isinstance(item, dict) else item
    given = value not in (None, "", [], {})
    checked += 1
    if row["extracted"] and not given:
        problems.append(f"{row['ref']} {row['field']} run {row['run']}: a value in the table, none in the answer")
    elif given and not row["extracted"]:
        unused += 1                                     # the answer holds something that is not a usable value
    elif given and row["field"] == "title" and words(str(value)) != words(row["extracted"]):
        problems.append(f"{row['ref']} title run {row['run']}: the table and the answer differ")

# 2. every pair judged again
for row in pairs:
    checked += 1
    outcome = judge(row["field"], row["extracted"], row["published"])
    if outcome != row["outcome"]:
        problems.append(f"{row['system']} {row['run']} {row['ref']} {row['field']}: judged {outcome}, table says "
                        f"{row['outcome']} ({row['extracted'][:60]!r} against {row['published'][:60]!r})")

# 3. the counts
by_run, by_field, values, shares = Counter(), Counter(), defaultdict(list), defaultdict(lambda: defaultdict(list))
totals = Counter()
for row in pairs:
    good = row["outcome"] in GOOD
    by_run[row["system"], row["set"], row["run"]] += good
    totals[row["system"], row["set"], row["run"]] += 1
    by_field[row["system"], row["run"], row["set"], row["field"]] += good
    values[row["system"], row["set"], row["ref"], row["field"]].append(row["extracted"])
for row in table("part_c_runs.csv"):
    key = (row["system"], row["set"], row["run"])
    same(f"agreeing pairs {key}", by_run[key], row["agree"])
    same(f"pairs {key}", totals[key], row["pairs"])
for row in table("part_c_scores.csv"):
    key = (row["system"], row["run"], row["set"], row["field"])
    same(f"field score {key}", by_field[key], int(row["agrees"]) + int(row["both none"]))
for row in table("part_c_consistency.csv"):
    mine = [v for (system, name, _, _), v in values.items() if (system, name) == (row["system"], row["set"])]
    same(f"same in every run {row['system']} {row['set']}", sum(len(set(v)) == 1 for v in mine), row["same_in_every_run"])
    same(f"values given {row['system']} {row['set']}", sum(x != "" for v in mine for x in v), row["values_given"])
average = {}
for (system, name, _), good in by_run.items():
    average.setdefault((system, name), []).append(good / totals[system, name, "0" if system == "rules" else "1"])
average = {key: sum(v) / len(v) for key, v in average.items()}
for row in table("part_c_differences.csv"):
    mine = average[row["system"], row["set"]] - average[row["compared_with"], row["set"]]
    same(f"difference {row['compared_with']} {row['set']}", mine, row["difference"], 1e-5)

print(f"kept answers read: {len(answers)} | unreadable, counted as no answer: {len(unreadable)} | "
      f"values that could not be used: {unused}")
for (system, name), value in sorted(average.items()):
    print(f"  {system}, {name}: {100 * value:.1f}% agreement, averaged over runs")
for problem in problems[:40]:
    print("  DIFFERENT:", problem)
print(f"{checked - len(problems)} of {checked} checks agree")
sys.exit(1 if problems else 0)

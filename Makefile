SNAPSHOT ?= 2026-12-28

.PHONY: install test part-a part-b check-b part-c-rules part-c-report metadata changes fixtures

install:
	python -m pip install -e ".[dev]"

test:
	python -m pytest

# tidy tables, checks and report for one download: make part-a SNAPSHOT=2026-12-28
part-a:
	python -m gcf_portfolio.part_a --snapshot $(SNAPSHOT)

# statistics, figures and report on the time from approval to first payment: make part-b SNAPSHOT=2026-12-28
part-b:
	python -m gcf_portfolio.part_b --snapshot $(SNAPSHOT)

# work the Part B statistics out again and compare them with the saved tables
check-b:
	python -m gcf_portfolio.part_b --snapshot $(SNAPSHOT) --check

# Part C without a model: page texts, rule-based baseline, scores and report
part-c-rules:
	python -m gcf_portfolio.part_c rules --snapshot $(SNAPSHOT)

# Part C scores and report again from the kept model answers
part-c-report:
	python -m gcf_portfolio.part_c report --snapshot $(SNAPSHOT)

# rewrite metadata/ from the code
metadata:
	python -c "from gcf_portfolio.part_a import write_metadata; write_metadata('metadata')"

# what changed between two downloads: make changes OLD=2026-12-28 NEW=2027-01-02
changes:
	python -m gcf_portfolio.changes --old data/$(OLD) --new data/$(NEW)

# rewrite the made-up test download
fixtures:
	python tests/fixtures/make_fixtures.py

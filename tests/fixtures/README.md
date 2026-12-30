# Test fixtures

`snapshot/` is a **made-up** download in the shape of the real one: a JSON file of nested project records and four
spreadsheets in which every cell is text. Nothing in it is Green Climate Fund data. The references (FP901 to FP909,
SAP903), names, amounts and dates are invented.

Most records carry a planted problem, so that each check can be shown to flag exactly the record it should and
nothing else. `make_fixtures.py` writes the files and says, record by record, which problem is planted where.
`tests/test_rules.py` lists what every check is expected to flag.

To change the fixtures, edit `make_fixtures.py` and run `python tests/fixtures/make_fixtures.py`.

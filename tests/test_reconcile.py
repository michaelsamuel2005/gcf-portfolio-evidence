"""The side-by-side comparison of the published lists gives the figures the made-up download was built to give."""
import pytest

from gcf_portfolio import reconcile

M = 1_000_000

# measure -> (value, note), each worked out by hand from tests/fixtures/make_fixtures.py
EXPECTED = {
    "Projects in the API file": (8, ""),
    "Projects in the Open Data Library's list": (8, ""),
    "Projects in both": (7, ""),
    "Projects in the API file only": (1, "Lapsed: 1"),                           # FP907
    "Projects in the Open Data Library's list only": (1, "FP909"),
    "GCF funding of all projects in the API file": (252 * M, "US dollar equivalents"),     # 10+100+9+20+60+30+15+8
    "GCF funding of the projects in both lists, from the API file": (237 * M, "US dollar equivalents"),   # less FP907
    "GCF funding in the Open Data Library's list": (242.5 * M, "US dollar equivalents"),   # 10+100+9.5+20+60+30+8+5
    "GCF funding in the country list": (237 * M, "US dollar equivalents"),                 # 10+30+30+40+9+28+60+10+20
    "GCF funding in the entity list": (245 * M, "US dollar equivalents"),                  # 10+100+9+20+60+31+15+0
    "Entities": (8, ""),
    "Entities whose number of approved projects equals their projects in the API file": (7, "of 8"),      # not MRE
    "Entities whose number of approved projects equals their projects in the Open Data Library's list": (5, "of 8"),
    "Entities whose GCF funding equals that of their projects in the API file": (7, "of 8"),              # not MA6
    "Entities whose GCF funding equals that of their projects in the Open Data Library's list": (4, "of 8"),
    "Entities named in project records but not in the entity list": (1, "1 projects"),                    # MXX
    "Countries": (10, ""),
    "Countries whose number of funded activities equals the projects in both lists that name them": (9, "of 10"),
    "Countries whose number of funded activities equals all projects in the API file that name them": (8, "of 10"),
    "Countries whose GCF funding equals the country amounts of the projects in both lists": (9, "of 10"),
    "Countries whose GCF funding equals the country amounts of all projects in the API file": (8, "of 10"),
    "Funding-line identifiers listed more than once": (1, "2 rows in 1 projects"),
    "Projects whose GCF funding lines do not add up to their GCF funding, all rows as listed": (2, ""),
    "Projects whose GCF funding lines do not add up to their GCF funding, every identifier counted once": (1, ""),
    "Rows in the Readiness export": (9, ""),
    "Financing in the Readiness export": (2_314_000, "US dollars"),          # 300+500+400+100+37+37+250+600+90 thousand
    "Readiness financing in the country list": (2_274_000, "US dollars"),    # 800+450+100+250+74+300+300 thousand
    "Financing of the rows that name a country outside the country list": (90_000, "Atlantis"),
    "Readiness grants in the country list, added up over countries": (10, ""),
    "Row-and-country pairs in the Readiness export, for countries in the list": (9, ""),
    "Countries whose number of Readiness grants equals the Readiness rows that name them": (9, "of 10"),  # not Ghana
}


@pytest.fixture(scope="module")
def comparison(tables):
    return reconcile.compare_sources(tables).set_index("measure")


def test_every_measure_is_expected(comparison):
    assert set(comparison.index) == set(EXPECTED)
    assert comparison.index.is_unique


@pytest.mark.parametrize("measure", sorted(EXPECTED))
def test_each_measure_has_the_value_worked_out_by_hand(comparison, measure):
    value, note = EXPECTED[measure]
    assert comparison.loc[measure, "value"] == pytest.approx(value)
    assert comparison.loc[measure, "note"] == note

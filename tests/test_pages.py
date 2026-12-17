"""Every dashboard page in every mode renders without an exception, and the
table export offers exactly the columns shown. Page tests need the real
database and are skipped without it (e.g. in CI)."""

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
needs_db = pytest.mark.skipif(not (ROOT / "data/processed/cricket.db").is_file(),
                              reason="real database not built")


def _open(page: str) -> AppTest:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    at.run()
    if page != "home":
        at.switch_page(f"dashboard/{page}.py")
        at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


@needs_db
@pytest.mark.parametrize("page,key,value", [
    ("compare", "cmp_mode", "Bowlers"),
    ("phases", "ph_role", "Bowling"),
    ("explorer", "ex_mode", "Bowlers"),
])
def test_second_mode_renders(page, key, value):
    at = _open(page)
    at.segmented_control(key=key).set_value(value).run()
    assert not at.exception, [e.value for e in at.exception]


@needs_db
def test_overview_search_opens_the_profile():
    at = _open("home")
    picked = at.selectbox(key="home_find").value
    [b for b in at.button if b.label == "Open profile"][0].click().run()
    assert not at.exception
    assert at.selectbox(key="prof_player").value == picked


@needs_db
def test_profile_links_to_the_batting_page():
    at = _open("profile")
    shown = at.selectbox(key="prof_player").value
    [b for b in at.button if b.label == "Full batting record"][0].click().run()
    assert not at.exception
    assert at.selectbox(key="bat_player").value == shown


def test_table_export_has_the_shown_columns():
    def app():
        import pandas as pd
        from src.dashboard.common import table
        df = pd.DataFrame({"name": ["A"], "runs": [10], "hidden": [1]})
        table(df, {"name": "Player", "runs": "Runs"}, download="t")

    at = AppTest.from_function(app).run()
    assert not at.exception
    shown = at.dataframe[0].value
    assert list(shown.columns) == ["Player", "Runs"]
    from src.dashboard.common import to_csv
    assert to_csv(shown).decode("utf-8-sig").splitlines() == ["Player,Runs", "A,10"]
    assert isinstance(shown, pd.DataFrame)

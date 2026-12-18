from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_preferences_page_defaults_override_and_reset():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=170).run()
    app.segmented_control[0].set_value("Preferences").run()
    assert not app.exception
    assert list(app.dataframe[0].value.index) == ["Model"]                       # untouched: model only
    assert [b for b in app.button if b.label == "Run central count"][0].disabled
    model_seats = app.dataframe[0].value.loc["Model"].to_dict()
    [c for c in app.checkbox if c.key == "pref_on_GRN_ALP_ON"][0].check().run()
    [s for s in app.slider if s.key == "pref_GRN_ALP_ON"][0].set_value(78.0).run()
    [b for b in app.button if b.label == "Run central count"][0].click().run()
    assert not app.exception
    seats = app.dataframe[0].value
    assert list(seats.index) == ["Model", "Scenario", "Change"]
    assert seats.loc["Scenario", "One Nation"] > model_seats["One Nation"]       # weaker Greens flow helps One Nation
    assert seats.loc["Change"].sum() == 0
    [b for b in app.button if b.label == "Reset to model"][0].click().run()
    assert list(app.dataframe[0].value.index) == ["Model"]
    assert app.dataframe[0].value.loc["Model"].to_dict() == model_seats

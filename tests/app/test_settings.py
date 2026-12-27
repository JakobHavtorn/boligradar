from datetime import date
from decimal import Decimal
from pathlib import Path

from boligradar.app.settings import (
    ADDRESS_KEY_FILE,
    DATA_FOLDER_VARIABLE,
    SETTINGS_FILE,
    data_folder,
    load_settings,
    read_address_key,
)
from boligradar.app.source_list import enabled_sources
from boligradar.costs.financing import LoanTerms, PurchaseRates
from boligradar.costs.maintenance import MaintenanceRates
from boligradar.sources.edc import Edc
from boligradar.sources.estate import Estate
from boligradar.sources.home import HomeAgent
from boligradar.sources.nybolig import Nybolig


def test_first_start_writes_settings_that_the_user_can_edit(tmp_path):
    folder = tmp_path / "data"
    assert len(load_settings(folder).people) == 2
    (folder / SETTINGS_FILE).write_text('people = ["A", "B", "C"]')
    assert load_settings(folder).people == ["A", "B", "C"]


def test_the_file_and_the_program_have_the_same_defaults(tmp_path):
    assert load_settings(tmp_path).maintenance == MaintenanceRates()
    assert load_settings(tmp_path).purchase == PurchaseRates()
    assert load_settings(tmp_path).loan == LoanTerms(interest_rate_entered=date.today())


def test_an_edited_rate_counts(tmp_path):
    (tmp_path / SETTINGS_FILE).write_text("[maintenance]\nhouse_per_m2 = 120.5")
    assert load_settings(tmp_path).maintenance.house_per_m2 == Decimal("120.5")


def test_an_older_file_without_the_tax_limit_uses_the_limit_of_a_couple(tmp_path):
    (tmp_path / SETTINGS_FILE).write_text("[loan]\ntax_rate = 33.6")
    assert load_settings(tmp_path).loan.tax_deduction == "couple"


def test_the_data_folder_can_move(monkeypatch, tmp_path):
    monkeypatch.delenv(DATA_FOLDER_VARIABLE, raising=False)
    repository = Path(__file__).parents[2]
    assert not data_folder().is_relative_to(repository)
    monkeypatch.setenv(DATA_FOLDER_VARIABLE, str(tmp_path / "a"))
    assert data_folder() == tmp_path / "a"
    assert data_folder(tmp_path / "b") == tmp_path / "b"


def test_each_source_has_a_switch_beside_its_terms(tmp_path):
    sources = enabled_sources(load_settings(tmp_path))
    assert (list(sources.indexes), list(sources.readers)) == (["danbolig", "home"], ["Nybolig", "EDC"])
    text = (tmp_path / SETTINGS_FILE).read_text()
    assert HomeAgent.terms.result in text.partition("[sources.home]")[2]
    assert Nybolig.terms.result in text.partition("[sources.Nybolig]")[2]
    assert Edc.terms.result in text.partition("[sources.EDC]")[2]
    everything = ["danbolig", "home", "Nybolig", "EDC"]
    for name in ("home", "Nybolig", "EDC"):
        left = [one for one in everything if one != name]
    assert (list(sources.indexes), list(sources.readers)) == (["danbolig", "home"], ["Nybolig", "Estate"])
    text = (tmp_path / SETTINGS_FILE).read_text()
    assert HomeAgent.terms.result in text.partition("[sources.home]")[2]
    assert Nybolig.terms.result in text.partition("[sources.Nybolig]")[2]
    assert Estate.terms.result in text.partition("[sources.Estate]")[2]
    for name, left in (
        ("home", ["danbolig", "Nybolig", "Estate"]),
        ("Nybolig", ["danbolig", "home", "Estate"]),
        ("Estate", ["danbolig", "home", "Nybolig"]),
    ):
        (tmp_path / SETTINGS_FILE).write_text(f"[sources.{name}]\nenabled = false")
        sources = enabled_sources(load_settings(tmp_path))
        assert [*sources.indexes, *sources.readers] == left


def test_the_address_key_has_its_own_file(tmp_path):
    load_settings(tmp_path)
    assert read_address_key(tmp_path) is None
    (tmp_path / ADDRESS_KEY_FILE).write_text(" key \n")
    assert read_address_key(tmp_path) == "key"
    assert "key" not in (tmp_path / SETTINGS_FILE).read_text()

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
from boligradar.sources.danbolig import Danbolig
from boligradar.sources.edc import Edc
from boligradar.sources.estate import Estate
from boligradar.sources.home import HomeAgent
from boligradar.sources.lokalbolig import LokalBolig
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
    indexes = {"danbolig": Danbolig, "home": HomeAgent}
    readers = {"Nybolig": Nybolig, "Estate": Estate, "EDC": Edc, "LokalBolig": LokalBolig}
    on = {*indexes, *readers} - {"EDC"}
    file = tmp_path / SETTINGS_FILE

    def names():
        found = enabled_sources(load_settings(tmp_path))
        return {*found.indexes, *found.readers}

    assert names() == on
    text = file.read_text()
    for name, source in (indexes | readers).items():
        block = text.partition(f"[sources.{name}]\n")[2].partition("\n[")[0]
        assert source.terms.result in block
        assert f"\nenabled = {str(name in on).lower()}\n" in block
        file.write_text(f"[sources.{name}]\nenabled = false")
        assert names() == on - {name}
        file.write_text(f"[sources.{name}]\nenabled = true")
        assert names() == on | {name}


def test_an_older_file_without_a_switch_for_edc_leaves_it_off(tmp_path):
    (tmp_path / SETTINGS_FILE).write_text('people = ["A"]')
    assert "EDC" not in enabled_sources(load_settings(tmp_path)).readers


def test_the_address_key_has_its_own_file(tmp_path):
    load_settings(tmp_path)
    assert read_address_key(tmp_path) is None
    (tmp_path / ADDRESS_KEY_FILE).write_text(" key \n")
    assert read_address_key(tmp_path) == "key"
    assert "key" not in (tmp_path / SETTINGS_FILE).read_text()

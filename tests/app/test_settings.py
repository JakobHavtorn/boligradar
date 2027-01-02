from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from boligradar.app.collecting.source_list import enabled_sources
from boligradar.app.reading.sign_ins import LocalSignIns
from boligradar.app.storage.settings import (
    DATA_FOLDER_VARIABLE,
    REGISTER_KEY_FILE,
    SETTINGS_FILE,
    ModelSettings,
    data_folder,
    load_settings,
    read_register_key,
)
from boligradar.costs.financing import EXAMPLE, EXAMPLE_RATES, SETTINGS, LoanSettings, PurchaseRates
from boligradar.costs.maintenance import MaintenanceRates
from boligradar.extraction.opencode import OpenCode
from boligradar.model import LoanType
from boligradar.sources.all_sources import INDEXES, READERS


def test_first_start_writes_settings_that_the_user_can_edit(tmp_path):
    folder = tmp_path / "data"
    assert len(load_settings(folder).people) == 2
    (folder / SETTINGS_FILE).write_text('people = ["A", "B", "C"]')
    assert load_settings(folder).people == ["A", "B", "C"]


def test_the_file_and_the_program_have_the_same_defaults(tmp_path):
    assert load_settings(tmp_path).maintenance == MaintenanceRates()
    assert load_settings(tmp_path).purchase == PurchaseRates()
    loan = load_settings(tmp_path).loan
    assert loan == LoanSettings()
    assert {one.source for one in loan.rates.values()} == {EXAMPLE}  # Nobody has entered a rate yet.


def test_the_settings_say_how_many_homes_the_model_reads_at_once(tmp_path):
    settings = load_settings(tmp_path)
    assert settings.model.readings_at_once == 3
    text = (tmp_path / SETTINGS_FILE).read_text(encoding="utf-8")
    assert "# How many homes the model may read at the same time, while it is on" in text
    assert "readings_at_once = 3" in text
    with pytest.raises(ValidationError):
        ModelSettings(readings_at_once=0)
    with pytest.raises(ValidationError):
        ModelSettings(readings_at_once=11)


def test_an_edited_rate_counts(tmp_path):
    (tmp_path / SETTINGS_FILE).write_text("[maintenance]\nhouse_per_m2 = 120.5")
    assert load_settings(tmp_path).maintenance.house_per_m2 == Decimal("120.5")


def test_an_older_file_without_the_tax_limit_uses_the_limit_of_a_couple(tmp_path):
    (tmp_path / SETTINGS_FILE).write_text("[loan]\ntax_rate = 33.6")
    assert load_settings(tmp_path).loan.tax_deduction == "couple"


def test_an_older_file_with_one_rate_gives_it_to_its_own_type(tmp_path):
    old = '[loan]\ntype = "f5"\ninterest_rate = 3.5\ninterest_rate_entered = 2026-03-01\n'
    old += "contribution_rate = 0.7"
    (tmp_path / SETTINGS_FILE).write_text(old)
    loan = load_settings(tmp_path).loan
    assert loan.rates_of(LoanType.F5) == EXAMPLE_RATES[LoanType.F5].model_copy(
        update={
            "interest_rate": Decimal("3.5"),
            "contribution_rate": Decimal("0.7"),
            "entered": date(2026, 3, 1),
            "source": SETTINGS,
        }
    )
    assert loan.rates_of(LoanType.FIXED) == EXAMPLE_RATES[LoanType.FIXED]
    assert loan.interest_only_years == 0


def test_a_type_that_the_file_gives_comes_from_the_settings(tmp_path):
    (tmp_path / SETTINGS_FILE).write_text("[loan.rates.f3]\ninterest_rate = 2.9")
    loan = load_settings(tmp_path).loan
    f3 = loan.rates_of(LoanType.F3)
    assert (f3.interest_rate, f3.contribution_rate, f3.entered, f3.source) == (
        Decimal("2.9"),
        EXAMPLE_RATES[LoanType.F3].contribution_rate,
        None,
        SETTINGS,
    )
    assert loan.rates_of(LoanType.F5).source == EXAMPLE


def test_each_type_has_its_own_rates_and_their_source(tmp_path):
    rates = '[loan.rates.destr]\ninterest_rate = 2.1\nentered = 2026-12-30\nsource = "A lender"'
    (tmp_path / SETTINGS_FILE).write_text(rates)
    destr = load_settings(tmp_path).loan.rates_of(LoanType.DESTR)
    assert (destr.interest_rate, destr.contribution_rate, destr.source) == (
        Decimal("2.1"),
        Decimal(1),
        "A lender",
    )


def test_the_data_folder_can_move(monkeypatch, tmp_path):
    monkeypatch.delenv(DATA_FOLDER_VARIABLE, raising=False)
    repository = Path(__file__).parents[2]
    assert not data_folder().is_relative_to(repository)
    monkeypatch.setenv(DATA_FOLDER_VARIABLE, str(tmp_path / "a"))
    assert data_folder() == tmp_path / "a"
    assert data_folder(tmp_path / "b") == tmp_path / "b"


def test_each_source_has_a_switch_beside_its_terms(tmp_path):
    indexes, readers = INDEXES, READERS
    on = {*indexes, *readers} - {"EDC"}
    file = tmp_path / SETTINGS_FILE

    def names():
        found = enabled_sources(load_settings(tmp_path))
        return {*found.indexes, *found.readers}

    assert names() == on
    text = file.read_text()
    for name, source in (indexes | readers).items():
        key = name if name.isalpha() and name.isascii() else f'"{name}"'
        block = text.partition(f"[sources.{key}]\n")[2].partition("\n[")[0]
        assert source.terms.result in block
        assert f"\nenabled = {str(name in on).lower()}\n" in block
        file.write_text(f"[sources.{key}]\nenabled = false")
        assert names() == on - {name}
        file.write_text(f"[sources.{key}]\nenabled = true")
        assert names() == on | {name}


def test_an_older_file_without_a_switch_for_edc_leaves_it_off(tmp_path):
    (tmp_path / SETTINGS_FILE).write_text('people = ["A"]')
    assert "EDC" not in enabled_sources(load_settings(tmp_path)).readers


def test_the_address_key_has_its_own_file(tmp_path):
    load_settings(tmp_path)
    assert read_register_key(tmp_path) is None
    (tmp_path / REGISTER_KEY_FILE).write_text(" key \n")
    assert read_register_key(tmp_path) == "key"
    assert "key" not in (tmp_path / SETTINGS_FILE).read_text()


@pytest.mark.parametrize(
    ("reading", "assistant", "is_good"),
    [
        ("openai/small", "openai/large", True),
        ("openai/small", "other/large", False),  # The user allows one account.
        ("claude-haiku-5-5", "claude-opus-5-5", False),
    ],
)
def test_opencode_needs_models_of_one_provider(reading, assistant, is_good):
    named = {"harness": "opencode", "reading": reading, "assistant": assistant}
    if is_good:
        found = LocalSignIns(ModelSettings.model_validate(named)).usual()
        assert isinstance(found.harness, OpenCode)
        assert (found.reading, found.assistant) == (reading, assistant)
    else:
        with pytest.raises(ValueError, match="must name one provider"):
            ModelSettings.model_validate(named)

"""The data folder and the settings that the user can edit."""

from __future__ import annotations

import os
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path

import platformdirs
from pydantic import BaseModel, ConfigDict

from boligradar.costs.financing import LoanTerms, PurchaseRates
from boligradar.costs.maintenance import MaintenanceRates
from boligradar.sources.danbolig import Danbolig
from boligradar.sources.edc import Edc
from boligradar.sources.estate import Estate
from boligradar.sources.home import HomeAgent
from boligradar.sources.lokalbolig import LokalBolig
from boligradar.sources.nybolig import Nybolig

DATA_FOLDER_VARIABLE = "BOLIGRADAR_DATA"
SETTINGS_FILE = "settings.toml"
DATABASE_FILE = "boligradar.sqlite3"
MAP_FILE = "denmark.pmtiles"
ADDRESS_KEY_FILE = "dataforsyningen-key"

TEMPLATE = """\
# Settings for Boligradar. This file stays on this computer. Restart Boligradar after a change.

# The people in the household. Ratings refer to these names.
people = ["Person 1", "Person 2"]

# Each source of homes has a switch. The terms that we looked for, and what we found, stand beside it.
[sources.danbolig]
# Finds homes from many agents, and reads the pages of the homes that danbolig sells.
# Checked {danbolig.checked}. {danbolig.result}
enabled = true

[sources.home]
# Finds homes from many agents, and reads the pages of the homes that the chain home sells.
# Checked {home.checked}. {home.result}
enabled = true

[sources.Nybolig]
# Reads the pages of the homes that the chain Nybolig sells. danbolig and home find these homes.
# Checked {nybolig.checked}. {nybolig.result}
enabled = true

[sources.Estate]
# Reads the pages of the homes that the chain Estate sells. danbolig and home find these homes.
# Checked {estate.checked}. {estate.result}
enabled = true

[sources.EDC]
# Reads the pages of the homes that the chain EDC sells. danbolig and home find these homes.
# Checked {edc.checked}. {edc.result}
# It is off until you decide. Set it to true to read these pages.
enabled = false

[sources.LokalBolig]
# Reads the pages of the homes that the chain LokalBolig sells. danbolig and home find these homes.
# Checked {lokalbolig.checked}. {lokalbolig.result}
enabled = true

# What it costs to keep a home in repair, in kr. per m² of living area per year. This is an estimate.
# There is no official rate. The defaults are our own. They are set so that a home of 90 m² from about 1970
# costs 12,000 to 18,000 kr. per year, which is what Bolius advised for such a home:
# https://www.bolius.dk/hvor-meget-boer-vi-hensaette-til-vedligeholdelse-90-m2-sommerhus-der-benyttes-som-helaarsbolig-97781
[maintenance]
house_per_m2 = {maintenance.house_per_m2}
# Lower than a house, because a terraced house shares its walls. This is our assumption.
terraced_house_per_m2 = {maintenance.terraced_house_per_m2}
# The inside of an apartment. The association pays for the building through its fee, which is a part of the
# owner cost. The rate is what Bolius sets aside per m² for the inside of a home, in a text of October 2022:
# https://www.bolius.dk/hvad-kan-bedst-betale-sig-eje-leje-eller-andel-94674
# Bolius also counts 7,500 kr. per year for a new kitchen and bathroom, and 125 kr. per m² for large projects
# that the fee does not cover, such as a new roof. We leave out both. This is our assumption.
apartment_per_m2 = {maintenance.apartment_per_m2}
# For houses: after this many years, each year of age adds to the rate, up to a maximum. Our assumption too.
new_for_years = {maintenance.new_for_years}
per_year_of_age = {maintenance.per_year_of_age}
most_for_age = {maintenance.most_for_age}
# The age to use when the build year is unknown.
assumed_age = {maintenance.assumed_age}

# The loan that a new search uses. Rates are in percent. A search can change the first four.
# These are examples, not market rates. Enter the rates of today, and the date.
[loan]
# fixed, f5, f3 or f1
type = "{loan.type}"
term_years = {loan.term_years}
interest_rate = {loan.interest_rate}
# The tax value of interest and bidrag, up to a yearly limit. Above the limit it is 8 points lower.
# 33.6 is close to the average of 2026. Yours depends on your municipality and church tax.
tax_rate = {loan.tax_rate}
# "couple": the limit is 100,000 kr. per year, for a married couple. "one_person": it is 50,000 kr.
# Personskatteloven section 11: https://danskelove.dk/personskatteloven/11
tax_deduction = "{loan.tax_deduction}"
interest_rate_entered = {today}
# Bidrag to the mortgage institution.
contribution_rate = {loan.contribution_rate}
# The bank loan covers what the mortgage may not: the part above 80% of the price.
bank_interest_rate = {loan.bank_interest_rate}
bank_term_years = {loan.bank_term_years}

# What it costs to buy a home, in kr. and percent.
[purchase]
# Tinglysningsafgiftsloven section 4, LBK 307 of 13 March 2025: https://www.retsinformation.dk/api/pdf/247797
deed_tax_fixed = {purchase.deed_tax_fixed}
deed_tax_rate = {purchase.deed_tax_rate}
# Rate from 1 January 2026, per loan. A tax that an earlier owner paid can lower it, and we do not know that.
# https://skat.dk/erhverv/afgifter-paa-varer-og-ydelser-punktafgifter/nyhedsbrev-afgifter/tinglysningsafgift-ny-afgiftssats-pr-1-januar-2026
mortgage_tax_fixed = {purchase.mortgage_tax_fixed}
mortgage_tax_rate = {purchase.mortgage_tax_rate}
# The rest are prices, so no official source exists. They are the examples of Bolius:
# https://www.bolius.dk/omkostninger-ved-at-koebe-bolig-18145
loan_fees = {purchase.loan_fees}
bank_loan_fee = {purchase.bank_loan_fee}
# Kurtage and kursskæring, in percent of the mortgage.
trading_rate = {purchase.trading_rate}
lawyer = {purchase.lawyer}
survey = {purchase.survey}
"""


# Their terms restrict automated use, so each user decides first.
_OFF_UNTIL_CHOSEN = {Edc.name}


class SourceSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    people: list[str] = []
    sources: dict[str, SourceSettings] = {}
    maintenance: MaintenanceRates = MaintenanceRates()
    loan: LoanTerms = LoanTerms()
    purchase: PurchaseRates = PurchaseRates()

    def is_enabled(self, source: str) -> bool:
        chosen = self.sources.get(source)
        return chosen.enabled if chosen else source not in _OFF_UNTIL_CHOSEN


def data_folder(chosen: Path | None = None) -> Path:
    """The folder for all local data: `chosen`, then the environment variable, then the system's default."""
    if chosen is not None:
        return chosen.expanduser()
    if from_environment := os.environ.get(DATA_FOLDER_VARIABLE):
        return Path(from_environment).expanduser()
    return platformdirs.user_data_path("boligradar", appauthor=False)


def load_settings(folder: Path) -> Settings:
    """Read the settings file, and write one with defaults and comments if there is none."""
    file = folder / SETTINGS_FILE
    if not file.exists():
        folder.mkdir(parents=True, exist_ok=True)
        file.write_text(_default_text(), encoding="utf-8")
    return Settings.model_validate(tomllib.loads(file.read_text(encoding="utf-8"), parse_float=Decimal))


def read_address_key(folder: Path) -> str | None:
    """The key for the address register. It has its own file, so that the settings hold no secret."""
    file = folder / ADDRESS_KEY_FILE
    return (file.read_text(encoding="utf-8").strip() or None) if file.exists() else None


def _default_text() -> str:
    defaults = Settings()
    return TEMPLATE.format(
        danbolig=Danbolig.terms,
        home=HomeAgent.terms,
        nybolig=Nybolig.terms,
        lokalbolig=LokalBolig.terms,
        edc=Edc.terms,
        estate=Estate.terms,
        maintenance=defaults.maintenance,
        loan=defaults.loan,
        purchase=defaults.purchase,
        today=date.today(),
    )

"""The data folder and the settings that the user can edit."""

from __future__ import annotations

import os
import re
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal, Self

import platformdirs
from pydantic import BaseModel, ConfigDict, Field, model_validator

from boligradar.costs.financing import LoanSettings, PurchaseRates
from boligradar.costs.heating import HeatingRates
from boligradar.costs.maintenance import MaintenanceRates
from boligradar.costs.owner_cost import FixedCosts
from boligradar.sources import local_plans
from boligradar.sources.all_sources import INDEXES, READERS
from boligradar.sources.base import Source
from boligradar.sources.edc import Edc

DATA_FOLDER_VARIABLE = "BOLIGRADAR_DATA"
SETTINGS_FILE = "settings.toml"
DATABASE_FILE = "boligradar.sqlite3"
MAP_FILE = "denmark.pmtiles"
ROADS_FOLDER = "roads"
REGISTER_KEY_FILE = "datafordeler-key"
DATAFORSYNINGEN_TOKEN_FILE = "dataforsyningen-token"
OVERLAYS_FOLDER = "overlays"  # the kept copies of the tiles and shapes of the map

TEMPLATE = """\
# Settings for Boligradar. This file stays on this computer. Restart Boligradar after a change.

# The people in the household. A trip names them, and the page offers their names for an assessment.
people = ["Person 1", "Person 2"]

# Each source of homes has a switch. The terms that we looked for, and what we found, stand beside it.
{sources}

# The documents of the local plans at the homes that fit your searches. Boligradar gets one at a time, with at
# least 10 seconds between two. The site refuses programs in its robots.txt. So switch this on only when the
# authority behind Plandata.dk allows it for you.
[sources."{local_plans.NAME}"]
enabled = false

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

# What heating and hot water cost. This is an estimate for normal use, and families differ a lot.
# Kilowatt-hours of heat per m² of living area per year, for a house. The energy label says what a building
# needs in theory. These are what homes with each label really used, because the two differ. SBi measured
# 135,000 houses, and those with label G used 182 kWh, and not 349:
# https://vbn.aau.dk/ws/portalfiles/portal/626902650/SBi_2016-09_3udg.pdf
# That was in 2012. We multiply by 0.68, to get to the use of a typical house in 2017 to 2023. It was 107 kWh,
# or 13.4 MWh for 125 m². An apartment used 97 kWh, which is 91% of that: https://ens.dk/media/6560/download
[heating.use]
label_a2020 = {heating.use.label_a2020}
label_a2015 = {heating.use.label_a2015}
label_a2010 = {heating.use.label_a2010}
label_a = {heating.use.label_a}
label_b = {heating.use.label_b}
label_c = {heating.use.label_c}
label_d = {heating.use.label_d}
label_e = {heating.use.label_e}
label_f = {heating.use.label_f}
label_g = {heating.use.label_g}
# For a home without a known label. We read these from figure 4 of Energistyrelsen, so they are less exact.
built_until_1960 = {heating.use.built_until_1960}
built_until_1980 = {heating.use.built_until_1980}
built_until_2000 = {heating.use.built_until_2000}
built_later = {heating.use.built_later}
# For a home without a known label and build year.
typical = {heating.use.typical}
apartment_share = {heating.use.apartment_share}

# Prices in kr. per kWh of heat, with tax, and a fixed amount per year.
# District heating is the average of the country in August 2026. Your company can cost half or twice as much,
# and its website has the price: https://forsyningstilsynet.dk/analyser-og-tal/forbrugerpriser/fjernvarmepriser
[heating.district]
per_kwh = {heating.district.per_kwh}
yearly = {heating.district.yearly}
yearly_in_apartment = {heating.district.yearly_in_apartment}

# The others are what Bolius calculated for a house that needs 18,100 kWh, with the average prices of the
# 12 months until November 2026. The yearly amount is service. Read on 28 December 2026:
# https://www.bolius.dk/det-koster-de-forskellige-opvarmningsformer-887
# Air to water with radiators. The electricity for the heat pump is in it, and other electricity is not.
[heating.heat_pump]
per_kwh = {heating.heat_pump.per_kwh}
yearly = {heating.heat_pump.yearly}

[heating.gas]
per_kwh = {heating.gas.per_kwh}
yearly = {heating.gas.yearly}

[heating.oil]
per_kwh = {heating.oil.per_kwh}
yearly = {heating.oil.yearly}

[heating.electric]
per_kwh = {heating.electric.per_kwh}
yearly = {heating.electric.yearly}

# Wood pellets.
[heating.solid]
per_kwh = {heating.solid.per_kwh}
yearly = {heating.solid.yearly}

# What a house costs its owner beside the taxes and the heating, in kr. per year. Boligradar uses this only
# to estimate the owner cost (ejerudgift) of a house whose listing does not state it.
[owner_cost]
# The middle of the prices in the test of Forbrugerrådet Tænk in January 2025: 5,152 to 8,629 kr. for a house.
insurance = {owner_cost.insurance}
# Refuse, chimney sweep, and the association of a road or an area. This is our assumption. With it, the
# estimate fits what agents state for most houses.
other = {owner_cost.other}

# The loan that a new search uses. Rates are in percent. A search can change the type, the years, the tax
# value, and the interest rate of its type.
[loan]
# fixed, f5, f3, f1, destr or cibor
type = "{loan.type}"
term_years = {loan.term_years}
# Years without repayment (afdragsfrihed), at most 10. 0 means none.
interest_only_years = {loan.interest_only_years}
# The tax value of interest and bidrag, up to a yearly limit. Above the limit it is 8 points lower.
# 33.6 is close to the average of 2026. Yours depends on your municipality and church tax.
tax_rate = {loan.tax_rate}
# "couple": the limit is 100,000 kr. per year, for a married couple. "one_person": it is 50,000 kr.
# Personskatteloven section 11: https://danskelove.dk/personskatteloven/11
tax_deduction = "{loan.tax_deduction}"
# The bank loan covers what the mortgage may not: the part above 80% of the price.
bank_interest_rate = {loan.bank_interest_rate}
bank_term_years = {loan.bank_term_years}

# The rates of each loan type: the interest rate, the bidrag, and the bidrag without repayment. A short
# rate (destr, cibor) is the reference rate plus the margin of the lender.
# The numbers below are examples, not market rates, and the page says so. To enter the rates of a type,
# remove the # before its lines, and enter the rates of today, the date, and who gave them. A search can
# also enter its own interest rate on the page.
{loan_rates}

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

# What to look for around a home.
[surroundings]
# The distance in metres within which a proposed local plan counts as nearby. After a change, the homes get
# it as they are checked again, which takes up to a week.
proposals_within = {surroundings.proposals_within}

# The language model that reads listings and answers questions. It is off until you switch it on, on the page
# under "Model". That page also shows which account gets the data. You can choose another account and other
# models there. That choice counts in place of the program, the folder and the models below.
[model]
# The program that runs the model, which must be on this computer: "claude-code" or "opencode".
harness = "{model.harness}"
# The folder with the sign-in of that program. Empty is its usual one. Set it when you have several accounts,
# such as one of your own and one of your employer. For Claude Code, it is what CLAUDE_CONFIG_DIR names. The
# page finds folders such as "~/.claude-personal" by itself.
# For opencode, it is a folder with an "opencode.json" that describes providers of your own, such as a model
# on this computer. Empty is "~/.config/opencode". The sign-ins of `opencode auth login` work without it.
config_folder = "{model.config_folder}"
# The model that reads homes, and the one that answers your questions. For opencode, name the provider
# too, such as "openai/gpt-5". Both must have the same provider, because you allow one account.
reading = "{model.reading}"
assistant = "{model.assistant}"
# How many homes the model may read by itself each day, while it is on: the best scores of all searches first.
# When it reaches that, a button on the page allows as many again for the day. A number that you choose on the
# page, under "Model", counts in place of this one.
readings_per_day = {model.readings_per_day}
# How many homes the model may read at the same time, while it is on: their photos download while it
# reads another home. Each source still sees one home at a time, one request after the other, with the
# pause. The page can change this number under "Model"; this one counts until then.
readings_at_once = {model.readings_at_once}
# How many fetched local plans the model may read by itself each day, while it is on. Homes with the same plan
# and the same rules share one reading. The documents that you add do not count: it reads all of them.
plans_per_day = {model.plans_per_day}
# How many photos of a home the model gets at most, for the facts that no text states. 0 sends none.
# Boligradar gets them from the site of the agent, one each 3 seconds.
photos_per_home = {model.photos_per_home}

# Boligradar keeps copies of your data in the folder "backups", beside this file. See docs/backups.md.
[backup]
# A second folder for the same copies, such as one that iCloud keeps, or one on another disk. It must exist.
# The copies have your searches, budgets, notes and documents in them. Empty means no second folder.
second_folder = ""
"""


# Their terms restrict automated use, so each user decides first.
_OFF_UNTIL_CHOSEN = {Edc.name, local_plans.NAME}


class SourceSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


class SurroundingsSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposals_within: Annotated[int, Field(ge=1, le=5_000)] = 500  # metres


# How many homes the model may read at the same time. The bounds count for the settings and the page.
AT_ONCE = Annotated[int, Field(ge=1, le=10)]


# Homes that a model may read by itself in a day. The same bounds stand in the SQL of the table
# `readings_per_day`.
ReadingsPerDay = Annotated[int, Field(ge=0, le=2_000)]


class ModelSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    harness: Literal["claude-code", "opencode"] = "claude-code"
    config_folder: str = ""
    reading: str = "claude-haiku-5-5"
    assistant: str = "claude-opus-5-5"
    readings_per_day: ReadingsPerDay = 50
    readings_at_once: AT_ONCE = 3
    plans_per_day: Annotated[int, Field(ge=0, le=500)] = 50
    photos_per_home: Annotated[int, Field(ge=0, le=40)] = 40

    @model_validator(mode="after")
    def _names_one_provider(self) -> Self:
        if self.harness == "opencode":
            names = [one.split("/", 1) for one in (self.reading, self.assistant)]
            if any(len(one) < 2 for one in names) or names[0][0] != names[1][0]:
                raise ValueError(
                    'with opencode, "reading" and "assistant" must name one provider and a model, '
                    'such as "openai/gpt-5"'
                )
        return self


class BackupSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    second_folder: str = ""

    @property
    def second(self) -> Path | None:
        return Path(self.second_folder).expanduser() if self.second_folder.strip() else None


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    people: list[str] = []
    sources: dict[str, SourceSettings] = {}
    maintenance: MaintenanceRates = MaintenanceRates()
    heating: HeatingRates = HeatingRates()
    owner_cost: FixedCosts = FixedCosts()
    loan: LoanSettings = LoanSettings()
    purchase: PurchaseRates = PurchaseRates()
    surroundings: SurroundingsSettings = SurroundingsSettings()
    model: ModelSettings = ModelSettings()
    backup: BackupSettings = BackupSettings()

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


def read_register_key(folder: Path) -> str | None:
    """The key for the public registers. It has its own file, so that the settings hold no secret."""
    file = folder / REGISTER_KEY_FILE
    return (file.read_text(encoding="utf-8").strip() or None) if file.exists() else None


def read_dataforsyningen_token(folder: Path) -> str | None:
    """The token for the aerial photos. It has its own file, of the key of Datafordeler."""
    file = folder / DATAFORSYNINGEN_TOKEN_FILE
    return (file.read_text(encoding="utf-8").strip() or None) if file.exists() else None


def _switches() -> str:
    """A table for each source, with its terms and its switch."""
    indexes = [
        _switch(one, f"Finds homes from many agents, and reads the pages of the homes that {name} sells.")
        for name, one in INDEXES.items()
    ]
    readers = [
        _switch(one, f"Reads the pages of the homes that {name} sells. danbolig and home find these homes.")
        for name, one in READERS.items()
    ]
    return "\n\n".join(indexes + readers)


def _switch(source: type[Source], task: str) -> str:
    name, terms = source.name, source.terms
    is_on = name not in _OFF_UNTIL_CHOSEN
    key = name if re.fullmatch(r"[A-Za-z0-9_-]+", name) else f'"{name}"'
    lines = [f"[sources.{key}]", f"# {task}", f"# Checked {terms.checked}. {terms.result}"]
    if not is_on:
        lines.append("# It is off until you decide. Set it to true to read these pages.")
    return "\n".join([*lines, f"enabled = {str(is_on).lower()}"])


def _loan_rates(loan: LoanSettings) -> str:
    """A table for each type, left out with `#`, so that its rates stay examples until the user enters
    them."""
    tables = [
        f"# [loan.rates.{loan_type}]\n"
        f"# interest_rate = {rates.interest_rate}\n"
        f"# contribution_rate = {rates.contribution_rate}\n"
        f"# interest_only_contribution_rate = {rates.interest_only_contribution_rate}\n"
        f"# entered = {date.today()}\n"
        f'# source = "the name of the lender"'
        for loan_type, rates in loan.rates.items()
    ]
    return "\n\n".join(tables)


def _default_text() -> str:
    defaults = Settings()
    return TEMPLATE.format(
        sources=_switches(),
        local_plans=local_plans,
        maintenance=defaults.maintenance,
        heating=defaults.heating,
        owner_cost=defaults.owner_cost,
        loan=defaults.loan,
        loan_rates=_loan_rates(defaults.loan),
        purchase=defaults.purchase,
        surroundings=defaults.surroundings,
        model=defaults.model,
        today=date.today(),
    )

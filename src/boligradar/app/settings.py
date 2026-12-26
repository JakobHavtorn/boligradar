"""The data folder and the settings that the user can edit."""

from __future__ import annotations

import os
import tomllib
from decimal import Decimal
from pathlib import Path

import platformdirs
from pydantic import BaseModel, ConfigDict

from boligradar.costs.maintenance import MaintenanceRates
from boligradar.sources.danbolig import Danbolig

DATA_FOLDER_VARIABLE = "BOLIGRADAR_DATA"
SETTINGS_FILE = "settings.toml"
DATABASE_FILE = "boligradar.sqlite3"

TEMPLATE = """\
# Settings for Boligradar. This file stays on this computer. Restart Boligradar after a change.

# The people in the household. Ratings refer to these names.
people = ["Person 1", "Person 2"]

# Each source of homes has a switch. The terms that we looked for, and what we found, stand beside it.
[sources.danbolig]
# Checked {terms.checked}. {terms.result}
enabled = true

# What it costs to keep a home in repair, in kr. per m² of living area per year. This is an estimate.
# There is no official rate. The defaults are our own. They are set so that a home of 90 m² from about 1970
# costs 12,000 to 18,000 kr. per year, which is what Bolius advised for such a home:
# https://www.bolius.dk/hvor-meget-boer-vi-hensaette-til-vedligeholdelse-90-m2-sommerhus-der-benyttes-som-helaarsbolig-97781
[maintenance]
house_per_m2 = {maintenance.house_per_m2}
# Lower than a house, because a terraced house shares its walls. This is our assumption.
terraced_house_per_m2 = {maintenance.terraced_house_per_m2}
# After this many years, each year of age adds to the rate, up to a maximum. Our assumption too.
new_for_years = {maintenance.new_for_years}
per_year_of_age = {maintenance.per_year_of_age}
most_for_age = {maintenance.most_for_age}
# The age to use when the build year is unknown.
assumed_age = {maintenance.assumed_age}
"""


class SourceSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    people: list[str] = []
    sources: dict[str, SourceSettings] = {}
    maintenance: MaintenanceRates = MaintenanceRates()

    def is_enabled(self, source: str) -> bool:
        return self.sources.get(source, SourceSettings()).enabled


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
        file.write_text(
            TEMPLATE.format(terms=Danbolig.terms, maintenance=MaintenanceRates()), encoding="utf-8"
        )
    return Settings.model_validate(tomllib.loads(file.read_text(encoding="utf-8"), parse_float=Decimal))

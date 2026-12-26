"""The data folder and the settings that the user can edit."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

import platformdirs
from pydantic import BaseModel, ConfigDict

from boligradar.sources.danbolig import Danbolig

DATA_FOLDER_VARIABLE = "BOLIGRADAR_DATA"
SETTINGS_FILE = "settings.toml"
DATABASE_FILE = "boligradar.sqlite3"

TEMPLATE = """\
# Settings for Boligradar. This file stays on this computer.

# The people in the household. Ratings refer to these names.
people = ["Person 1", "Person 2"]

# Each source of homes has a switch. The terms that we looked for, and what we found, stand beside it.
[sources.danbolig]
# Checked {terms.checked}. {terms.result}
enabled = true
"""


class SourceSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    people: list[str] = []
    sources: dict[str, SourceSettings] = {}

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
        file.write_text(TEMPLATE.format(terms=Danbolig.terms), encoding="utf-8")
    return Settings.model_validate(tomllib.loads(file.read_text(encoding="utf-8")))

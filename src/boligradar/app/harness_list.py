"""Chooses the harness that the settings name."""

from pathlib import Path

from boligradar.app.settings import ModelSettings
from boligradar.extraction.claude_code import ClaudeCode
from boligradar.extraction.harness import Harness
from boligradar.extraction.opencode import OpenCode


def harness_of(settings: ModelSettings) -> Harness:
    folder = Path(settings.config_folder).expanduser() if settings.config_folder else None
    match settings.harness:
        case "claude-code":
            return ClaudeCode(folder)
        case "opencode":
            return OpenCode(settings.reading.partition("/")[0], folder)

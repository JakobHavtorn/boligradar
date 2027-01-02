"""The keys of the sentences that the server sends, against the texts of the page.

The page holds every sentence in both languages (ADR 0001). The type check of the page fails when a key
is missing; this test names the key that is missing, so that the mistake is easy to see.
"""

import re
from pathlib import Path

import pytest

from boligradar.model import TextKey

PAGE = Path(__file__).parents[1] / "web" / "src" / "texts"


@pytest.mark.parametrize("language", ["en.ts", "da.ts"])
@pytest.mark.parametrize("key", list(TextKey))
def test_the_page_holds_each_key_in_both_languages(language: str, key: TextKey) -> None:
    texts = (PAGE / language).read_text(encoding="utf-8")
    # The formatter writes a key without quotes when it is a name of its own.
    quoted = f'"{key.value}":' in texts
    bare = re.search(rf"^\s*{re.escape(key.value)}:", texts, re.M) is not None
    assert quoted or bare, f"{language} lacks the key {key.value}"


@pytest.mark.parametrize("language", ["en.ts", "da.ts"])
def test_the_page_holds_no_key_that_the_server_does_not_send(language: str) -> None:
    """A key that the server never sends shows a copy-paste mistake in the texts."""
    texts = (PAGE / language).read_text(encoding="utf-8")
    server = texts.index("const server")
    end = texts.index("\n};", server)
    keys = {
        found.group(1)
        for line in texts[server:end].splitlines()
        if (found := re.match(r'\s*"?([a-z0-9_.]+)"?\s*:', line))
    }
    assert keys == {one.value for one in TextKey}

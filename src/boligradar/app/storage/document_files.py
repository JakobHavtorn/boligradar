"""Keeps the PDF files that the user adds, and reads their pages."""

from __future__ import annotations

import io
import shutil
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from boligradar.extraction.documents import Page
from boligradar.extraction.harness import Picture
from boligradar.model import Sentence, TextKey, in_english, sentence

DOCUMENTS_FOLDER = "documents"
PDF = "application/pdf"
_MOST_OF_PAGE = 0.6
_LONGEST_SIDE = 1_400  # pixels of a picture of a page, so that small letters stay readable
# The library must not run in two threads at once, not even for two files.
_LOCK = threading.Lock()


class NotReadable(Exception):
    """This is no PDF file that we can open. `why` is a sentence for the user."""

    def __init__(self, why: Sentence) -> None:
        super().__init__(in_english(why))
        self.why = why


class DocumentFiles:
    """One file for each document, by its id."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def path(self, document_id: int) -> Path:
        return self._folder / f"{document_id}.pdf"

    def save(self, document_id: int, data: bytes | Path) -> None:
        """A file that is here already takes no more space, because no file ever changes."""
        self._folder.mkdir(parents=True, exist_ok=True)
        # The file names people, so only this user can read it.
        self._folder.chmod(0o700)
        path = self.path(document_id)
        if isinstance(data, bytes):
            path.write_bytes(data)
            return
        try:
            path.hardlink_to(data)
        except OSError:  # Not every disk can have two names for one file.
            shutil.copyfile(data, path)

    def delete(self, document_id: int) -> None:
        self.path(document_id).unlink(missing_ok=True)

    def pages(self, document_id: int) -> list[Page]:
        """The text of each page. Raises NotReadable."""
        with _opened(self.path(document_id)) as document:
            found = []
            for at in range(len(document)):
                page = document[at]
                found.append(Page(at + 1, _text(page), _is_scan(page)))
            return found

    def draw(self, document_id: int, page: int) -> Picture:
        """A picture of a page, from 1. Raises NotReadable."""
        with _opened(self.path(document_id)) as document:
            if not 1 <= page <= len(document):
                raise NotReadable(sentence(TextKey.ERROR_NO_SUCH_PAGE))
            shown = document[page - 1]
            image = shown.render(scale=_LONGEST_SIDE / max(shown.get_size())).to_pil()
            out = io.BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=80)
            return Picture(out.getvalue(), "image/jpeg")


def count_pages(data: bytes | Path) -> int:
    """Raises NotReadable."""
    with _opened(data) as document:
        return len(document)


def first_page_text(data: bytes | Path) -> str:
    """The text of page 1. Empty for a scan. Raises NotReadable."""
    with _opened(data) as document:
        return _text(document[0]) if len(document) else ""


def has_text(data: bytes) -> bool:
    """Whether any page has text. The pages of an old document can be only pictures. Raises NotReadable."""
    with _opened(data) as document:
        return any(_text(document[at]).strip() for at in range(len(document)))


@contextmanager
def _opened(source: Path | bytes) -> Iterator[Any]:
    with _LOCK:
        try:
            document = pdfium.PdfDocument(source)
        except FileNotFoundError as error:
            raise NotReadable(sentence(TextKey.ERROR_FILE_GONE)) from error
        except pdfium.PdfiumError as error:
            raise NotReadable(sentence(TextKey.ERROR_NOT_A_PDF)) from error
        try:
            yield document
        except pdfium.PdfiumError as error:
            raise NotReadable(sentence(TextKey.ERROR_BROKEN_PAGE)) from error
        finally:
            document.close()


def _is_scan(page: Any) -> bool:
    """Whether pictures cover most of the page."""
    width, height = page.get_size()
    covered = 0.0
    for one in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = one.get_bounds()
        covered += max(0.0, right - left) * max(0.0, top - bottom)
    return bool(covered > _MOST_OF_PAGE * width * height)


def _text(page: Any) -> str:
    text: str = page.get_textpage().get_text_bounded()
    # The library gives this sign for a hyphen at the end of a line.
    return text.replace("\r\n", "\n").replace("\ufffe\n", "").replace("\ufffe", "-")

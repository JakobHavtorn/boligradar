"""A site with invented photos."""

import io

from PIL import Image

from boligradar.app.reading.photo_desk import PhotoDesk
from boligradar.app.storage.home_store import now
from boligradar.app.storage.photo_files import PHOTOS_FOLDER, PhotoFiles
from boligradar.app.storage.photo_store import PhotoStore


def image(size=(3000, 2000), form="JPEG", mode="RGB", **settings) -> bytes:
    file = io.BytesIO()
    Image.new(mode, size).save(file, form, **settings)
    return file.getvalue()


class PhotoSite:
    """Gives the same photo for each address, or the answer that a test sets for it."""

    def __init__(self):
        self.asked = []
        self.answers = {}

    def __call__(self, _):
        return self

    def download(self, url):
        self.asked.append(url)
        answer = self.answers.get(url, image())
        if isinstance(answer, Exception):
            raise answer
        return answer


def photo_desk(database, site=None, limit=12, clock=now):
    files = PhotoFiles(database.folder / PHOTOS_FOLDER, site or PhotoSite(), clock)
    return PhotoDesk(PhotoStore(database), files, limit, clock)

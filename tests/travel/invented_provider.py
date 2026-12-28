"""Geofabrik, but invented."""

import httpx2

from boligradar.travel.geofabrik import SOURCE

DAY_FILE = "https://download.geofabrik.de/europe/denmark/denmark-260102.osm.pbf"


def provider(content, cut=None, asked=None):
    """Gives the file as Geofabrik does. With `cut`, the first answer stops after that many bytes."""

    def answer(request):
        if asked is not None:
            asked.append((str(request.url), request.headers.get("Range")))
        if str(request.url) == SOURCE:
            return httpx2.Response(302, headers={"Location": DAY_FILE})
        start = int(request.headers.get("Range", "bytes=0-")[6:-1])
        body = content[start:]
        headers = {"Content-Length": str(len(body))}
        if cut and start == 0:
            body = body[:cut]
        return httpx2.Response(206 if start else 200, headers=headers, stream=httpx2.ByteStream(body))

    return httpx2.MockTransport(answer)

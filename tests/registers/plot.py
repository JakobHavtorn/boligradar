"""An invented home with a plot of 40 m by 40 m, and the protected nature around it."""

from tests.registers.fake_datafordeler import FakeDatafordeler
from tests.registers.map_answers import SITE, MapAnswers, square

from boligradar.registers.coordinates import to_metres

HOUSE = SITE.model_copy(update={"register_id": "house", "is_house_number": True})
EAST, NORTH = to_metres(*SITE.point)


def surface(east_by, size, parcel="p", status="Gældende"):
    """The outline of a parcel, a square from so many metres east of the home."""
    [[ring]] = square(east_by, size)["coordinates"]
    corners = ", ".join(f"{x} {y}" for x, y in ring)
    return {"jordstykkeLokalId": parcel, "status": status, "geometri": {"wkt": f"POLYGON (({corners}))"}}


def area(east_by, code=6, size=20, status=3):
    entry = {"Objekt_id": f"{east_by}/{code}", "Natyp_kode": code, "Statuskode": status}
    return {**entry, "geometry": square(east_by, size)}


def stream(east_by, status=3):
    line = [[EAST + east_by, NORTH - 100], [EAST + east_by, NORTH + 100]]
    return {"Statuskode": status, "geometry": {"type": "MultiLineString", "coordinates": [line]}}


def ask(register, areas=(), streams=(), *, land="p", surfaces=None, **tables):
    """The answer about the home, and the protected maps with their questions. The plot goes to the east."""
    parcel = {"ejerlavLokalId": "d", "registreretAreal": 1600, "samletFastEjendomLokalId": "7"}
    service = FakeDatafordeler(
        {
            "DAR_Husnummer": [{"id_lokalId": "house", "jordstykke": land}],
            "MAT_Jordstykke": [
                {"id_lokalId": one, "matrikelnummer": one, "status": "Gældende", **parcel} for one in "pq"
            ],
            "MAT_Lodflade": [surface(0, 40)] if surfaces is None else surfaces,
            **tables,
        }
    ).service
    maps = MapAnswers(bes_naturtyper=areas, bes_vandloeb=streams)
    [answer] = register(service, maps.service).lookup([HOUSE])
    return answer, maps

"""An invented bus line on an invented road of 6 km, as GTFS. It lies where Denmark has a field."""

import zipfile

NORTH = 56.050
FIRST_DAY, LAST_DAY = "20270101", "20271231"


def at(km):
    """A point on the road, `km` from its west end. A degree of longitude is about 62 km here."""
    return (9.500 + km / 62.2, NORTH)


# The road has a junction at each stop, because Valhalla joins a stop to the nearest junction.
BUS_ROAD = [
    ([at(km / 4) for km in range(first, last + 1)], {"highway": "residential"})
    for first, last in ((0, 4), (4, 20), (20, 24))
]
START, END = at(0.5), at(5.5)  # 0.5 km on foot to the first stop, and from the last
BUSES = [("08:10", "08:16"), ("08:40", "08:46"), ("09:10", "09:16")]  # from km 1 to km 5, on weekdays


def write_timetables(file, buses=BUSES):
    lines = {
        "agency.txt": "agency_id,agency_name,agency_url,agency_timezone\n"
        "A,Invented Bus,https://example.org,Europe/Copenhagen\n",
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\n"
        f"S1,One,{at(1)[1]},{at(1)[0]}\nS5,Five,{at(5)[1]},{at(5)[0]}\n",
        "routes.txt": "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R,A,7,Along the road,3\n",
        "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,"
        f"start_date,end_date\nWK,1,1,1,1,1,0,0,{FIRST_DAY},{LAST_DAY}\n",
        "calendar_dates.txt": "service_id,date,exception_type\nWK,20270105,2\n",  # no bus on one Tuesday
        "trips.txt": "route_id,service_id,trip_id\n" + "".join(f"R,WK,T{i}\n" for i in range(len(buses))),
        "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        + "".join(
            f"T{i},{leave}:00,{leave}:00,S1,1\nT{i},{arrive}:00,{arrive}:00,S5,2\n"
            for i, (leave, arrive) in enumerate(buses)
        ),
    }
    with zipfile.ZipFile(file, "w") as archive:
        for name, text in lines.items():
            archive.writestr(name, text)

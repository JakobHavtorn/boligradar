"""A tiny invented town in the form of OpenStreetMap. It lies where Denmark has a field."""

import osmium
from osmium.osm.mutable import Node, Way

WEST, EAST, NORTH = (9.500, 56.000), (9.532, 56.000), (9.532, 56.009)  # 2 km and then 1 km
ISLAND = (9.900, 56.000)  # a road of its own, without a bridge
HARBOUR = (9.950, 56.000)  # a ferry goes from here to the end of the road on the island
SEA = (3.500, 56.500)


def square(middle, half):
    east, north = middle
    return [(east + x * half, north + y * half) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]


def write_roads(file, places=None, outlines=()):
    """Writes the town. `places` has tags by point, and `outlines` has lines of points with their tags."""
    header = osmium.io.Header()
    header.set("osmosis_replication_timestamp", "2026-01-02T20:21:00Z")
    roads = [
        ([WEST, (9.516, 56.000), EAST], {"highway": "residential"}),
        ([EAST, NORTH], {"highway": "residential"}),
        ([ISLAND, (9.910, 56.000)], {"highway": "residential"}),
        ([HARBOUR, (9.960, 56.000)], {"highway": "residential"}),
        ([(9.910, 56.000), HARBOUR], {"route": "ferry", "motor_vehicle": "yes", "bicycle": "yes"}),
    ]
    lines = [*roads, *outlines]
    points = dict.fromkeys(point for line, _ in lines for point in line) | (places or {})
    numbers = {point: number for number, point in enumerate(points, 1)}
    with osmium.SimpleWriter(str(file), header=header, overwrite=True) as writer:
        for point, number in numbers.items():
            writer.add_node(Node(id=number, location=point, tags=points[point] or {}, version=1))
        for number, (line, tags) in enumerate(lines, 1):
            writer.add_way(Way(id=number, nodes=[numbers[one] for one in line], tags=tags, version=1))

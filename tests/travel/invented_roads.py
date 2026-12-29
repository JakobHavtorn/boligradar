"""A tiny invented town in the form of OpenStreetMap. It lies where Denmark has a field."""

import osmium
from osmium.osm.mutable import Node, Way

WEST, EAST, NORTH = (9.500, 56.000), (9.532, 56.000), (9.532, 56.009)  # 2 km and then 1 km
ISLAND = (9.900, 56.000)  # a road of its own, without a bridge
HARBOUR = (9.950, 56.000)  # a ferry goes from here to the end of the road on the island
SEA = (3.500, 56.500)


def write_roads(file, *extra):
    """Writes the town, and anything `extra`."""
    header = osmium.io.Header()
    header.set("osmosis_replication_timestamp", "2026-01-02T20:21:00Z")
    nodes = [WEST, (9.516, 56.000), EAST, NORTH, ISLAND, (9.910, 56.000), HARBOUR, (9.960, 56.000)]
    with osmium.SimpleWriter(str(file), header=header, overwrite=True) as writer:
        for number, place in enumerate(nodes, 1):
            writer.add_node(Node(id=number, location=place, version=1))
        for one in extra:
            if isinstance(one, Node):
                writer.add_node(one)
        for number, refs in enumerate([[1, 2, 3], [3, 4], [5, 6], [7, 8]], 1):
            tags = {"highway": "residential", "name": f"Prøvevej {number}"}
            writer.add_way(Way(id=number, nodes=refs, tags=tags, version=1))
        ferry = {"route": "ferry", "motor_vehicle": "yes", "foot": "yes", "bicycle": "yes"}
        writer.add_way(Way(id=99, nodes=[6, 7], tags=ferry, version=1))
        for one in extra:
            if isinstance(one, Way):
                writer.add_way(one)

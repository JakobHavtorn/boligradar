import zipfile
from datetime import date

import pytest
from tests.travel.invented_timetables import write_timetables

from boligradar.travel.timetables import TimetableError, read_timetable


def test_the_weekday_is_the_next_normal_one_with_the_most_departures(tmp_path):
    file = tmp_path / "GTFS.zip"
    write_timetables(file)
    found = read_timetable(file, "changed", date(2027, 1, 1))
    assert (found.first, found.last) == (date(2027, 1, 1), date(2027, 12, 31))
    assert found.weekday == date(
        2027, 1, 6
    )  # Tuesday 5 January has no bus, and Mondays and Fridays count not
    assert read_timetable(file, "changed", date(2027, 6, 1)).weekday == date(2027, 6, 2)


def test_timetables_that_end_before_the_next_weekday_are_too_old(tmp_path):
    file = tmp_path / "GTFS.zip"
    write_timetables(file)
    with pytest.raises(TimetableError, match="Download newer ones"):
        read_timetable(file, "changed", date(2027, 12, 30))


def test_a_file_that_is_no_timetable_says_so(tmp_path):
    file = tmp_path / "GTFS.zip"
    file.write_bytes(b"no zip")
    with pytest.raises(TimetableError, match="form"):
        read_timetable(file, "changed", date(2027, 1, 1))
    with zipfile.ZipFile(file, "w") as archive:
        archive.writestr("agency.txt", "agency_id\n")
    with pytest.raises(TimetableError, match=r"lacks stops\.txt"):
        read_timetable(file, "changed", date(2027, 1, 1))

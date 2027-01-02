"""The table of contact addresses holds every agent whose pages we read."""

from datetime import date

from boligradar.sources.all_sources import INDEXES, READERS
from boligradar.sources.contacts import CONTACTS, contact_email


def test_every_agent_that_reads_a_page_has_an_entry_in_the_table():
    assert sorted(CONTACTS) == sorted({*READERS, *INDEXES})


def test_each_entry_names_a_general_address_the_page_that_it_comes_from_and_the_day_of_the_check():
    for agent, contact in sorted(CONTACTS.items()):
        assert contact.address is None or "@" in contact.address, agent
        assert contact.page.startswith("https://"), agent
        assert contact.checked == date(2027, 1, 2), agent
        assert contact.result, agent


def test_an_agent_outside_the_table_has_no_address():
    assert contact_email("Eksempelmægleren") is None  # the invented chain of the demo
    assert contact_email(None) is None

from datetime import date

import pytest

from checkin_parser import CheckInValues
from checkin_store import CheckInRecord, CheckInStore


def test_save_and_retrieve_one_record():
    store = CheckInStore(":memory:")
    store.save(date(2026, 1, 1), CheckInValues(4, 3, 7, 5))

    records = store.all_records()

    assert len(records) == 1
    assert records[0].day == date(2026, 1, 1)
    assert records[0].mood == 4
    assert records[0].physical == 3
    assert records[0].sleep_hours == 7
    assert records[0].productivity == 5


def test_saving_same_day_twice_upserts():
    store = CheckInStore(":memory:")
    store.save(date(2026, 1, 1), CheckInValues(4, 3, 7, 5))
    store.save(date(2026, 1, 1), CheckInValues(1, 1, 1, 1))

    records = store.all_records()

    assert len(records) == 1
    assert records[0].mood == 1


def test_records_returned_sorted_by_day():
    store = CheckInStore(":memory:")
    store.save(date(2026, 1, 3), CheckInValues(4, 3, 7, 5))
    store.save(date(2026, 1, 1), CheckInValues(4, 3, 7, 5))
    store.save(date(2026, 1, 2), CheckInValues(4, 3, 7, 5))

    days = [record.day for record in store.all_records()]

    assert days == [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]


def test_persists_to_disk_across_reopen(tmp_path):
    db_path = tmp_path / "test.db"

    store = CheckInStore(db_path)
    store.save(date(2026, 1, 1), CheckInValues(4, 3, 7, 5))
    store.close()

    reopened = CheckInStore(db_path)
    records = reopened.all_records()
    reopened.close()

    assert records == [
        CheckInRecord(date(2026, 1, 1), 4, 3, 7, 5, records[0].recorded_at)
    ]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

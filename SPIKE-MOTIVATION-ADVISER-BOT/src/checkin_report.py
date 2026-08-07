import os
import sys

from dotenv import load_dotenv

from checkin_store import CheckInStore
from checkin_tracker import build_report, format_report


def main() -> None:
    load_dotenv()
    db_path = sys.argv[1] if len(sys.argv) > 1 else os.getenv("CHECKIN_DB_PATH", "checkins.db")
    store = CheckInStore(db_path)
    print(format_report(build_report(store.all_records())))
    store.close()


if __name__ == "__main__":
    main()

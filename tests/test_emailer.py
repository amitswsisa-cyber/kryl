from datetime import datetime

from kryl.config import EmailConfig
from kryl.emailer import Emailer


def test_email_subject_includes_timestamp_for_new_threads():
    emailer = Emailer(EmailConfig(subject_template="KRYL AI Brief - {timestamp}"))

    first = emailer.build_subject(datetime(2026, 5, 1, 14, 30))
    second = emailer.build_subject(datetime(2026, 5, 1, 14, 31))

    assert first == "KRYL AI Brief - 2026-05-01 14:30"
    assert second == "KRYL AI Brief - 2026-05-01 14:31"
    assert first != second

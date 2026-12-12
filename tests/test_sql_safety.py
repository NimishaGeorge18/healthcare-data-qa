import pytest

from app.sql_safety import UnsafeSQLError, check_sql_is_safe


def test_select_is_allowed():
    assert check_sql_is_safe("SELECT * FROM patients;") == "SELECT * FROM patients"


def test_drop_is_blocked():
    with pytest.raises(UnsafeSQLError):
        check_sql_is_safe("DROP TABLE patients")
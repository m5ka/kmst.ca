from datetime import date

import pytest

from citizenship import citizen_id as cid


@pytest.mark.parametrize(
    "dob, prefix",
    [
        (date(1899, 12, 31), "999231"),
        (date(1990, 5, 17), "900517"),
        (date(2004, 2, 29), "042229"),
        (date(2150, 1, 1), "504101"),
        (date(2201, 7, 9), "016709"),
    ],
)
def test_century_encoding_round_trips(dob, prefix):
    citizen_id = cid.build(dob, 1234)
    assert citizen_id.startswith(prefix + "1234")
    assert cid.decode_date(citizen_id) == dob
    assert cid.is_valid(citizen_id)


def test_check_digit_uses_pesel_weights():
    # Known-valid PESEL 44051401359 (date 1944-05-14); same weights and formula.
    assert cid.check_digit("4405140135") == 9


@pytest.mark.parametrize(
    "value",
    [
        "",
        "123",
        "900517123A0",
        "9005171234 ",
        "90131712340",  # month 13 is invalid in every century
        "90023012345",  # 30 February
    ],
)
def test_invalid_ids(value):
    assert not cid.is_valid(value)


def test_bad_check_digit_rejected():
    good = cid.build(date(1990, 5, 17), 42)
    bad = good[:10] + str((int(good[10]) + 1) % 10)
    assert not cid.is_valid(bad)


def test_out_of_range_year_cannot_be_encoded():
    with pytest.raises(ValueError):
        cid.encode_date(date(1799, 1, 1))


def test_normalise_strips_separators():
    assert cid.normalise(" 900517-1234 5 ") == "90051712345"


def test_generate_skips_taken_ids():
    dob = date(2000, 1, 1)
    taken = set()

    def is_taken(c):
        return c in taken

    first = cid.generate(dob, is_taken)
    taken.add(first)
    second = cid.generate(dob, is_taken)
    assert first != second
    assert cid.decode_date(second) == dob

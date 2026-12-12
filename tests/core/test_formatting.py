from trussiology.core.formatting import num, sci


def test_sci():
    assert sci(8.28e-4) == "8.28 × 10⁻⁴"
    assert sci(-1.81e-4) == "−1.81 × 10⁻⁴"
    assert sci(0) == "0"


def test_num_plain_and_sci():
    assert num(-1228) == "−1228"
    assert num(-60.2) == "−60.2"
    assert num(8.28e-4) == "8.28 × 10⁻⁴"
    assert num(12345) == "1.23 × 10⁴"
    assert num(0) == "0"


def test_parse_round_trip():
    from trussiology.core.formatting import parse_num

    assert parse_num("−1.81 × 10⁻⁴") == -1.81e-4
    assert parse_num("3e7") == 3e7
    assert parse_num("1,228") == 1228

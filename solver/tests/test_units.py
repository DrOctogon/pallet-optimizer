from palletopt_solver.units import kg, mm, q, qw


def test_q_inch_exact():
    assert q(25.4) == 25_400
    assert q(1219.2) == 1_219_200
    assert q(0.254) == 254


def test_qw_exact_multiples():
    assert qw(2.2) == 2_200_000
    assert qw(22.0) == 22_000_000
    assert 10 * qw(2.2) == qw(22.0)


def test_back():
    assert mm(406_400) == 406.4
    assert kg(9_979_032) == 9.979032

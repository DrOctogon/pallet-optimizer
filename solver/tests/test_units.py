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


def test_q_floor_never_rounds_a_limit_up():
    from palletopt_solver.units import q_floor

    assert q_floor(400.9375) == 400_937  # q() gives 400_938: above the limit
    assert q_floor(1422.3995) == 1_422_399
    assert q_floor(543.999) == 543_999  # float noise (543998.99999...) is not floored away
    assert q_floor(1219.2) == q(1219.2)
    assert q_floor(0.0) == 0


def test_qw_floor_never_rounds_a_limit_up():
    from palletopt_solver.units import qw_floor

    assert qw_floor(19.9999995) == 19_999_999  # qw() gives 20_000_000
    assert qw_floor(997.9032) == qw(997.9032)
    assert qw_floor(2.2) == qw(2.2)

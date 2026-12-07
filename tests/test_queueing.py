import pytest

from supply_chain.queueing import erlang_b, erlang_c, min_servers, mmc_metrics, simulate_sorter


def test_mm1_textbook_values():
    # M/M/1 with lambda = 1, mu = 2: rho = 0.5, Lq = rho^2 / (1 - rho) = 0.5, L = 1, W = 1.
    m = mmc_metrics(1.0, 2.0, 1)
    assert m.utilization == pytest.approx(0.5)
    assert m.p_wait == pytest.approx(0.5)
    assert m.queue_length == pytest.approx(0.5)
    assert m.wait_in_queue == pytest.approx(0.5)
    assert m.in_system == pytest.approx(1.0)
    assert m.time_in_system == pytest.approx(1.0)


def test_mm2_textbook_values():
    # M/M/2 with lambda = 2, mu = 3: P0 = 1/2, C = 1/6, Lq = 1/12, Wq = 1/24, L = 3/4, W = 3/8.
    m = mmc_metrics(2.0, 3.0, 2)
    assert m.p_wait == pytest.approx(1 / 6)
    assert m.queue_length == pytest.approx(1 / 12)
    assert m.wait_in_queue == pytest.approx(1 / 24)
    assert m.in_system == pytest.approx(3 / 4)
    assert m.time_in_system == pytest.approx(3 / 8)


def test_erlang_tables():
    # Offered load 2 Erlangs on 3 servers: Erlang B = 4/19, Erlang C = 4/9.
    assert erlang_b(2.0, 3) == pytest.approx(4 / 19)
    assert erlang_c(2.0, 1.0, 3) == pytest.approx(4 / 9)


def test_littles_law_and_more_servers_wait_less():
    previous = None
    for servers in (5, 6, 8):
        m = mmc_metrics(80.0, 20.0, servers)
        assert m.in_system == pytest.approx(80.0 * m.time_in_system)
        assert m.queue_length == pytest.approx(80.0 * m.wait_in_queue)
        if previous is not None:
            assert m.wait_in_queue < previous
        previous = m.wait_in_queue


@pytest.mark.parametrize("args", [(3.0, 1.0, 3), (4.0, 1.0, 3), (0.0, 1.0, 1), (1.0, 1.0, 0), (1.0, 1.0, 1.5)])
def test_rejects_unstable_or_invalid(args):
    with pytest.raises(ValueError):
        mmc_metrics(*args)


def test_simulation_approaches_closed_form():
    # Long horizon, 2 lanes, rho = 1/3. The closed-form Wq is 1/24 minutes.
    result = simulate_sorter(2.0, 3.0, 2, duration_min=50_000, seed=1)
    assert result["avg_wait_min"] == pytest.approx(1 / 24, rel=0.1)
    assert result["utilization_pct"] == pytest.approx(100 / 3, abs=1.0)


def test_min_servers():
    # lambda = 2, mu = 3: one server waits 2/3 on average, two servers 1/24.
    assert min_servers(2.0, 3.0, 0.7) == 1
    assert min_servers(2.0, 3.0, 0.1) == 2
    # Load of exactly 3 Erlangs needs at least 4 servers to be stable.
    assert min_servers(3.0, 1.0, 10.0) == 4
    with pytest.raises(ValueError):
        min_servers(2.0, 3.0, -1.0)

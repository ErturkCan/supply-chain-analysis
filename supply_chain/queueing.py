"""M/M/c queue: closed-form steady-state metrics and a finite-horizon simulation.

Rates are per unit of time (minutes in the notebook); ``servers`` is the
number of parallel lanes.
"""

import heapq
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class MMcMetrics:
    utilization: float  # rho = lambda / (c * mu)
    p_wait: float  # Erlang C: probability an arrival has to queue
    queue_length: float  # Lq
    wait_in_queue: float  # Wq
    in_system: float  # L
    time_in_system: float  # W


def _check(arrival_rate, service_rate, servers):
    if arrival_rate <= 0 or service_rate <= 0:
        raise ValueError("Rates must be positive")
    if not isinstance(servers, int) or servers < 1:
        raise ValueError("servers must be a positive integer")


def erlang_b(offered_load, servers):
    """Blocking probability for ``servers`` servers and load ``a = lambda / mu``.

    Uses the recursion B(k) = a B(k-1) / (k + a B(k-1)), which avoids the
    factorials of the textbook formula.
    """
    blocking = 1.0
    for k in range(1, servers + 1):
        blocking = offered_load * blocking / (k + offered_load * blocking)
    return blocking


def erlang_c(arrival_rate, service_rate, servers):
    """Probability that an arrival waits in a stable M/M/c queue."""
    _check(arrival_rate, service_rate, servers)
    load = arrival_rate / service_rate
    if load >= servers:
        raise ValueError("Unstable queue: arrival_rate must be below servers * service_rate")
    blocking = erlang_b(load, servers)
    return servers * blocking / (servers - load * (1 - blocking))


def mmc_metrics(arrival_rate, service_rate, servers):
    """Steady-state M/M/c metrics. Raises ``ValueError`` when rho >= 1."""
    p_wait = erlang_c(arrival_rate, service_rate, servers)
    rho = arrival_rate / (servers * service_rate)
    queue_length = p_wait * rho / (1 - rho)
    wait_in_queue = queue_length / arrival_rate
    time_in_system = wait_in_queue + 1 / service_rate
    return MMcMetrics(
        utilization=rho,
        p_wait=p_wait,
        queue_length=queue_length,
        wait_in_queue=wait_in_queue,
        in_system=arrival_rate * time_in_system,
        time_in_system=time_in_system,
    )


def min_servers(arrival_rate, service_rate, max_wait_in_queue, limit=1000):
    """Smallest server count whose steady-state mean queueing delay is at most ``max_wait_in_queue``."""
    _check(arrival_rate, service_rate, 1)
    if max_wait_in_queue < 0:
        raise ValueError("max_wait_in_queue must be non-negative")
    servers = int(arrival_rate // service_rate) + 1
    while servers <= limit:
        if mmc_metrics(arrival_rate, service_rate, servers).wait_in_queue <= max_wait_in_queue:
            return servers
        servers += 1
    raise ValueError(f"No server count up to {limit} meets the target")


def simulate_sorter(arrival_rate, service_rate, n_lanes, duration_min=480, seed=42):
    """Finite-horizon FCFS M/M/c simulation; times are in minutes."""
    if arrival_rate <= 0 or service_rate <= 0 or duration_min <= 0 or not isinstance(n_lanes, int) or n_lanes < 1:
        raise ValueError("Rates, duration and the integer lane count must be positive")
    rng = np.random.default_rng(seed)
    lanes = [(0.0, i) for i in range(n_lanes)]
    waiting_starts = []
    waits = []
    time = 0.0
    busy = 0.0
    completed = 0
    peak_queue = 0
    while True:
        time += rng.exponential(1 / arrival_rate)
        if time >= duration_min:
            break
        while waiting_starts and waiting_starts[0] <= time:
            heapq.heappop(waiting_starts)
        free_at, lane = heapq.heappop(lanes)
        start = max(free_at, time)
        finish = start + rng.exponential(1 / service_rate)
        heapq.heappush(lanes, (finish, lane))
        waits.append(start - time)
        if start > time:
            heapq.heappush(waiting_starts, start)
        peak_queue = max(peak_queue, len(waiting_starts))
        busy += max(0.0, min(finish, duration_min) - start)
        completed += finish <= duration_min
    return {
        "arrivals": len(waits),
        "processed": completed,
        "avg_wait_min": round(float(np.mean(waits)), 3) if waits else 0.0,
        "p99_wait_min": round(float(np.percentile(waits, 99)), 3) if waits else 0.0,
        "max_queue_depth": peak_queue,
        "utilization_pct": round(100 * busy / (n_lanes * duration_min), 1),
    }

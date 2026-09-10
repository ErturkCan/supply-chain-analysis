"""Finite-horizon FCFS M/M/c example; times are in minutes."""
import heapq
import numpy as np


def simulate_sorter(arrival_rate, service_rate, n_lanes, duration_min=480, seed=42):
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

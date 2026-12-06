"""Round-by-round simulation of a real-time decoder serving a fault-tolerant program.

The machine produces one syndrome round every `t_cycle`. Every non-Clifford
(T) layer needs a feed-forward decision, so the program must stop and wait until
the decoder has processed every round so far plus a fixed reaction latency. While
it waits, the qubits keep running error correction and keep producing rounds that
also need decoding. If the decoder is slower than the machine, each wait creates
more work for the next wait and runtime grows exponentially in the number of T
layers: the backlog problem described by Terhal (Rev. Mod. Phys. 87, 307, 2015).

Parallel window decoding (Skoric et al., Nat. Commun. 14, 7040, 2023; Tan et al.,
PRX Quantum 4, 040344, 2023) raises throughput with more decoders but not the
latency of the final window; both are modelled here.
"""
from dataclasses import dataclass
import math, random


@dataclass
class Params:
    t_cycle_us: float = 1.0          # syndrome round time
    decode_us: float = 0.8           # mean decode time per round, one decoder
    sigma: float = 0.0               # lognormal spread of per-round decode time (0 = constant)
    decoders: int = 1                # parallel window decoders
    parallel_eff: float = 0.8        # efficiency of each extra decoder (window overlap, merging)
    latency_us: float = 10.0         # fixed reaction latency: readout, transport, final window, feed-forward
    t_layers: int = 1000             # number of sequential T layers
    rounds_per_layer: int = 25       # syndrome rounds of computation between T layers (≈ code distance)
    seed: int = 1
    cap_factor: float = 1e3          # stop if runtime exceeds this multiple of the ideal runtime
    max_rounds: int = 3_000_000      # hard stop on simulated rounds


def throughput_factor(p: Params):
    """Effective rounds the decoders can process per round produced. <1 means backlog."""
    k = 1 + (p.decoders - 1) * p.parallel_eff
    return (p.t_cycle_us * k) / p.decode_us


def simulate(p: Params, trace=False):
    if p.t_cycle_us <= 0 or p.decode_us <= 0 or p.decoders < 1 or p.rounds_per_layer < 1:
        raise ValueError("times must be positive and decoders, rounds_per_layer at least 1")
    rng = random.Random(p.seed)
    k = 1 + (p.decoders - 1) * p.parallel_eff
    mu = math.log(p.decode_us) - p.sigma ** 2 / 2       # lognormal with the requested mean

    def svc():
        s = p.decode_us if p.sigma == 0 else rng.lognormvariate(mu, p.sigma)
        return s / k

    t = 0.0           # machine clock: time the latest round was produced
    done = 0.0        # time the decoder finishes the latest round
    ideal = p.t_layers * p.rounds_per_layer * p.t_cycle_us
    waits, idle_rounds, rounds = [], 0, 0
    diverged = False
    for layer in range(p.t_layers):
        for _ in range(p.rounds_per_layer):
            t += p.t_cycle_us; rounds += 1
            done = max(done, t) + svc()
        if rounds > p.max_rounds or t > p.cap_factor * max(ideal, 1):
            diverged = True
            waits.append(0.0)
            break
        ready = done + p.latency_us
        start = t
        # keep producing idle rounds until the decoder has caught up with everything so far
        while ready > t:
            t += p.t_cycle_us; rounds += 1; idle_rounds += 1
            done = max(done, t) + svc()
            # the decision only needs rounds up to the T gate; idle rounds are decoded later
            if t >= ready:
                break
            if t > p.cap_factor * max(ideal, 1) or rounds > p.max_rounds:
                diverged = True
                break
        waits.append(t - start)
        if diverged:
            break
    runtime = t
    out = {
        "throughput_factor": round(throughput_factor(p), 4),
        "stable": throughput_factor(p) > 1,
        "ideal_runtime_s": ideal / 1e6,
        "runtime_s": runtime / 1e6,
        "slowdown": runtime / ideal if ideal else float("inf"),
        "idle_rounds": idle_rounds,
        "total_rounds": rounds,
        "mean_wait_us": sum(waits) / len(waits) if waits else 0,
        "max_wait_us": max(waits) if waits else 0,
        "final_backlog_rounds": max(0.0, (done - t) / (p.decode_us / k)),
        "layers_completed": len(waits) - (1 if diverged else 0),
        "diverged": diverged,
    }
    if trace:
        out["waits_us"] = waits
    return out


def required_decode_time(p: Params, max_slowdown=1.5, lo=1e-3, hi=None):
    """Largest mean decode time per round (us) that keeps slowdown <= max_slowdown."""
    hi = hi or p.t_cycle_us * (1 + (p.decoders - 1) * p.parallel_eff) * 4
    from dataclasses import replace

    def ok(x):
        r = simulate(replace(p, decode_us=x))
        return not r["diverged"] and r["slowdown"] <= max_slowdown
    if not ok(lo):
        return None
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ok(mid) else (lo, mid)
    return lo

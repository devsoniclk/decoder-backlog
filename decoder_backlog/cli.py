"""decoder-backlog: will your QEC decoder keep up with your quantum computer?"""
import argparse, json, sys
from dataclasses import replace
from .sim import Params, simulate, required_decode_time


def _p(a):
    return Params(t_cycle_us=a.cycle, decode_us=a.decode, sigma=a.sigma, decoders=a.decoders,
                  parallel_eff=a.eff, latency_us=a.latency, t_layers=a.layers,
                  rounds_per_layer=a.rounds, seed=a.seed)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="decoder-backlog", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "size", "sweep"):
        s = sub.add_parser(name)
        s.add_argument("--cycle", type=float, default=1.0, help="syndrome round time, us")
        s.add_argument("--decode", type=float, default=0.8, help="mean decode time per round, us")
        s.add_argument("--sigma", type=float, default=0.0, help="lognormal spread of decode time")
        s.add_argument("--decoders", type=int, default=1)
        s.add_argument("--eff", type=float, default=0.8, help="parallel efficiency per extra decoder")
        s.add_argument("--latency", type=float, default=10.0, help="reaction latency, us")
        s.add_argument("--layers", type=int, default=1000, help="sequential T layers")
        s.add_argument("--rounds", type=int, default=25, help="rounds between T layers")
        s.add_argument("--seed", type=int, default=1)
        s.add_argument("--json", action="store_true")
        if name == "size":
            s.add_argument("--max-slowdown", type=float, default=1.5)
        if name == "sweep":
            s.add_argument("--values", default="0.5,0.8,0.95,1.0,1.05,1.2", help="decode times to try, us")
    a = ap.parse_args(argv)
    try:
        p = _p(a)
        if a.cmd == "run":
            r = simulate(p)
            if a.json:
                print(json.dumps(r, indent=2))
            else:
                print(f"decoder throughput / syndrome rate: {r['throughput_factor']:.3f} "
                      f"({'keeps up' if r['stable'] else 'falls behind: backlog grows'})")
                if r["diverged"]:
                    print(f"DIVERGED after {r['layers_completed']} of {p.t_layers} T layers: runtime is exploding")
                print(f"runtime {r['runtime_s']:.4g} s vs ideal {r['ideal_runtime_s']:.4g} s  (slowdown x{r['slowdown']:.3g})")
                print(f"waits per T layer: mean {r['mean_wait_us']:.3g} us, max {r['max_wait_us']:.3g} us; "
                      f"idle rounds {r['idle_rounds']}")
            return 1 if r["diverged"] else 0
        if a.cmd == "size":
            x = required_decode_time(p, a.max_slowdown)
            if x is None:
                print("no decode speed reaches that target: reaction latency alone is too large"); return 1
            print(f"to stay within x{a.max_slowdown} slowdown you need a mean decode time <= {x:.4g} us per round "
                  f"with {p.decoders} decoder(s) at {p.parallel_eff:.0%} parallel efficiency")
            return 0
        print(f"{'decode us':>10} {'thru':>7} {'slowdown':>12} {'max wait us':>12}")
        for v in a.values.split(","):
            r = simulate(replace(p, decode_us=float(v)))
            sl = "diverged" if r["diverged"] else f"x{r['slowdown']:.3g}"
            print(f"{float(v):>10} {r['throughput_factor']:>7.3f} {sl:>12} {r['max_wait_us']:>12.4g}")
        return 0
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr); return 2


if __name__ == "__main__":
    sys.exit(main())

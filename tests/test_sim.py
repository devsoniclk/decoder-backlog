import unittest
from dataclasses import replace
from decoder_backlog import Params, simulate, required_decode_time


class T(unittest.TestCase):
    def test_fast_decoder_only_pays_latency(self):
        p = Params(decode_us=0.1, latency_us=5, t_layers=100, rounds_per_layer=20)
        r = simulate(p)
        self.assertFalse(r["diverged"])
        self.assertAlmostEqual(r["slowdown"], (20 + 6) / 20, delta=0.06)

    def test_slow_decoder_blows_up(self):
        r = simulate(Params(decode_us=1.3, t_layers=200, rounds_per_layer=10, cap_factor=1e3))
        self.assertTrue(r["diverged"] or r["slowdown"] > 50)

    def test_waits_grow_geometrically_when_behind(self):
        r = simulate(Params(decode_us=1.2, latency_us=1, t_layers=12, rounds_per_layer=10), trace=True)
        w = r["waits_us"]
        self.assertGreater(w[-1], 1.5 * w[-4])

    def test_parallel_decoders_rescue(self):
        slow = simulate(Params(decode_us=1.5, t_layers=300, cap_factor=1e3))
        fast = simulate(Params(decode_us=1.5, decoders=4, t_layers=300, cap_factor=1e3))
        self.assertLess(fast["slowdown"], 2)
        self.assertTrue(slow["diverged"] or slow["slowdown"] > fast["slowdown"] * 10)

    def test_variance_hurts(self):
        a = simulate(Params(decode_us=0.9, sigma=0.0, t_layers=500))
        b = simulate(Params(decode_us=0.9, sigma=1.0, t_layers=500))
        self.assertGreater(b["slowdown"], a["slowdown"])

    def test_size(self):
        p = Params(latency_us=2, t_layers=200)
        x = required_decode_time(p, 1.5)
        self.assertIsNotNone(x)
        self.assertLessEqual(simulate(replace(p, decode_us=x))["slowdown"], 1.5)
        self.assertGreater(simulate(replace(p, decode_us=x * 1.2))["slowdown"], 1.5)

    def test_latency_alone_too_large(self):
        self.assertIsNone(required_decode_time(Params(latency_us=1000, rounds_per_layer=10, t_layers=10), 1.5))

    def test_validation(self):
        with self.assertRaises(ValueError):
            simulate(Params(t_cycle_us=0))


if __name__ == "__main__":
    unittest.main()

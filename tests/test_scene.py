import math
import random
import unittest

from app.scene import Scene, Flake, MAX_FLAKES, MAX_BUBBLES

W, H = 480, 320
SIZES = [(98, 34), (94, 58), (96, 78), (120, 104)]   # same as the 2x sprites
DT = 0.1


def mouth(level, facing_left):
    w, h = SIZES[level]
    x = int(w * 0.9)
    return (w - 1 - x if facing_left else x), h // 2


def make(auto=None, seed=1):
    return Scene(W, H, SIZES, mouth, auto_puff=auto, rng=random.Random(seed))


def box_inside(f):
    return f.x >= 0 and f.y >= 0 and f.x + f.w <= W and f.y + f.h <= H


def run(scene, seconds, each=None):
    for _ in range(int(round(seconds / DT))):
        scene.step(DT)
        if each:
            each(scene)


class FishTests(unittest.TestCase):
    def test_fish_stays_on_screen_10_minutes(self):
        s = make(auto=(20, 40))
        def check(sc):
            self.assertTrue(box_inside(sc.fish), (sc.fish.x, sc.fish.y, sc.fish.level))
        run(s, 600, check)

    def test_fish_moves_slowly(self):
        s = make(auto=None, seed=3)
        prev = [s.fish.cx, s.fish.cy]
        def check(sc):
            d = math.hypot(sc.fish.cx - prev[0], sc.fish.cy - prev[1])
            self.assertLessEqual(d, 3.0)
            prev[:] = [sc.fish.cx, sc.fish.cy]
        run(s, 300, check)

    def test_fish_snaps_to_2px_grid(self):
        s = make(auto=(5, 10), seed=4)
        def check(sc):
            self.assertEqual(sc.fish.x % 2, 0, sc.fish.x)
            self.assertEqual(sc.fish.y % 2, 0, sc.fish.y)
        run(s, 60, check)

    def test_fish_actually_wanders(self):
        s = make(seed=5)
        xs = []
        run(s, 120, lambda sc: xs.append(sc.fish.cx))
        self.assertGreater(max(xs) - min(xs), 100)

    def test_toggle_puff_reaches_level_3_then_back_to_0(self):
        s = make()
        s.toggle_puff()
        run(s, 1)
        self.assertEqual(s.fish.level, 3)
        self.assertTrue(s.fish.puffed)
        run(s, 30)
        self.assertEqual(s.fish.level, 3, "manual puff stays until Deflate")
        s.toggle_puff()
        run(s, 1)
        self.assertEqual(s.fish.level, 0)
        self.assertFalse(s.fish.puffed)

    def test_inflate_at_edge_clamped(self):
        s = make()
        w0, h0 = SIZES[0]
        s.fish.cx, s.fish.cy = W - w0 / 2, H - h0 / 2 - 3
        s.swim_to(s.fish.cx, s.fish.cy)
        s.toggle_puff()
        run(s, 2, lambda sc: self.assertTrue(box_inside(sc.fish)))
        self.assertEqual(s.fish.level, 3)

    def test_auto_puff_happens_and_ends(self):
        s = make(auto=(5, 5))
        log = []
        run(s, 40, lambda sc: log.append(sc.fish.puffed))
        first = log.index(True)
        self.assertLessEqual(first * DT, 6.0)
        end = log.index(False, first)
        self.assertGreaterEqual((end - first) * DT, 9.5)
        self.assertLessEqual((end - first) * DT, 21.0)

    def test_auto_puff_off_never_puffs(self):
        s = make(auto=None)
        run(s, 600, lambda sc: self.assertEqual(sc.fish.level, 0))

    def test_set_auto_puff(self):
        s = make(auto=None)
        s.set_auto_puff((1, 1))
        run(s, 3)
        self.assertTrue(s.fish.puffed)

    def test_flip_when_target_on_other_side(self):
        s = make()
        s.fish.cx = 300
        s.fish.facing_left = False
        s.swim_to(60, s.fish.cy)
        run(s, 0.5)
        self.assertTrue(s.fish.facing_left)
        s.swim_to(420, s.fish.cy)
        run(s, 0.5)
        self.assertFalse(s.fish.facing_left)


class FeedTests(unittest.TestCase):
    def test_feed_adds_5_to_8_flakes_at_top(self):
        s = make()
        s.feed()
        self.assertTrue(5 <= len(s.flakes) <= 8)
        for f in s.flakes:
            self.assertLessEqual(f.y, 10)
            self.assertTrue(10 <= f.x <= W - 10)

    def test_flakes_capped(self):
        s = make()
        for _ in range(10):
            s.feed()
        self.assertEqual(len(s.flakes), MAX_FLAKES)
        self.assertEqual(MAX_FLAKES, 30)

    def test_fish_eats_all_flakes(self):
        s = make(seed=7)
        s.feed()
        run(s, 120)
        self.assertEqual(s.flakes, [])

    def test_fish_eats_many_flakes(self):
        s = make(seed=8)
        for _ in range(5):
            s.feed()
        run(s, 300)
        self.assertEqual(s.flakes, [])

    def test_feed_while_puffed_deflates_first(self):
        s = make()
        s.toggle_puff()
        run(s, 1)
        s.feed()
        run(s, 1)
        self.assertEqual(s.fish.level, 0)

    def test_no_auto_puff_while_hungry(self):
        s = make(auto=(0.5, 0.5))
        s.feed()
        run(s, 2, lambda sc: self.assertEqual(sc.fish.level, 0) if sc.flakes else None)

    def test_flake_sinks_and_rests_on_floor(self):
        f = Flake(100, 0, phase=0)
        floor = H - 16
        for _ in range(400):
            f.step(DT, floor)
        self.assertEqual(f.y, floor)
        self.assertTrue(90 <= f.x <= 110)

    def test_flake_sinks_slowly(self):
        f = Flake(100, 0, phase=0)
        f.step(1.0, 1000)
        self.assertAlmostEqual(f.y, 12, delta=0.01)


class BubbleTests(unittest.TestCase):
    def test_bubbles_start_at_mouth_rise_and_vanish(self):
        s = make()
        run(s, 0.1)
        s.blow_bubbles()
        s.step(0.0)
        self.assertGreaterEqual(len(s.bubbles), 1)
        b = s.bubbles[0]
        mx, my = mouth(s.fish.level, s.fish.facing_left)
        self.assertAlmostEqual(b.x, s.fish.x + mx, delta=3)
        self.assertAlmostEqual(b.y, s.fish.y + my, delta=3)
        run(s, 2)
        total = len(s.bubbles)
        self.assertTrue(4 <= total <= 6, total)
        for bb in s.bubbles:
            self.assertTrue(2 <= bb.r <= 5)
        y0 = s.bubbles[0].y
        run(s, 0.5)
        self.assertLess(s.bubbles[0].y, y0)
        run(s, 15)
        self.assertEqual(s.bubbles, [])

    def test_bubbles_capped(self):
        s = make()
        for _ in range(20):
            s.blow_bubbles()
        run(s, 3, lambda sc: self.assertLessEqual(len(sc.bubbles), MAX_BUBBLES))
        self.assertEqual(MAX_BUBBLES, 40)


if __name__ == "__main__":
    unittest.main()

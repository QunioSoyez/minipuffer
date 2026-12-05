"""
miniPuffer - the aquarium simulation (no drawing here)

Scene.step(dt) moves the fish, flakes and bubbles. The renderer reads:
  scene.fish     .x .y (top-left) .w .h .level (0 deflated .. 3 inflated) .facing_left .puffed
  scene.flakes   [Flake(.x, .y)]          4x4 px food flakes
  scene.bubbles  [Bubble(.x, .y, .r)]     centre + radius

Fish behaviour: wander (glide to a random spot, ease in/out, gentle bob) -> pause 1-4 s -> wander.
When there are flakes it is hungry: swims to the flake nearest its mouth and eats it.
"""

import math
import random

FLAKE_SIZE = 4
MAX_FLAKES = 30
MAX_BUBBLES = 40

SPEED = 20.0            # px/s, deflated
SPEED_PUFFED = 8.0      # px/s, inflated (any level > 0)
SPEED_HUNGRY = 26.0     # px/s, chasing food
ACCEL = 12.0            # px/s^2, how quickly it speeds up / slows down
BOB_AMP = 3.0           # px up/down
BOB_PERIOD = 3.0        # s
PUFF_STEP = 0.15        # s per sprite level while puffing up / down
PUFF_HOLD = (10, 20)    # s an automatic puff lasts
PAUSE = (1.0, 4.0)      # s rest at each wander spot
EAT_DIST = 6            # px between mouth and flake centre to eat it

FLAKE_SINK = 12.0       # px/s
FLAKE_DRIFT = 4.0       # px side to side
FLAKES_PER_FEED = (5, 8)
FLOOR_MARGIN = 16       # flakes rest this far above the bottom (on the sand)

BUBBLE_RISE = 30.0      # px/s
BUBBLES_PER_BLOW = (4, 6)
BUBBLE_GAP = 0.2        # s between bubbles of one blow


class Fish:
    def __init__(self, sizes, cx, cy):
        self.sizes = sizes
        self.cx, self.cy = cx, cy          # centre, without bob
        self.bob = 0.0
        self.level = 0
        self.target_level = 0
        self.facing_left = False
        self.speed = 0.0

    @property
    def w(self):
        return self.sizes[self.level][0]

    @property
    def h(self):
        return self.sizes[self.level][1]

    # Snapped to the sprite's 2-px art-pixel grid: keeps the pixel look and means fewer
    # screen updates (half-pixel moves and tiny bob changes don't trigger a send)
    @property
    def x(self):
        return 2 * int(round((self.cx - self.w / 2) / 2))

    @property
    def y(self):
        return 2 * int(round((self.cy + self.bob - self.h / 2) / 2))

    @property
    def puffed(self):
        return self.target_level > 0


class Flake:
    def __init__(self, x, y, phase):
        self.x0 = x
        self.x = float(x)
        self.y = float(y)
        self.phase = phase
        self.t = 0.0

    def step(self, dt, floor):
        if self.y >= floor:
            self.y = floor
            return
        self.t += dt
        self.y = min(floor, self.y + FLAKE_SINK * dt)
        self.x = self.x0 + FLAKE_DRIFT * math.sin(self.phase + self.t * 1.3)

    @property
    def center(self):
        return self.x + FLAKE_SIZE / 2, self.y + FLAKE_SIZE / 2


class Bubble:
    def __init__(self, x, y, r, phase):
        self.x0 = x
        self.x = float(x)
        self.y = float(y)
        self.r = r
        self.phase = phase
        self.t = 0.0

    def step(self, dt):
        self.t += dt
        self.y -= BUBBLE_RISE * dt
        self.x = self.x0 + 2.0 * math.sin(self.phase + self.t * 3.0)


class Scene:
    def __init__(self, width, height, sizes, mouth_fn, auto_puff=(180, 480), rng=None):
        self.width, self.height = width, height
        self.sizes = sizes
        self.mouth_fn = mouth_fn
        self.rng = rng or random.Random()
        self.fish = Fish(sizes, width / 2, height / 2)
        self.flakes = []
        self.bubbles = []
        self._bubble_queue = []         # seconds until each pending bubble appears
        self.t = 0.0
        self.target = None
        self.pause_left = 0.0
        self.level_timer = 0.0
        self.auto_puff = auto_puff
        self.auto_hold = None           # seconds left of an automatic puff
        self._schedule_puff()

    # ---- actions (from the tray) -------------------------------------------
    def toggle_puff(self):
        if self.fish.puffed:
            self.fish.target_level = 0
        else:
            self.fish.target_level = len(self.sizes) - 1
        self.auto_hold = None
        self._schedule_puff()

    def feed(self):
        lo, hi = FLAKES_PER_FEED
        for _ in range(self.rng.randint(lo, hi)):
            if len(self.flakes) >= MAX_FLAKES:
                break
            x = self.rng.uniform(20, self.width - 20)
            self.flakes.append(Flake(x, self.rng.uniform(0, 8), self.rng.uniform(0, 6.28)))
        self.fish.target_level = 0
        self.auto_hold = None

    def blow_bubbles(self):
        lo, hi = BUBBLES_PER_BLOW
        n = self.rng.randint(lo, hi)
        room = MAX_BUBBLES - len(self.bubbles) - len(self._bubble_queue)
        start = max(self._bubble_queue, default=-BUBBLE_GAP) + BUBBLE_GAP
        self._bubble_queue += [start + i * BUBBLE_GAP for i in range(max(0, min(n, room)))]

    def set_auto_puff(self, rng_range):
        self.auto_puff = rng_range
        self._schedule_puff()

    def swim_to(self, cx, cy):
        self.target = self._clamp_point(cx, cy, self.fish.level)
        self.pause_left = 0.0

    # ---- simulation -----------------------------------------------------------
    def step(self, dt):
        self.t += dt
        self._step_puff(dt)
        self._step_fish(dt)
        floor = self.height - FLOOR_MARGIN
        for f in self.flakes:
            f.step(dt, floor)
        self._eat()
        self._step_bubbles(dt)

    def _schedule_puff(self):
        self.next_puff = None if self.auto_puff is None else self.t + self.rng.uniform(*self.auto_puff)

    def _step_puff(self, dt):
        f = self.fish
        # automatic puffing
        if self.auto_hold is not None:
            self.auto_hold -= dt
            if self.auto_hold <= 0:
                self.auto_hold = None
                f.target_level = 0
                self._schedule_puff()
        elif self.next_puff is not None and self.t >= self.next_puff:
            if self.flakes or f.puffed:
                self.next_puff = self.t + 5.0         # busy: try again a bit later
            else:
                f.target_level = len(self.sizes) - 1
                self.auto_hold = self.rng.uniform(*PUFF_HOLD)
                self.next_puff = None
        # one sprite level per PUFF_STEP
        if f.level != f.target_level:
            self.level_timer += dt
            while self.level_timer >= PUFF_STEP and f.level != f.target_level:
                self.level_timer -= PUFF_STEP
                f.level += 1 if f.target_level > f.level else -1
                f.cx, f.cy = self._clamp_point(f.cx, f.cy, f.level)
        else:
            self.level_timer = 0.0

    def _clamp_point(self, cx, cy, level):
        w, h = self.sizes[level]
        cx = min(max(cx, w / 2), self.width - w / 2)
        cy = min(max(cy, h / 2 + BOB_AMP), self.height - h / 2 - BOB_AMP)
        return cx, cy

    def _pick_wander_target(self):
        # keep the fully inflated fish on screen so an auto-puff never has to jump
        w, h = self.sizes[-1]
        cx = self.rng.uniform(w / 2, self.width - w / 2)
        cy = self.rng.uniform(h / 2 + BOB_AMP, self.height - h / 2 - BOB_AMP)
        return cx, cy

    def _mouth_offset(self):
        """Mouth position relative to the fish centre (without bob)."""
        f = self.fish
        mx, my = self.mouth_fn(f.level, f.facing_left)
        return mx - f.w / 2, my - f.h / 2

    def _step_fish(self, dt):
        f = self.fish
        f.bob = BOB_AMP * math.sin(2 * math.pi * self.t / BOB_PERIOD)
        hungry = bool(self.flakes)
        if hungry:
            mx, my = self._mouth_offset()
            nearest = min(self.flakes, key=lambda fl: math.hypot(fl.center[0] - (f.cx + mx),
                                                                fl.center[1] - (f.cy + f.bob + my)))
            fx, fy = nearest.center
            # face the flake first, then line the mouth up with it
            if abs(fx - f.cx) > 2:
                f.facing_left = fx < f.cx
                mx, my = self._mouth_offset()
            self.target = self._clamp_point(fx - mx, fy - my - f.bob, f.level)
            self.pause_left = 0.0
            max_speed = SPEED_HUNGRY
        else:
            if self.target is None:
                if self.pause_left > 0:
                    self.pause_left -= dt
                    f.speed = 0.0
                    return
                self.target = self._pick_wander_target()
            max_speed = SPEED_PUFFED if f.level > 0 else SPEED

        tx, ty = self.target
        dx, dy = tx - f.cx, ty - f.cy
        dist = math.hypot(dx, dy)
        if not hungry and dist < 1.5:
            self.target = None
            self.pause_left = self.rng.uniform(*PAUSE)
            f.speed = 0.0
            return
        if abs(dx) > 8 and not hungry:
            f.facing_left = dx < 0
        # ease in (accelerate) and ease out (slow down near the target)
        brake = math.sqrt(2 * ACCEL * dist)
        f.speed = min(max_speed, brake, f.speed + ACCEL * dt)
        step = min(dist, f.speed * dt)
        if dist > 0:
            f.cx += dx / dist * step
            f.cy += dy / dist * step
        f.cx, f.cy = self._clamp_point(f.cx, f.cy, f.level)

    def _eat(self):
        if not self.flakes:
            return
        f = self.fish
        mx, my = self._mouth_offset()
        mouth = (f.cx + mx, f.cy + f.bob + my)
        self.flakes = [fl for fl in self.flakes
                       if math.hypot(fl.center[0] - mouth[0], fl.center[1] - mouth[1]) > EAT_DIST]

    def _step_bubbles(self, dt):
        for b in self.bubbles:
            b.step(dt)
        self.bubbles = [b for b in self.bubbles if b.y + b.r >= 0]
        if self._bubble_queue:
            self._bubble_queue = [q - dt for q in self._bubble_queue]
            f = self.fish
            while self._bubble_queue and self._bubble_queue[0] <= 0:
                self._bubble_queue.pop(0)
                mx, my = self.mouth_fn(f.level, f.facing_left)
                self.bubbles.append(Bubble(f.x + mx, f.y + my, self.rng.randint(2, 5), self.rng.uniform(0, 6.28)))

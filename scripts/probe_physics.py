#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from control import Action
from sim import ParkourEnv, load_map
from sim.env import (
    GROUND_FRICTION,
    PLAYER_WIDTH,
    SNEAK_SPEED_BPS,
    SPRINT_SPEED_BPS,
    TICK_RATE,
    WALK_SPEED_BPS,
)


def flat_env() -> ParkourEnv:
    env = ParkourEnv(load_map("courses/generated/straight_gaps_000042.json"))
    for x in range(-20, 120):
        for z in range(-5, 6):
            env.map.blocks[(x, 0, z)] = "red_wool"
    env.player.x = 0.5
    env.player.y = 1.0
    env.player.z = 0.5
    env.player.yaw = 270.0
    return env


def probe_ground_speeds() -> None:
    cases = [
        ("walk", Action(forward=True), WALK_SPEED_BPS),
        ("sprint", Action(forward=True, sprint=True), SPRINT_SPEED_BPS),
        ("sneak", Action(forward=True, sneak=True), SNEAK_SPEED_BPS),
    ]
    for name, action, target in cases:
        env = flat_env()
        start_x = env.player.x
        ticks = 160
        last_x = env.player.x
        for _ in range(ticks):
            env.step(action)
            last_delta = env.player.x - last_x
            last_x = env.player.x
        avg_speed = (env.player.x - start_x) / (ticks / TICK_RATE)
        movement_speed = abs(last_delta) * TICK_RATE
        post_drag_speed = (env.player.vx**2 + env.player.vz**2) ** 0.5 * TICK_RATE
        inferred_pre_drag_speed = post_drag_speed / GROUND_FRICTION
        print(
            f"{name:6s} avg={avg_speed:.3f} b/s "
            f"last_move={movement_speed:.3f} b/s "
            f"pre_drag={inferred_pre_drag_speed:.3f} b/s "
            f"target={target:.3f}"
        )


def probe_sprint_jump() -> None:
    for runup in [0, 3, 5, 10, 20]:
        env = flat_env()
        for _ in range(runup):
            env.step(Action(forward=True, sprint=True))
        start_x = env.player.x
        env.step(Action(forward=True, sprint=True, jump=True))
        air_ticks = 0
        while not env.player.on_ground and air_ticks < 80:
            env.step(Action(forward=True, sprint=True))
            air_ticks += 1
        print(
            f"runup={runup:2d} air_ticks={air_ticks:2d} "
            f"jump_distance={env.player.x - start_x:.3f}"
        )


def probe_sneak_edge() -> None:
    env = ParkourEnv(load_map("courses/generated/straight_gaps_000042.json"))
    env.player.x = 0.5
    env.player.y = 1.0
    env.player.z = 0.5
    env.player.on_ground = True
    for _ in range(20):
        env.player.on_ground = True
        env.player.vx = 0.25
        env.player.vz = 0.0
        env._move_and_collide(prevent_edge=True)
    print(
        f"sneak_edge center={env.player.x:.3f} "
        f"left={env.player.x - PLAYER_WIDTH / 2:.3f} "
        f"right={env.player.x + PLAYER_WIDTH / 2:.3f}"
    )


def main() -> None:
    probe_ground_speeds()
    probe_sprint_jump()
    probe_sneak_edge()


if __name__ == "__main__":
    main()

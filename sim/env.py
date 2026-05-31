from __future__ import annotations

import math
from dataclasses import dataclass

from control import Action
from .map_loader import ParkourMap


TICK_RATE = 20.0
DT = 1.0 / TICK_RATE
PLAYER_WIDTH = 0.6
PLAYER_HEIGHT = 1.8
EYE_HEIGHT = 1.62


@dataclass
class PlayerState:
    x: float
    y: float
    z: float
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    yaw: float = 0.0
    pitch: float = 0.0
    on_ground: bool = False

    @property
    def pos(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)

    @property
    def vel(self) -> tuple[float, float, float]:
        return (self.vx, self.vy, self.vz)

    @property
    def eye(self) -> tuple[float, float, float]:
        return (self.x, self.y + EYE_HEIGHT, self.z)


class ParkourEnv:
    """Small deterministic block-world parkour sim.

    This is a first playable slice, not final Minecraft-perfect physics.
    Constants and edge behavior should be tightened against Minecraft traces.
    """

    def __init__(self, parkour_map: ParkourMap, max_ticks: int = 20 * 60):
        self.map = parkour_map
        self.max_ticks = max_ticks
        self.tick = 0
        self.player = self._spawn_player()

    def reset(self) -> dict:
        self.tick = 0
        self.player = self._spawn_player()
        return self.observation()

    def step(self, action: Action) -> tuple[dict, float, bool, bool, dict]:
        self.tick += 1
        self._apply_look(action)
        self._apply_movement(action)
        self._move_and_collide(prevent_edge=action.sneak)

        terminated = self._in_goal() or self.player.y < -16.0
        truncated = self.tick >= self.max_ticks
        reward = 1.0 if self._in_goal() else 0.0
        info = {
            "tick": self.tick,
            "success": self._in_goal(),
            "fell": self.player.y < -16.0,
        }
        return self.observation(), reward, terminated, truncated, info

    def observation(self) -> dict:
        return {
            "pos": self.player.pos,
            "vel": self.player.vel,
            "yaw": self.player.yaw,
            "pitch": self.player.pitch,
            "on_ground": self.player.on_ground,
            "tick": self.tick,
            "map_name": self.map.name,
        }

    def _spawn_player(self) -> PlayerState:
        x, y, z = self.map.spawn.pos
        return PlayerState(x=x, y=y, z=z, yaw=self.map.spawn.yaw, pitch=self.map.spawn.pitch)

    def _apply_look(self, action: Action) -> None:
        self.player.yaw = (self.player.yaw + action.yaw_delta) % 360.0
        self.player.pitch = max(-89.0, min(89.0, self.player.pitch + action.pitch_delta))

    def _apply_movement(self, action: Action) -> None:
        forward = float(action.forward) - float(action.back)
        strafe = float(action.right) - float(action.left)
        length = math.hypot(forward, strafe)
        if length > 0.0:
            forward /= length
            strafe /= length

        yaw = math.radians(self.player.yaw)
        forward_dir = (-math.sin(yaw), math.cos(yaw))
        right_dir = (math.cos(yaw), math.sin(yaw))
        wish_x = forward_dir[0] * forward + right_dir[0] * strafe
        wish_z = forward_dir[1] * forward + right_dir[1] * strafe

        if action.sneak:
            wish_x *= 0.30
            wish_z *= 0.30

        if self.player.on_ground:
            friction = 0.60
            accel = 0.115 if action.sprint else 0.085
        else:
            friction = 0.91
            accel = 0.024 if action.sprint else 0.020

        self.player.vx *= friction
        self.player.vz *= friction
        self.player.vx += wish_x * accel
        self.player.vz += wish_z * accel

        if action.jump and self.player.on_ground:
            self.player.vy = 0.42
            self.player.on_ground = False

        self.player.vy -= 0.08
        self.player.vy *= 0.98

    def _move_and_collide(self, prevent_edge: bool = False) -> None:
        was_on_ground = self.player.on_ground
        self._prevent_edge_this_tick = prevent_edge and was_on_ground
        self.player.on_ground = False
        self._move_axis("x", self.player.vx, prevent_edge=self._prevent_edge_this_tick)
        self._move_axis("y", self.player.vy)
        self._move_axis("z", self.player.vz, prevent_edge=self._prevent_edge_this_tick)

    def _move_axis(self, axis: str, delta: float, prevent_edge: bool = False) -> None:
        if delta == 0.0:
            return

        old_value = getattr(self.player, axis)
        setattr(self.player, axis, getattr(self.player, axis) + delta)
        if prevent_edge and axis in {"x", "z"} and self._would_sneak_off_edge():
            setattr(self.player, axis, old_value)
            if axis == "x":
                self.player.vx = 0.0
            else:
                self.player.vz = 0.0
            return

        if not self._intersects_blocks():
            return

        setattr(self.player, axis, old_value)
        step = 0.001 if delta > 0.0 else -0.001
        moved = 0.0
        while abs(moved + step) <= abs(delta):
            setattr(self.player, axis, getattr(self.player, axis) + step)
            if prevent_edge and axis in {"x", "z"} and self._would_sneak_off_edge():
                setattr(self.player, axis, getattr(self.player, axis) - step)
                break
            if self._intersects_blocks():
                setattr(self.player, axis, getattr(self.player, axis) - step)
                break
            moved += step

        if axis == "x":
            self.player.vx = 0.0
        elif axis == "z":
            self.player.vz = 0.0
        else:
            if delta < 0.0:
                self.player.on_ground = True
            self.player.vy = 0.0

    def _player_aabb(self) -> tuple[float, float, float, float, float, float]:
        half = PLAYER_WIDTH / 2.0
        return (
            self.player.x - half,
            self.player.y,
            self.player.z - half,
            self.player.x + half,
            self.player.y + PLAYER_HEIGHT,
            self.player.z + half,
        )

    def _intersects_blocks(self) -> bool:
        min_x, min_y, min_z, max_x, max_y, max_z = self._player_aabb()
        for bx in range(math.floor(min_x), math.floor(max_x) + 1):
            for by in range(math.floor(min_y), math.floor(max_y) + 1):
                for bz in range(math.floor(min_z), math.floor(max_z) + 1):
                    if (bx, by, bz) not in self.map.blocks:
                        continue
                    if (
                        min_x < bx + 1.0
                        and max_x > bx
                        and min_y < by + 1.0
                        and max_y > by
                        and min_z < bz + 1.0
                        and max_z > bz
                    ):
                        return True
        return False

    def _would_sneak_off_edge(self) -> bool:
        min_x, min_y, min_z, max_x, _, max_z = self._player_aabb()
        support_y = math.floor(min_y - 0.05)
        inset = 0.05
        support_points = [
            (min_x + inset, min_z + inset),
            (min_x + inset, max_z - inset),
            (max_x - inset, min_z + inset),
            (max_x - inset, max_z - inset),
        ]
        return not all(
            (math.floor(x), support_y, math.floor(z)) in self.map.blocks
            for x, z in support_points
        )

    def _in_goal(self) -> bool:
        gx0, gy0, gz0 = self.map.goal.min
        gx1, gy1, gz1 = self.map.goal.max
        return (
            gx0 <= self.player.x <= gx1
            and gy0 <= self.player.y <= gy1
            and gz0 <= self.player.z <= gz1
        )

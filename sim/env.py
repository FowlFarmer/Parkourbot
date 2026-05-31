from __future__ import annotations

import math
from dataclasses import dataclass

from control import Action
from .map_loader import ParkourMap


TICK_RATE = 20.0
DT = 1.0 / TICK_RATE
PLAYER_WIDTH = 0.6
PLAYER_HEIGHT = 1.8
SNEAK_HEIGHT = 1.5
EYE_HEIGHT = 1.62
SNEAK_EYE_HEIGHT = 1.27
DEFAULT_BLOCK_SLIPPERINESS = 0.6
HORIZONTAL_DRAG = 0.91
GROUND_FRICTION = DEFAULT_BLOCK_SLIPPERINESS * HORIZONTAL_DRAG
AIR_FRICTION = HORIZONTAL_DRAG
AIR_ACCELERATION = 0.02
INPUT_FRICTION = 0.98
FRICTION_INFLUENCE = 0.21600002
BASE_MOVEMENT_SPEED = 0.1
SPRINT_MOVEMENT_SPEED = 0.13
GRAVITY = 0.08
VERTICAL_DRAG = 0.98
JUMP_VELOCITY = 0.42
SPRINT_JUMP_BOOST = 0.2
WALK_SPEED_BPS = 4.317
SPRINT_SPEED_BPS = 5.612
SNEAK_SPEED_BPS = 1.295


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
    sneaking: bool = False

    @property
    def pos(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)

    @property
    def vel(self) -> tuple[float, float, float]:
        return (self.vx, self.vy, self.vz)

    @property
    def eye(self) -> tuple[float, float, float]:
        eye_height = SNEAK_EYE_HEIGHT if self.sneaking else EYE_HEIGHT
        return (self.x, self.y + eye_height, self.z)

    @property
    def height(self) -> float:
        return SNEAK_HEIGHT if self.sneaking else PLAYER_HEIGHT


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
        self.player.sneaking = action.sneak
        self._apply_look(action)
        self._apply_movement(action)
        self._move_and_collide(prevent_edge=action.sneak)
        self._apply_post_move_drag()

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
            "sneaking": self.player.sneaking,
            "tick": self.tick,
            "map_name": self.map.name,
        }

    def apply_look_delta(self, yaw_delta: float, pitch_delta: float) -> None:
        self._apply_look(Action(yaw_delta=yaw_delta, pitch_delta=pitch_delta))

    def _spawn_player(self) -> PlayerState:
        x, y, z = self.map.spawn.pos
        player = PlayerState(x=x, y=y, z=z, yaw=self.map.spawn.yaw, pitch=self.map.spawn.pitch)
        player.on_ground = self._has_support(player)
        return player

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
        wish_x *= INPUT_FRICTION
        wish_z *= INPUT_FRICTION
        if action.sneak:
            wish_x *= 0.3
            wish_z *= 0.3

        jumped_this_tick = action.jump and self.player.on_ground
        if jumped_this_tick:
            self.player.vy = JUMP_VELOCITY
            if action.sprint and not action.sneak:
                self.player.vx += forward_dir[0] * SPRINT_JUMP_BOOST
                self.player.vz += forward_dir[1] * SPRINT_JUMP_BOOST
            self.player.on_ground = False

        if self.player.on_ground:
            movement_speed = SPRINT_MOVEMENT_SPEED if action.sprint and not action.sneak else BASE_MOVEMENT_SPEED
            accel = movement_speed * (
                FRICTION_INFLUENCE / (DEFAULT_BLOCK_SLIPPERINESS ** 3)
            )
        else:
            accel = AIR_ACCELERATION

        self.player.vx += wish_x * accel
        self.player.vz += wish_z * accel

    def _move_and_collide(self, prevent_edge: bool = False) -> None:
        was_on_ground = self.player.on_ground
        self._prevent_edge_this_tick = prevent_edge and was_on_ground
        self.player.on_ground = False
        self._move_axis("x", self.player.vx, prevent_edge=self._prevent_edge_this_tick)
        self._move_axis("y", self.player.vy)
        self._move_axis("z", self.player.vz, prevent_edge=self._prevent_edge_this_tick)

    def _apply_post_move_drag(self) -> None:
        friction = GROUND_FRICTION if self.player.on_ground else AIR_FRICTION
        self.player.vx *= friction
        self.player.vz *= friction
        self.player.vy -= GRAVITY
        self.player.vy *= VERTICAL_DRAG

    def _move_axis(self, axis: str, delta: float, prevent_edge: bool = False) -> None:
        if delta == 0.0:
            return

        old_value = getattr(self.player, axis)
        setattr(self.player, axis, getattr(self.player, axis) + delta)
        blocked_by_edge = prevent_edge and axis in {"x", "z"} and self._would_sneak_off_edge()

        if not blocked_by_edge and not self._intersects_blocks():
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
            self.player.y + self.player.height,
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
        return not self._has_support(self.player)

    def _has_support(self, player: PlayerState) -> bool:
        old_player = self.player if hasattr(self, "player") else None
        self.player = player
        min_x, min_y, min_z, max_x, _, max_z = self._player_aabb()
        support_y = math.floor(min_y - 0.05)
        epsilon = 1e-9
        support_points = [
            (min_x, min_z),
            (min_x, max_z - epsilon),
            (max_x - epsilon, min_z),
            (max_x - epsilon, max_z - epsilon),
        ]
        supported = any(
            (math.floor(x), support_y, math.floor(z)) in self.map.blocks
            for x, z in support_points
        )
        if old_player is not None:
            self.player = old_player
        return supported

    def _in_goal(self) -> bool:
        gx0, gy0, gz0 = self.map.goal.min
        gx1, gy1, gz1 = self.map.goal.max
        return (
            gx0 <= self.player.x <= gx1
            and gy0 <= self.player.y <= gy1
            and gz0 <= self.player.z <= gz1
        )

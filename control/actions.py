from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    forward: bool = False
    back: bool = False
    left: bool = False
    right: bool = False
    jump: bool = False
    sprint: bool = False
    sneak: bool = False
    yaw_delta: float = 0.0
    pitch_delta: float = 0.0

    @classmethod
    def noop(cls) -> "Action":
        return cls()

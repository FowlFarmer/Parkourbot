from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Spawn:
    pos: tuple[float, float, float]
    yaw: float
    pitch: float


@dataclass(frozen=True)
class Goal:
    min: tuple[float, float, float]
    max: tuple[float, float, float]


@dataclass(frozen=True)
class ParkourMap:
    name: str
    family: str
    seed: int
    difficulty: int
    spawn: Spawn
    goal: Goal
    blocks: dict[tuple[int, int, int], str]
    metadata: dict[str, Any]


def load_map(path: str | Path) -> ParkourMap:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    blocks = {
        tuple(block["pos"]): block.get("type", "red_wool")
        for block in data["blocks"]
    }
    spawn_data = data["spawn"]
    goal_data = data["goal"]
    return ParkourMap(
        name=data["name"],
        family=data["family"],
        seed=int(data["seed"]),
        difficulty=int(data["difficulty"]),
        spawn=Spawn(
            pos=tuple(float(v) for v in spawn_data["pos"]),
            yaw=float(spawn_data.get("yaw", 0.0)),
            pitch=float(spawn_data.get("pitch", 0.0)),
        ),
        goal=Goal(
            min=tuple(float(v) for v in goal_data["min"]),
            max=tuple(float(v) for v in goal_data["max"]),
        ),
        blocks=blocks,
        metadata=data.get("metadata", {}),
    )

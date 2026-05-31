"""Generate starter Parkourbot map JSON files.

This is intentionally small and dependency-free. It emits compiled absolute
block coordinates that the simulator can load directly, while keeping relative
parkour segment logic inside generation code.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


BLOCK_TYPE = "red_wool"
SCHEMA_VERSION = "parkourbot.map.v1"


@dataclass(frozen=True)
class Vec3i:
    x: int
    y: int
    z: int

    def __add__(self, other: "Vec3i") -> "Vec3i":
        return Vec3i(self.x + other.x, self.y + other.y, self.z + other.z)

    def as_list(self) -> list[int]:
        return [self.x, self.y, self.z]


@dataclass(frozen=True)
class Platform:
    origin: Vec3i
    size: Vec3i
    block_type: str = BLOCK_TYPE
    label: str = "platform"


@dataclass(frozen=True)
class Course:
    name: str
    family: str
    seed: int
    difficulty: int
    spawn_block: Vec3i
    platforms: list[Platform]
    obstacles: list[Platform]
    yaw: float
    metadata: dict


def expand_platform(platform: Platform) -> Iterable[dict]:
    for dx in range(platform.size.x):
        for dy in range(platform.size.y):
            for dz in range(platform.size.z):
                pos = platform.origin + Vec3i(dx, dy, dz)
                yield {"pos": pos.as_list(), "type": platform.block_type}


def yaw_toward(a: Vec3i, b: Vec3i) -> float:
    dx = b.x - a.x
    dz = b.z - a.z
    # Minecraft-style yaw convention can be adjusted by the sim later. The
    # important part here is to provide a deterministic spawn orientation.
    return math.degrees(math.atan2(-dx, dz))


def compile_course(course: Course) -> dict:
    blocks_by_pos: dict[tuple[int, int, int], dict] = {}
    for platform in [*course.platforms, *course.obstacles]:
        for block in expand_platform(platform):
            blocks_by_pos[tuple(block["pos"])] = block

    last_platform = course.platforms[-1]
    goal_min = [
        last_platform.origin.x,
        last_platform.origin.y + 1,
        last_platform.origin.z,
    ]
    goal_max = [
        last_platform.origin.x + last_platform.size.x,
        last_platform.origin.y + 2,
        last_platform.origin.z + last_platform.size.z,
    ]

    spawn = {
        "pos": [
            course.spawn_block.x + 0.5,
            course.spawn_block.y + 1.0,
            course.spawn_block.z + 0.5,
        ],
        "yaw": course.yaw,
        "pitch": 0.0,
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "name": course.name,
        "family": course.family,
        "seed": course.seed,
        "difficulty": course.difficulty,
        "block_unit": 1.0,
        "spawn": spawn,
        "goal": {"type": "aabb", "min": goal_min, "max": goal_max},
        "blocks": sorted(blocks_by_pos.values(), key=lambda b: b["pos"]),
        "metadata": course.metadata,
    }


def platform_at(
    pos: Vec3i,
    size: Vec3i | None = None,
    label: str = "platform",
) -> Platform:
    return Platform(origin=pos, size=size or Vec3i(1, 1, 1), label=label)


def make_course(
    *,
    name: str,
    family: str,
    seed: int,
    difficulty: int,
    positions: list[Vec3i],
    platform_size: Vec3i,
    obstacles: list[Platform] | None = None,
    segment_labels: list[str] | None = None,
) -> Course:
    platforms = [
        platform_at(
            pos,
            platform_size,
            label=(segment_labels or [])[i]
            if segment_labels and i < len(segment_labels)
            else "platform",
        )
        for i, pos in enumerate(positions)
    ]
    yaw = yaw_toward(positions[0], positions[1]) if len(positions) > 1 else 0.0
    metadata = {
        "positions": [p.as_list() for p in positions],
        "platform_size": platform_size.as_list(),
        "segment_labels": segment_labels or [],
        "normal_blocks_only": True,
    }
    return Course(
        name=name,
        family=family,
        seed=seed,
        difficulty=difficulty,
        spawn_block=positions[0],
        platforms=platforms,
        obstacles=obstacles or [],
        yaw=yaw,
        metadata=metadata,
    )


def generate_straight_gaps(rng: random.Random, seed: int, difficulty: int) -> Course:
    positions = [Vec3i(0, 0, 0)]
    x = 0
    for _ in range(4 + difficulty):
        gap = rng.randint(1, min(4, 1 + difficulty))
        x += gap + 1
        positions.append(Vec3i(x, 0, 0))
    return make_course(
        name=f"straight_gaps_{seed}",
        family="straight_gaps",
        seed=seed,
        difficulty=difficulty,
        positions=positions,
        platform_size=Vec3i(1, 1, 1),
        segment_labels=["spawn", *["straight_gap" for _ in positions[1:]]],
    )


def generate_diagonal_chain(rng: random.Random, seed: int, difficulty: int) -> Course:
    positions = [Vec3i(0, 0, 0)]
    pos = positions[0]
    for _ in range(4 + difficulty):
        dx = rng.randint(2, min(4, 2 + difficulty))
        dz = rng.choice([-1, 1]) * rng.randint(1, min(3, 1 + difficulty))
        pos = pos + Vec3i(dx, 0, dz)
        positions.append(pos)
    return make_course(
        name=f"diagonal_chain_{seed}",
        family="diagonal_chain",
        seed=seed,
        difficulty=difficulty,
        positions=positions,
        platform_size=Vec3i(1, 1, 1),
        segment_labels=["spawn", *["diagonal_jump" for _ in positions[1:]]],
    )


def generate_height_chain(rng: random.Random, seed: int, difficulty: int) -> Course:
    positions = [Vec3i(0, 0, 0)]
    pos = positions[0]
    for _ in range(4 + difficulty):
        dx = rng.randint(2, min(4, 2 + difficulty))
        dy = rng.choice([-1, 0, 1])
        pos = Vec3i(pos.x + dx, max(-2, min(3, pos.y + dy)), pos.z)
        positions.append(pos)
    return make_course(
        name=f"height_chain_{seed}",
        family="height_chain",
        seed=seed,
        difficulty=difficulty,
        positions=positions,
        platform_size=Vec3i(1, 1, 1),
        segment_labels=["spawn", *["height_change" for _ in positions[1:]]],
    )


def generate_turn_chain(rng: random.Random, seed: int, difficulty: int) -> Course:
    positions = [Vec3i(0, 0, 0)]
    direction = Vec3i(1, 0, 0)
    pos = positions[0]
    for _ in range(4 + difficulty):
        if rng.random() < 0.55:
            direction = rng.choice([
                Vec3i(1, 0, 0),
                Vec3i(0, 0, 1),
                Vec3i(0, 0, -1),
            ])
        distance = rng.randint(2, min(4, 2 + difficulty))
        pos = pos + Vec3i(direction.x * distance, 0, direction.z * distance)
        positions.append(pos)
    return make_course(
        name=f"turn_chain_{seed}",
        family="turn_chain",
        seed=seed,
        difficulty=difficulty,
        positions=positions,
        platform_size=Vec3i(1, 1, 1),
        segment_labels=["spawn", *["turn_jump" for _ in positions[1:]]],
    )


def generate_precision_landings(rng: random.Random, seed: int, difficulty: int) -> Course:
    positions = [Vec3i(0, 0, 0)]
    pos = positions[0]
    sizes = [Vec3i(3, 1, 3), Vec3i(2, 1, 2), Vec3i(2, 1, 1), Vec3i(1, 1, 1)]
    platforms: list[Platform] = [platform_at(pos, Vec3i(3, 1, 3), "spawn_pad")]
    for i in range(4 + difficulty):
        pos = pos + Vec3i(rng.randint(2, min(4, 2 + difficulty)), 0, rng.choice([-1, 0, 1]))
        positions.append(pos)
        size = sizes[min(i + difficulty // 2, len(sizes) - 1)]
        platforms.append(platform_at(pos, size, "precision_landing"))
    yaw = yaw_toward(positions[0], positions[1])
    return Course(
        name=f"precision_landings_{seed}",
        family="precision_landings",
        seed=seed,
        difficulty=difficulty,
        spawn_block=positions[0],
        platforms=platforms,
        obstacles=[],
        yaw=yaw,
        metadata={
            "positions": [p.as_list() for p in positions],
            "segment_labels": ["spawn_pad", *["precision_landing" for _ in positions[1:]]],
            "normal_blocks_only": True,
        },
    )


def generate_head_hitter(rng: random.Random, seed: int, difficulty: int) -> Course:
    positions = [Vec3i(0, 0, 0)]
    obstacles: list[Platform] = []
    pos = positions[0]
    for i in range(3 + difficulty):
        distance = rng.randint(2, min(4, 2 + difficulty))
        takeoff = pos
        pos = pos + Vec3i(distance, 0, rng.choice([-1, 0, 1]))
        positions.append(pos)
        ceiling_x = takeoff.x + max(1, distance // 2)
        obstacles.append(platform_at(Vec3i(ceiling_x, 2, takeoff.z), Vec3i(1, 1, 1), f"head_hitter_ceiling_{i}"))
    return make_course(
        name=f"head_hitter_{seed}",
        family="head_hitter",
        seed=seed,
        difficulty=difficulty,
        positions=positions,
        platform_size=Vec3i(1, 1, 1),
        obstacles=obstacles,
        segment_labels=["spawn", *["head_hitter" for _ in positions[1:]]],
    )


def generate_simple_neo(rng: random.Random, seed: int, difficulty: int) -> Course:
    positions = [Vec3i(0, 0, 0)]
    obstacles: list[Platform] = []
    pos = positions[0]
    for i in range(3 + difficulty):
        side = rng.choice([-1, 1])
        distance = rng.randint(2, min(4, 2 + difficulty))
        landing = pos + Vec3i(distance, 0, side)
        # A normal full-block obstacle near the direct path forces a wrap/neo-like
        # route in the simplified curriculum.
        obstacles.append(platform_at(pos + Vec3i(1, 0, 0), Vec3i(1, 2, 1), f"neo_obstacle_{i}"))
        positions.append(landing)
        pos = landing
    return make_course(
        name=f"simple_neo_{seed}",
        family="simple_neo",
        seed=seed,
        difficulty=difficulty,
        positions=positions,
        platform_size=Vec3i(1, 1, 1),
        obstacles=obstacles,
        segment_labels=["spawn", *["simple_neo" for _ in positions[1:]]],
    )


GENERATORS = {
    "straight_gaps": generate_straight_gaps,
    "diagonal_chain": generate_diagonal_chain,
    "height_chain": generate_height_chain,
    "turn_chain": generate_turn_chain,
    "precision_landings": generate_precision_landings,
    "head_hitter": generate_head_hitter,
    "simple_neo": generate_simple_neo,
}


def generate(family: str, seed: int, difficulty: int) -> dict:
    rng = random.Random(seed)
    if family == "mixed":
        selected_family = rng.choice(sorted(GENERATORS))
    else:
        selected_family = family
    course = GENERATORS[selected_family](rng, seed, difficulty)
    return compile_course(course)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate Parkourbot map JSON files.")
    parser.add_argument("--out", type=Path, default=Path("courses/generated"), help="Output directory.")
    parser.add_argument("--family", default="mixed", choices=["mixed", *sorted(GENERATORS)], help="Map family to generate.")
    parser.add_argument("--count", type=int, default=1, help="Number of maps to generate.")
    parser.add_argument("--seed", type=int, default=1, help="Base seed.")
    parser.add_argument("--difficulty", type=int, default=1, choices=range(1, 6), help="Difficulty from 1 to 5.")
    parser.add_argument("--list-families", action="store_true", help="List supported families and exit.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.list_families:
        for family in ["mixed", *sorted(GENERATORS)]:
            print(family)
        return

    args.out.mkdir(parents=True, exist_ok=True)
    for i in range(args.count):
        seed = args.seed + i
        map_data = generate(args.family, seed, args.difficulty)
        family = map_data["family"]
        path = args.out / f"{family}_{seed:06d}.json"
        path.write_text(json.dumps(map_data, indent=2) + "\n", encoding="utf-8")
        print(path)


if __name__ == "__main__":
    main()

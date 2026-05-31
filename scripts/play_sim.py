#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sim import ParkourEnv, load_map
from viewer.pygame_viewer import PygameViewer


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Launch the Parkourbot pygame sim viewer.")
    parser.add_argument(
        "--map",
        type=Path,
        default=Path("courses/generated/straight_gaps_000042.json"),
        help="Compiled map JSON to load.",
    )
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    parser.add_argument("--fov", type=float, default=100.0)
    parser.add_argument("--fps", type=int, default=120, help="Viewer render/input FPS.")
    parser.add_argument("--windowed", action="store_true", help="Run in a window instead of fullscreen.")
    parser.add_argument(
        "--smoke-frames",
        type=int,
        default=None,
        help="Render this many frames and exit. Useful for automated checks.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    parkour_map = load_map(args.map)
    env = ParkourEnv(parkour_map)
    PygameViewer(
        env,
        width=args.width,
        height=args.height,
        fov_deg=args.fov,
        fullscreen=not args.windowed,
        target_fps=args.fps,
    ).run(max_frames=args.smoke_frames)


if __name__ == "__main__":
    main()

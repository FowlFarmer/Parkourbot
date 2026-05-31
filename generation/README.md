# Generation

The `generation` component owns code that procedurally creates parkour map JSON files for the simulator.

It should generate human-play maps, training maps, teacher-RL curricula, and held-out evaluation maps from seeds and generator configs. The simulator should not care whether a map came from a generator, a hand-authored file, or a future editor; it should receive the same compiled map JSON format.

Why this exists:

- Procedural generation gives the teacher and student many more layouts than hand-authored maps.
- Seeds make maps reproducible for debugging, evaluation, and research writeups.
- Generator configs make curriculum stages explicit.
- Generated JSON files are easy to inspect, replay, version, and load from the sim.

## Map Flow

```text
generator config + seed
-> generation code
-> compiled map JSON
-> sim loads block grid, spawn, goal, and metadata
```

The generator may think in relative jumps or parkour segments. The output JSON should always use absolute integer block coordinates.

## Starter Usage

```bash
python generation/generate_maps.py --out courses/generated --family mixed --count 10 --seed 1
```

List supported starter families:

```bash
python generation/generate_maps.py --list-families
```

The starter generator only uses normal full blocks. Ladders, fences, panes, slime, ice, water, and other special blocks should be added later as separate curriculum families.

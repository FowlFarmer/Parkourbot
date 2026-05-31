# Sim

The `sim` component owns the authoritative Minecraft-like environment: world state, player state, movement physics, collision, camera state, rendering hooks, and the Gym-like reset/step API.

This should be headless and deterministic under a seed. Human play, scripted experts, training, inference, and replay should all call into this same simulator instead of maintaining separate physics paths.

Why this exists:

- Parkour transfer depends heavily on accurate movement physics.
- Training needs fast deterministic rollouts.
- Debugging requires one source of truth for player motion and collisions.
- The simulator must expose privileged state for experts while keeping deployed policy observations pixel-only.

Current first slice:

- Loads compiled map JSON files from `courses/generated`.
- Simulates a continuous player against integer-grid full blocks.
- Runs movement at 20 Hz.
- Exposes a small `ParkourEnv.reset()` / `ParkourEnv.step(action)` API.
- Uses Minecraft-reference constants for player width, hitbox heights, eye heights, gravity, jump velocity, drag, normal-block slipperiness, walk speed, sprint speed, and sneak speed.
- Implements first-pass sneaking with lower eye height, shorter hitbox, 30% movement speed, and edge prevention that allows overhang while at least one footprint corner remains supported.
- Still needs trace-based validation against a specific Java Edition version before claiming byte-for-byte identical movement.

## Current Minecraft-Reference Constants

These constants are currently defined in `sim/env.py`:

| Constant | Value | Meaning |
| --- | ---: | --- |
| `TICK_RATE` | `20.0` | Minecraft game ticks per second. |
| `DT` | `0.05` | Seconds per sim tick. |
| `PLAYER_WIDTH` | `0.6` | Player AABB width/depth in blocks. |
| `PLAYER_HEIGHT` | `1.8` | Standing player AABB height in blocks. |
| `SNEAK_HEIGHT` | `1.5` | Sneaking player AABB height in blocks. |
| `EYE_HEIGHT` | `1.62` | Standing camera/eye height above feet. |
| `SNEAK_EYE_HEIGHT` | `1.27` | Sneaking camera/eye height above feet. |
| `DEFAULT_BLOCK_SLIPPERINESS` | `0.6` | Normal block slipperiness. |
| `HORIZONTAL_DRAG` | `0.91` | Base horizontal drag. |
| `GROUND_FRICTION` | `0.546` | `0.6 * 0.91` normal-block ground friction. |
| `AIR_FRICTION` | `0.91` | Horizontal air friction. |
| `AIR_ACCELERATION` | `0.02` | Horizontal air-control acceleration. |
| `INPUT_FRICTION` | `0.98` | Vanilla movement input friction/scaling. |
| `FRICTION_INFLUENCE` | `0.21600002` | Java ground-acceleration normalization constant. |
| `BASE_MOVEMENT_SPEED` | `0.1` | Player movement attribute for walking. |
| `SPRINT_MOVEMENT_SPEED` | `0.13` | 30% sprint movement speed multiplier. |
| `GRAVITY` | `0.08` | Per-tick gravity. |
| `VERTICAL_DRAG` | `0.98` | Per-tick vertical velocity multiplier. |
| `JUMP_VELOCITY` | `0.42` | Initial jump Y velocity. |
| `SPRINT_JUMP_BOOST` | `0.2` | Horizontal boost applied when jumping while sprinting. |
| `WALK_SPEED_BPS` | `4.317` | Target steady walking speed in blocks/second. |
| `SPRINT_SPEED_BPS` | `5.612` | Target steady sprinting speed in blocks/second. |
| `SNEAK_SPEED_BPS` | `1.295` | Target steady sneaking speed in blocks/second. |

Ground acceleration follows the Java-style formula:

```text
accel = movement_speed * (0.21600002 / slipperiness^3)
```

On normal blocks, `slipperiness = 0.6`, so walking acceleration is approximately `0.1`, sprinting acceleration is approximately `0.13`, and the movement input is scaled by `0.98`. Sneaking applies an additional `0.3` input multiplier. Jump handling happens before selecting ground-vs-air acceleration for the tick, so a sprint jump receives the jump impulse and then uses air acceleration rather than another full ground acceleration. Movement is applied before drag/gravity so jump velocity is not reduced before the first airborne movement tick.

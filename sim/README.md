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
- Uses approximate Minecraft-like movement constants that should be validated and tightened later.

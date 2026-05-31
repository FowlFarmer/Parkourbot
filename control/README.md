# Control

The `control` component converts different input sources into the shared internal action representation used by the simulator.

Current shared action type: `control.actions.Action`.

Expected adapters include:

- Keyboard and mouse input for the local playable viewer.
- Policy outputs during training and inference.
- Scripted or search-based expert decisions.
- Recorded replay actions.
- Real Minecraft client inputs later.

Why this exists:

- The model should not press operating-system keys during sim training.
- Human input, policy input, expert input, and replay input should have identical simulator semantics.
- A shared action abstraction prevents the training environment and playable environment from drifting apart.

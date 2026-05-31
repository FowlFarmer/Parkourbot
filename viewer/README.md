# Viewer

The `viewer` component is the human-play interface for the simulator. It should create a window, read keyboard and mouse input, convert it through `control`, step the core simulator, and display rendered frames.

The viewer may include debug tools such as pause, reset, seed selection, single-tick stepping, velocity display, on-ground state, current action, camera angles, collision boxes, and success/failure markers.

Why this exists:

- The project needs a way to test the simulator with a real screen, mouse, and keyboard.
- Human playtesting is the fastest way to catch physics and collision bugs.
- Human demonstrations can later be recorded through the same action pathway used by policies and experts.
- The viewer must stay thin: it should not own separate game physics.

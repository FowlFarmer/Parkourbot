# Viewer

The `viewer` component is the human-play interface for the simulator. It should create a window, read keyboard and mouse input, convert it through `control`, step the core simulator, and display rendered frames.

The viewer may include debug tools such as pause, reset, seed selection, single-tick stepping, velocity display, on-ground state, current action, camera angles, collision boxes, and success/failure markers.

Current first slice:

- Uses `pygame`.
- Launches with `scripts/play_sim.py`.
- Captures mouse look and WASD/Space/Shift controls.
- Steps the shared `sim.ParkourEnv` at 20 Hz.
- Draws a simple first-person software-rendered block view using `assets/textures/wool.png`.
- Uses `assets/textures/skybox.png` as an equirectangular sphere-sampled global skybox background.
- Defaults to 100 degree FOV, configurable with `--fov`.
- Increases FOV by 10% while sprinting.
- Uses `R` for sprint, `Shift` or `C` for sneak edge prevention, and `Backspace` for reset.
- Runs fullscreen by default. Pass `--windowed` for a window.
- Renders and samples mouse look at 120 FPS by default while the simulator still steps movement at 20 Hz.
- Interpolates the human viewer pose between 20 Hz sim ticks for smoother local play.
- Sneak uses a 1.5-block hitbox, 1.27-block eye height, 30% movement speed, and edge prevention that allows overhang while at least one footprint corner remains supported.
- Shows a small debug HUD.

Run from the repo root:

```bash
.venv/bin/python scripts/play_sim.py --map courses/generated/straight_gaps_000042.json --fov 100
```

Why this exists:

- The project needs a way to test the simulator with a real screen, mouse, and keyboard.
- Human playtesting is the fastest way to catch physics and collision bugs.
- Human demonstrations can later be recorded through the same action pathway used by policies and experts.
- The viewer must stay thin: it should not own separate game physics.

# AGENTS.md

## Project Mission

Parkourbot is a pixels-first Minecraft parkour research project. The goal is to train a vision-action policy that can solve Minecraft-style parkour from rendered frames, while using a custom lightweight simulator to make data generation, curriculum learning, and reinforcement learning cheap enough to iterate quickly.

The intended path is:

1. Build a minimal Minecraft-like simulator with accurate player movement, block collisions, camera controls, and simple rendering.
2. Build a human-play viewer and record human demonstrations.
3. Train a privileged state-based RL teacher in the simulator.
4. Distill the privileged teacher into a pixel-only vision-action student.
5. Fine-tune the student with DAgger-style correction and/or RL.
6. Increase visual diversity through domain randomization.
7. Transfer into real Minecraft with real-client data and final fine-tuning.

Pixels are a hard requirement for the deployed policy. Privileged state is allowed for expert generation, training diagnostics, curriculum control, critics, and teacher policies.

## Core Research Bet

The most important transfer bottleneck is movement physics fidelity, not photorealistic graphics.

Prioritize matching Minecraft behavior for:

- 20 Hz game tick simulation.
- Per-tick gravity, drag, acceleration, friction, and collision resolution.
- Sprinting, jumping, air control, yaw/pitch effects, and edge behavior.
- Player bounding box dimensions and block collision boxes.
- Input semantics for movement keys, jump, sprint, sneak, and mouse deltas.

Rendering should start simple: flat colors, one block texture, clear silhouettes, simple skybox, fixed lighting. Visual complexity should be added only after the policy reliably solves geometry and timing.

## Simulator Design Principles

### Simulation Loop

Model physics at Minecraft tick rate unless there is a deliberate experiment proving another action rate is useful.

Default:

- Physics: 20 Hz.
- Policy actions: 20 Hz initially, with optional action repeat experiments at 10 Hz.
- Rendering: independent from physics, usually 60 FPS or configurable.
- Camera input: may update at render rate, but movement physics should apply at tick boundaries.

Keep the simulator deterministic under a seed. Determinism is essential for regression tests, expert debugging, and fair policy comparisons.

### Required Simulator Features

The first production-quality simulator should include:

- Axis-aligned block world.
- Player AABB collision.
- Minecraft-like ground, air, and jump dynamics.
- Camera yaw/pitch.
- Keyboard-style movement controls.
- RGB rendering from the player camera.
- Procedural course generation.
- Episode reset, success/failure detection, and timeout handling.
- Fast batched rollout support or a clear path to it.
- Dataset recording: observation, action, reward, done, privileged state, course seed, and metadata.

Do not overbuild inventory, mobs, crafting, lighting simulation, water, or full biome generation until parkour transfer requires them.

### Physics Accuracy

When implementing physics, prefer known Minecraft movement formulas, reverse-engineered references, or direct validation against a Minecraft client/server trace. Avoid "close enough" constants if exact behavior can be measured.

Every movement feature should have a small validation test:

- Jump height.
- Max sprint speed.
- Four-block jump feasibility.
- Air strafe behavior.
- Collision against block edges.
- Friction on ground.
- Falling trajectory over time.

If behavior differs from Minecraft, document whether the difference is intentional, temporary, or a bug.

Current Minecraft-reference constants in `sim/env.py`:

| Constant | Value |
| --- | ---: |
| `TICK_RATE` | `20.0` |
| `PLAYER_WIDTH` | `0.6` |
| `PLAYER_HEIGHT` | `1.8` |
| `SNEAK_HEIGHT` | `1.5` |
| `EYE_HEIGHT` | `1.62` |
| `SNEAK_EYE_HEIGHT` | `1.27` |
| `DEFAULT_BLOCK_SLIPPERINESS` | `0.6` |
| `HORIZONTAL_DRAG` | `0.91` |
| `GROUND_FRICTION` | `0.546` |
| `AIR_FRICTION` | `0.91` |
| `AIR_ACCELERATION` | `0.02` |
| `INPUT_FRICTION` | `0.98` |
| `FRICTION_INFLUENCE` | `0.21600002` |
| `BASE_MOVEMENT_SPEED` | `0.1` |
| `SPRINT_MOVEMENT_SPEED` | `0.13` |
| `GRAVITY` | `0.08` |
| `VERTICAL_DRAG` | `0.98` |
| `JUMP_VELOCITY` | `0.42` |
| `SPRINT_JUMP_BOOST` | `0.2` |
| `WALK_SPEED_BPS` | `4.317` |
| `SPRINT_SPEED_BPS` | `5.612` |
| `SNEAK_SPEED_BPS` | `1.295` |

Do not change these constants casually. If a constant changes, update `sim/README.md`, `research_paper.md`, and the validation tests or notes in the same change.

Ground acceleration should use the Java-style formula `movement_speed * (0.21600002 / slipperiness^3)`, with the vanilla-style `0.98` input friction applied to movement input, followed by movement and then friction/drag. Jump handling should happen before selecting ground-vs-air acceleration for that tick, so a sprint jump does not receive both full ground acceleration and sprint-jump boost in the same movement step. Avoid replacing this with a target-speed fit unless the research notes explain the reason and validation evidence.

## Observation And Action Spaces

### Deployed Observation

The deployed policy should consume only sensors available in real Minecraft:

- RGB frame.
- Optional previous RGB frames.
- Optional previous actions.
- Optional HUD/crosshair if intentionally present in the renderer.

Do not feed player position, velocity, target coordinates, or block maps into the deployed policy.

### Training-Only Privileged State

Privileged state is encouraged for:

- Expert planning.
- Teacher policies.
- Curriculum selection.
- Reward shaping.
- Value functions or critics during RL.
- Debug overlays and metrics.

Keep privileged-state interfaces clearly separated from pixel-policy interfaces.

### Action Space

Start with a discrete or hybrid action space:

- Movement key combo: forward/back/left/right/noop combinations.
- Jump: binary.
- Sprint: binary.
- Sneak: binary only when needed for specific course types.
- Yaw delta: small discrete bins, for example `[-8, -4, -2, 0, 2, 4, 8]` degrees.
- Pitch delta: small discrete bins, for example `[-4, -2, 0, 2, 4]` degrees.

Continuous camera deltas can be added later after discrete control is stable.

## Training Pipeline

### Phase 1: Human Demonstrations

Build the human-play viewer and recorder first. The user should be able to play procedural parkour maps with local keyboard, mouse, and screen while the system records:

- RGB observation.
- Human action through the shared action abstraction.
- Privileged simulator state for analysis.
- Course seed and generator parameters.
- Success/failure label.
- Timing metadata.

Use this data to validate simulator controls, rendering, action recording, dataset format, and human-play ergonomics. Do not train an early pixel behavior-cloning policy from human demos as a required stage; the first learned policy in the main pipeline is the privileged state RL teacher.

### Phase 2: Privileged State RL Teacher

Train a teacher policy that sees simulator state, not pixels. The teacher may observe:

- Player position.
- Velocity.
- Yaw and pitch.
- On-ground flag.
- Local block layout.
- Target platform information.
- Course progress.

The teacher should use the same shared action abstraction as human play and pixel student inference.

PPO is the first reasonable baseline for this state-based teacher. Scripted controllers, search, A*, beam search, or MPC-style planners remain useful optional tools for diagnostics, curriculum bootstrapping, and comparison, but the current primary research path is a trained privileged RL teacher.

### Phase 3: Pixel Student Distillation

Roll out the privileged teacher on procedural courses and record teacher demonstrations as pixel-student data:

- RGB observation.
- Previous action if used by the learner.
- Teacher action.
- Privileged state for analysis only.
- Course seed and generator parameters.
- Success/failure label.
- Timing metadata.

Train the pixel student to imitate teacher actions from RGB history. The student must not consume privileged state.

Recommended first student architecture:

- Input: `84x84` or `128x128` RGB.
- Vision encoder: small CNN or ResNet-style CNN.
- Memory: GRU or small Transformer.
- Heads: separate categorical heads for movement, jump, sprint, yaw, and pitch.

Use memory. A single frame is not enough to infer velocity, recent acceleration, and jump timing.

Train with:

- Action cross-entropy losses.
- Balanced sampling across course types and difficulty.
- Dataset splits by course seed, not by frame.
- Metrics by skill type, not just average loss.

### Phase 4: DAgger And Pixel RL Fine-Tuning

After distillation works, collect student failures and ask the privileged teacher for corrective actions. Fine-tune in sim with RL only after the student has stable closed-loop behavior.

Reasonable baselines:

- PPO for discrete/hybrid actions.
- IMPALA-style distributed actor learner if scaling rollouts.
- RL from recurrent policies once imitation has stabilized behavior.

Use shaped rewards carefully:

- Forward progress along course.
- Reaching target platforms.
- Maintaining speed where useful.
- Penalty for falling.
- Small action smoothness penalty for camera jitter.

Success rate on held-out procedural courses is more important than training reward.

### Phase 5: Visual Domain Randomization

Once the policy solves red-wool/simple-render courses, randomize visuals:

- Block color and texture.
- Ground patterns.
- Sky color.
- Fog.
- Lighting direction/intensity.
- FOV.
- Resolution and antialiasing.
- Crosshair on/off.
- Camera noise.
- Mild blur or compression artifacts.
- Background clutter.

Make visual randomization gradual. Do not bury a weak motor policy under texture chaos too early.

### Phase 6: Real Minecraft Transfer

Final transfer should include real Minecraft frames.

Collect data from:

- The trained policy controlling a Minecraft client.
- Scripted or search-based Minecraft agents.
- Human demonstrations.
- Existing MineRL-like recordings if compatible with the action space.

Fine-tune on mixtures of sim and real data. Keep sim data in the mix to prevent forgetting geometry and timing.

## Curriculum

Start with extremely simple courses and increase difficulty only when held-out success is reliable.

Suggested order:

1. Flat walking to visible target blocks.
2. One-block forward jumps.
3. Two-block gaps.
4. Three-block sprint jumps.
5. Four-block sprint jumps.
6. Height changes.
7. Diagonal jumps.
8. Turning jumps.
9. Momentum chains.
10. Head-hitter jumps.
11. Neo-style jumps.
12. Slabs, ladders, fences, ice, slime, and other special blocks.
13. Long multi-skill courses.

Randomize from the beginning:

- Start position.
- Start yaw.
- Platform offsets.
- Platform width.
- Course direction.
- Gap length within the current difficulty band.

Avoid training only on perfectly centered jumps. Recovery from small errors is a core skill.

## Evaluation

Every experiment should report:

- Success rate by course family.
- Success rate on held-out seeds.
- Average completion time.
- Fall rate.
- Timeout rate.
- Per-action entropy.
- Camera jitter.
- Generalization to unseen textures.
- Generalization to unseen course layouts.

For transfer experiments, also report:

- Sim success.
- Real Minecraft success.
- Failure mode categories.
- Physics mismatch observations.

Evaluation courses should be generated from seeds excluded from training.

## Engineering Standards

Keep boundaries clean:

- `sim`: deterministic physics, collision, rendering, episode API.
- `control`: adapters from human input, policy output, experts, replay, and real Minecraft control into the shared action abstraction.
- `viewer`: human-play interface for screen, keyboard, mouse, and simulator debug overlays.
- `courses`: procedural generation and curriculum definitions.
- `generation`: code that emits compiled map JSON files from seeds, families, and generator configs.
- `experts`: privileged planners/controllers.
- `datasets`: rollout storage and loading.
- `policies`: model architectures.
- `training`: IL/RL loops and experiment configs.
- `eval`: benchmark suites and reporting.
- `minecraft`: real-client integration and trace collection.

Prefer small, testable modules over a monolithic simulator loop.

Each architecture folder has a `README.md` explaining what that component does and why it exists:

- [sim/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/sim/README.md)
- [control/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/control/README.md)
- [viewer/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/viewer/README.md)
- [courses/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/courses/README.md)
- [generation/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/generation/README.md)
- [experts/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/experts/README.md)
- [datasets/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/datasets/README.md)
- [policies/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/policies/README.md)
- [training/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/training/README.md)
- [eval/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/eval/README.md)
- [minecraft/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/minecraft/README.md)

When changing a component's purpose, boundaries, or responsibilities, update its README in the same change.

The current human-side viewer uses `pygame` and launches from the repo root with:

```bash
.venv/bin/python scripts/play_sim.py --map courses/generated/straight_gaps_000042.json
```

Every major behavior should be seedable and reproducible. Config files should fully describe an experiment, including simulator version, course generator, policy architecture, dataset, randomization settings, and training hyperparameters.

## Research Documentation

Keep [research_paper.md](/Users/theodore/Desktop/Repositories/Parkourbot/research_paper.md) updated as the living research record for the project.

Whenever making a key change to architecture, simulator design, physics strategy, training process, action/observation space, model architecture, curriculum, evaluation, or transfer plan:

- Update `AGENTS.md` if the change affects how future agents should work.
- Update `research_paper.md` with the reasoning behind the change.
- Preserve important old decisions as history instead of deleting them.
- Use wording like: "We initially tried X because Y. We observed Z. We pivoted to A because B."
- Record failed approaches, abandoned assumptions, and open questions when they explain why the current system exists.

The research document should eventually be usable as source material for a PDF-style research writeup, so architecture decisions need reasons, not just final conclusions.

## Testing Expectations

Minimum tests before trusting training results:

- Physics regression tests.
- Collision edge-case tests.
- Course generator validity tests.
- Renderer smoke tests.
- Dataset serialization round-trip tests.
- Policy forward-pass shape tests.
- Deterministic rollout tests under fixed seeds.

When a policy improves, preserve the evaluation config and checkpoint metadata needed to reproduce the result.

## Research References To Keep In Mind

The project should stay informed by these families of methods:

- Behavior cloning from expert demonstrations.
- DAgger-style dataset aggregation for correcting compounding errors.
- PPO and recurrent PPO for visual RL.
- Privileged teacher to pixel-student distillation.
- Domain randomization for sim-to-real transfer.
- Recurrent policies for partial observability.
- Action chunking and temporal ensembling when action jitter becomes a problem.
- Diffusion-style action policies only if continuous, multimodal control becomes important later.

For this project, start simple:

CNN + GRU + discrete action heads is the first serious baseline.

Do not start with a giant VLA, large ViT, or diffusion policy unless the simpler baseline has clearly hit an architectural ceiling.

## Things To Avoid

- Training pure RL from pixels before a privileged expert exists.
- Spending early effort on photorealism instead of movement fidelity.
- Feeding privileged state to the deployed pixel policy.
- Evaluating on the same procedural seeds used for training.
- Training only on centered jumps.
- Building a full Minecraft clone before the parkour loop works.
- Letting visual randomization hide physics or curriculum bugs.
- Optimizing average reward while ignoring course-family success rates.

## Immediate Milestone

The first useful milestone is a deterministic prototype that can:

1. Generate a simple red-block gap-jump course.
2. Simulate Minecraft-like player movement at 20 Hz.
3. Render first-person RGB frames.
4. Let the user play with keyboard, mouse, and screen.
5. Record human trajectories through the shared action abstraction.
6. Replay recorded trajectories deterministically for debugging.
7. Validate that recorded RGB, actions, privileged state, course seeds, and timing metadata align.

The next milestone is a privileged state-based RL teacher and teacher-to-pixel-student distillation. Everything else should support these milestones unless the project direction changes.

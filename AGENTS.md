# AGENTS.md

## Project Mission

Parkourbot is a pixels-first Minecraft parkour research project. The goal is to train a vision-action policy that can solve Minecraft-style parkour from rendered frames, while using a custom lightweight simulator to make data generation, curriculum learning, and reinforcement learning cheap enough to iterate quickly.

The intended path is:

1. Build a minimal Minecraft-like simulator with accurate player movement, block collisions, camera controls, and simple rendering.
2. Generate procedural parkour courses and privileged expert rollouts.
3. Train a pixel policy by imitation learning.
4. Fine-tune with RL in the simulator.
5. Increase visual diversity through domain randomization.
6. Transfer into real Minecraft with real-client data and final fine-tuning.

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

### Phase 1: Privileged Expert

Build an expert that sees simulator state, not pixels. Reasonable expert approaches:

- Hand-coded controller for simple jumps.
- Search or trajectory optimization over input sequences.
- A* or beam search over short-horizon action sequences.
- MPC-style receding horizon planner.
- Privileged RL teacher.

The expert should produce clean trajectories with enough diversity, not just perfect centerline solutions.

Record:

- RGB observation.
- Previous action if used by the learner.
- Expert action.
- Privileged state.
- Course seed and generator parameters.
- Success/failure label.
- Timing metadata.

### Phase 2: Imitation Learning

Train the first pixel policy with behavior cloning.

Recommended first architecture:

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

### Phase 3: RL Fine-Tuning

After imitation learning works, fine-tune in sim with RL.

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

### Phase 4: Visual Domain Randomization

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

### Phase 5: Real Minecraft Transfer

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
- [experts/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/experts/README.md)
- [datasets/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/datasets/README.md)
- [policies/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/policies/README.md)
- [training/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/training/README.md)
- [eval/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/eval/README.md)
- [minecraft/README.md](/Users/theodore/Desktop/Repositories/Parkourbot/minecraft/README.md)

When changing a component's purpose, boundaries, or responsibilities, update its README in the same change.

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
4. Run a privileged scripted expert.
5. Record expert trajectories.
6. Train a tiny CNN-GRU behavior cloning policy.
7. Evaluate held-out course seeds.

Everything else should support that milestone unless the project direction changes.

# Parkourbot Research Notes

This document is the living research draft for Parkourbot. It is intentionally plain and easy to edit. It should preserve not just the current architecture, but also the reasoning behind decisions, failed attempts, pivots, and open questions. The goal is for this file to eventually become the source material for a PDF-style research writeup.

Do not delete important previous decisions when the project changes direction. Rewrite them as history: "We initially tried X because Y. We observed Z. We pivoted to A because B." The history is part of the research.

## Working Title

Training a Pixels-First Vision-Action Policy for Minecraft Parkour Using a Lightweight Physics-Accurate Simulator

## Research Goal

The project aims to train an agent that can perform Minecraft-style parkour from pixels. The final deployed policy should use rendered visual observations and output actions equivalent to keyboard and mouse control. It should not rely on privileged simulator state such as exact position, velocity, block coordinates, target coordinates, or a precomputed voxel map.

The central challenge is learning long-horizon movement, timing, and camera control from images in an environment where small errors in jump timing, speed, angle, or collision behavior can cause failure.

## Core Hypothesis

For Minecraft parkour, transfer performance depends more on accurate movement physics than on photorealistic rendering.

The agent must learn motor skills that depend on:

- Sprint acceleration.
- Jump impulse.
- Gravity.
- Friction.
- Ground and air control.
- Collision resolution.
- Edge behavior.
- Camera yaw/pitch control.
- 20 Hz game tick timing.

If these are wrong, a policy may learn jump timing or momentum behavior that works in the simulator but fails in real Minecraft. By contrast, visuals can begin simple because early parkour learning mainly requires recognizing block geometry, free space, target platforms, and camera orientation.

## Why Build A Custom Simulator

A real Minecraft client is too slow and cumbersome for early large-scale learning. Training a pixel policy needs many resets, many rollouts, many procedural courses, and fast iteration on rewards and curriculum.

A custom simulator gives:

- Fast headless rollout.
- Deterministic seeds.
- Procedural course generation.
- Easy privileged-state access for experts and diagnostics.
- Simple dataset recording.
- Simplified rendering for early learning.
- Control over curriculum and domain randomization.
- The ability to run policy, expert, and human-control modes through the same environment.

The custom simulator is not intended to become a full Minecraft clone. It should clone only the parts needed for parkour first: block geometry, player physics, collision, camera, controls, and first-person rendering.

## High-Level Approach

The intended training process is:

1. Build a lightweight Minecraft-like simulator with accurate player movement and block collisions.
2. Build a human-play viewer so the simulator can be tested with local mouse, keyboard, and screen.
3. Record human demonstrations on procedural maps to validate controls, rendering, dataset capture, replay, and human-play ergonomics.
4. Train a privileged state-based RL teacher that sees simulator state, not pixels.
5. Roll out the privileged teacher on many procedural courses and record RGB observations paired with teacher actions.
6. Distill the privileged teacher into a vision-action student that only sees pixels.
7. Use DAgger-style correction and/or RL fine-tuning to improve the pixel student.
8. Add visual domain randomization.
9. Collect real Minecraft data and fine-tune for transfer.

The final policy sees pixels. The teacher/expert may see privileged state.

This project direction is: human demonstrations first for grounded infrastructure and natural behavior, privileged state RL second as the first learned policy, and pixel student distillation third for the final vision-action policy.

## Proposed Simulator Architecture

The simulator should be split into three major surfaces that share one authoritative core.

There should be one core simulator, and many control or display adapters around it. Human play, model inference, scripted experts, replay, and training should all use the same physics and action semantics.

### Core Simulator

The core simulator owns the world state and deterministic update logic.

Responsibilities:

- Store block world and course layout.
- Store player position, velocity, yaw, pitch, and grounded state.
- Apply keyboard/mouse-style actions.
- Simulate movement and collision.
- Render RGB observations.
- Reset from procedural seeds.
- Determine reward, success, failure, and timeout.
- Expose a Gym-like API for training.

Expected API shape:

```python
obs, info = env.reset(seed=seed, course_config=config)
obs, reward, terminated, truncated, info = env.step(action)
rgb = env.render(mode="rgb_array")
```

The simulator should be deterministic under a seed.

### Physics System

Physics should update at Minecraft's game tick rate, which is 20 Hz. Rendering can be separate and faster. The movement model should approximate or match Minecraft Java movement behavior as closely as possible.

Important physics features:

- Player AABB collision against blocks.
- Ground friction.
- Air movement.
- Jump impulse.
- Gravity.
- Sprint movement.
- Sneak if needed later.
- Step and edge behavior.
- Collision response along axes.
- Yaw-dependent movement direction.

The first sim should validate jump height, sprint speed, four-block jump feasibility, falling trajectory, collision behavior, and friction behavior against known Minecraft behavior or captured traces.

### Renderer

Rendering starts simple. It does not need full Minecraft lighting, texture atlases, inventory, mobs, terrain, or shaders.

Initial renderer:

- First-person RGB.
- Simple block meshes or raycast rendering.
- Red wool or flat red block texture.
- Basic skybox.
- Fixed FOV.
- Fixed lighting.

Later renderer:

- Randomized textures.
- Randomized block palettes.
- Ground patterns.
- FOV variation.
- Lighting/fog changes.
- HUD/crosshair toggles.
- Mild blur/compression/noise.
- Real Minecraft-like texture packs.

### Shared Action Abstraction

A key architectural requirement is a separate system that converts different control sources into the same internal action format.

Human input, model output, scripted expert output, replay files, and real Minecraft control should all map to a shared action abstraction.

Example action:

```python
class Action:
    forward: bool
    back: bool
    left: bool
    right: bool
    jump: bool
    sprint: bool
    sneak: bool
    yaw_delta: float
    pitch_delta: float
```

This separation matters because the model should not "press OS keys" during training. In training, it should call the simulator directly. The human-play interface may read real keyboard and mouse events, but those events should still be converted into the same internal action format before reaching the simulator.

### Control Adapters

Suggested adapters:

- `KeyboardMouseAdapter`: Converts local keyboard and mouse input into simulator actions.
- `PolicyAdapter`: Converts model outputs into simulator actions.
- `ScriptedExpertAdapter`: Converts privileged expert decisions into simulator actions.
- `ReplayAdapter`: Replays recorded actions into the simulator.
- `MinecraftClientAdapter`: Later converts policy actions into actual Minecraft client inputs.

This architecture allows:

- Headless training.
- Human playtesting.
- Human demonstration recording.
- Expert dataset generation.
- Model evaluation.
- Replay debugging.
- Real Minecraft transfer.

### Human Play Interface

The project needs an interface-side component that allows a person on their computer to play the sim with mouse, keyboard, and screen.

This should be a thin app around the same core simulator.

Responsibilities:

- Create a window.
- Capture keyboard and mouse input.
- Convert input to the shared action format.
- Step the simulator.
- Render frames to the screen.
- Support reset, pause, seed selection, and debug overlays.

Useful debug overlays:

- Player position.
- Velocity.
- Yaw/pitch.
- On-ground flag.
- Current action.
- Current tick.
- Course seed.
- Collision box.
- Success/failure state.

This interface should not implement separate physics. It is only a display and input shell around the core simulator.

### Training And Inference Interface

Training should be headless and batched where possible.

Policy loop:

```text
RGB observation
-> model
-> action distribution or action prediction
-> PolicyAdapter
-> Action
-> env.step(action)
-> next RGB observation
```

The training system should support:

- Behavior cloning from expert data.
- RL fine-tuning.
- Dataset recording and loading.
- Vectorized environments.
- Evaluation on held-out seeds.
- Checkpointing.
- Experiment configs.

### Repository Component Map

We added architecture folders before implementation so each subsystem has an explicit boundary and local explanation of what belongs there.

Current component folders:

- `sim`: authoritative deterministic simulator, physics, collision, rendering hooks, and environment API.
- `control`: adapters from keyboard/mouse, policies, experts, replays, and real Minecraft control into the shared action abstraction.
- `viewer`: human-play interface around the core simulator.
- `courses`: procedural parkour generation, curriculum, course metadata, and layout validation.
- `generation`: procedural map generation code that emits compiled JSON maps from seeds and generator configs.
- `experts`: privileged controllers and planners for demonstration generation.
- `datasets`: rollout recording, loading, metadata, splits, and replay support.
- `policies`: vision-action model definitions and policy wrappers.
- `training`: imitation learning, RL fine-tuning, configs, checkpoints, and metrics.
- `eval`: benchmark suites, held-out seeds, evaluation runners, and reports.
- `minecraft`: real-client integration, real-frame capture, physics traces, and transfer evaluation.

Reason for this choice: the project has several modes that must share the same simulator behavior, including human play, model training, expert generation, replay, and real Minecraft transfer. Separate folders make it harder for these responsibilities to collapse into one monolithic loop or duplicate physics/control semantics.

Map generation should use a two-level representation. The generator can reason in relative parkour segments such as gaps, diagonal jumps, head-hitters, and simple neos. The compiled JSON consumed by the simulator should use absolute integer block coordinates. This keeps the simulator simple while keeping course authoring and procedural generation ergonomic.

## Observation Design

The deployed policy should consume only real-observable data:

- RGB frame.
- Possibly stacked previous frames.
- Possibly previous actions.

Memory is important. A single frame does not expose player velocity or recent jump timing. The first serious baseline should use either stacked frames or a recurrent model. A small CNN plus GRU is the preferred initial architecture.

Privileged observations can be used for experts, critics, debugging, and curriculum, but should remain separate from the deployed pixel policy.

## Action Design

Initial action space should be discrete or hybrid, not fully continuous.

Suggested action components:

- Movement key combination.
- Jump binary.
- Sprint binary.
- Sneak binary if needed.
- Yaw delta bin.
- Pitch delta bin.

Starting yaw bins could be:

```text
[-8, -4, -2, 0, 2, 4, 8] degrees
```

Starting pitch bins could be:

```text
[-4, -2, 0, 2, 4] degrees
```

Discrete camera bins simplify early learning and reduce unstable camera jitter. Continuous mouse deltas can be tested later.

## Model Architecture

The first serious baseline should be simple:

```text
RGB frame or frame stack
-> CNN encoder
-> GRU
-> separate action heads
```

Heads:

- Movement head.
- Jump head.
- Sprint head.
- Yaw head.
- Pitch head.

The model should be small enough to train quickly and debug easily. A large ViT, VLA, or diffusion policy is not the first baseline. Those become interesting only if simpler recurrent pixel policies clearly fail.

Why CNN plus GRU:

- Minecraft parkour visuals are structured and simple early on.
- CNNs are efficient for low-resolution images.
- GRU memory helps infer velocity and timing.
- Recurrent policies are a standard response to partial observability.
- Separate action heads make debugging easier.

## Human Demonstrations And Privileged Teacher

The project should not begin with pure RL from pixels. That is likely too sample-inefficient.

The chosen pipeline is:

```text
human demonstrations
-> privileged state-based RL teacher
-> teacher rollout dataset with RGB + teacher actions
-> distilled vision-action student
```

Human demonstrations come first because they validate the simulator, viewer, input handling, recorder, replay path, dataset format, and human-play ergonomics. They also provide natural movement, hesitation, correction, and camera behavior that may be hard to script.

The privileged teacher comes second because human data is expensive and limited. A state-based RL teacher can train across many procedural courses while seeing clean simulator information such as position, velocity, yaw/pitch, grounded state, block layout, and target information. This makes learning far easier than pixel RL while still producing actions that can be distilled into a pixel-only student.

The privileged teacher is a trained model, unlike scripted or search-based experts. It is allowed to see privileged state during teacher training and teacher rollout. The final student is not allowed to see privileged state.

Other possible expert methods remain useful as optional tools:

- Scripted controller for simple gap jumps.
- Short-horizon action search.
- Beam search over discrete inputs.
- A* over coarse movement states.
- MPC-style controller.

These may be added later for diagnostics, curriculum bootstrapping, or teacher comparison. The main research path is currently human demos followed by privileged state RL teacher and pixel student distillation.

The teacher should generate varied trajectories, including non-centered starts and recovery behavior. Perfect centerline-only demonstrations may produce a brittle student.

## Training Strategy

### Human Demonstration Capture First

Start with human demonstration capture, not a human-demo pixel policy.

Record:

- RGB frames.
- Human actions through the shared action abstraction.
- Privileged state for analysis.
- Course seed and generator parameters.
- Success/failure metadata.
- Timing metadata.

Then verify:

- Recorded trajectories replay deterministically.
- RGB frames line up with actions.
- Human actions use the same semantics as future teacher and student policies.
- Course seeds regenerate the same layouts.

We intentionally do not require training a pixel behavior-cloning policy directly from human demonstrations before the teacher. Human demos are infrastructure validation, qualitative reference behavior, and possible later comparison data. The first learned policy in the main research path is the privileged state RL teacher.

### Privileged State RL Teacher

After the human-demo pipeline works, train a state-based RL teacher.

Teacher observation may include:

- Player position.
- Velocity.
- Yaw and pitch.
- On-ground flag.
- Local block layout.
- Target platform information.
- Course progress.

Teacher actions should use the same shared action abstraction as human play and student inference.

PPO is a reasonable first RL baseline for the privileged teacher. The teacher can be smaller than the pixel student because its observation is structured and low-dimensional.

### Teacher-To-Student Distillation

After the teacher solves procedural courses, roll it out while recording:

- RGB observations.
- Teacher actions.
- Privileged state for analysis.
- Course seed and generator parameters.
- Success/failure metadata.

Train the pixel student to imitate teacher actions from RGB history. The student should not receive privileged state.

The student architecture should initially be CNN plus GRU with separate action heads.

### DAgger-Style Correction

If the pixel student fails from compounding errors, use dataset aggregation:

1. Run the learned policy.
2. Detect states where it drifts or fails.
3. Ask the privileged teacher for corrective actions.
4. Add those states to the dataset.
5. Retrain.

This is likely important because parkour has narrow success regions.

### Pixel RL Fine-Tuning

After distillation works, fine-tune the pixel student with RL if needed.

Recurrent PPO may be needed because the policy has memory.

Rewards should include:

- Forward progress.
- Reaching platforms.
- Completion.
- Falling penalty.
- Timeout penalty.
- Mild camera smoothness penalty if jitter emerges.

Avoid optimizing reward without tracking held-out success rate by course family.

## Curriculum Design

The curriculum should start simple and increase only after success is reliable.

Suggested order:

1. Walk to visible target.
2. One-block jump.
3. Two-block gap.
4. Three-block sprint jump.
5. Four-block sprint jump.
6. Height changes.
7. Diagonal jumps.
8. Turning jumps.
9. Momentum chains.
10. Head-hitters.
11. Neo-style jumps.
12. Slabs, ladders, fences, ice, slime, and other special block types.
13. Full mixed courses.

Randomize early:

- Start yaw.
- Start position.
- Platform offset.
- Platform width.
- Course direction.
- Gap length.

Reason: the policy must learn recovery and correction, not just memorize one centered path.

## Domain Randomization

Visual domain randomization should happen after basic motor skill is learned.

Randomization targets:

- Block textures.
- Block colors.
- Ground patterns.
- Sky color.
- Fog.
- Lighting.
- FOV.
- Camera noise.
- Compression artifacts.
- Crosshair/HUD.
- Background clutter.

The reason to delay heavy visual randomization is that early failures should be easy to diagnose. If motor skill, physics, curriculum, and visual complexity are all changing at once, it becomes difficult to know what failed.

## Real Minecraft Transfer

The final system should transfer into a real Minecraft client.

Possible data sources:

- Policy controlling real Minecraft.
- Human demonstrations.
- Scripted or search-based bots in real Minecraft.
- Existing MineRL-style recordings if action format is compatible.

Fine-tuning should mix sim and real data. Real data improves visual and physics transfer. Sim data helps retain course diversity and prevents forgetting.

The later `MinecraftClientAdapter` should convert the same internal action representation into real keyboard/mouse inputs or client API commands.

## Evaluation Plan

Report:

- Success rate by course family.
- Held-out seed success.
- Completion time.
- Fall rate.
- Timeout rate.
- Camera jitter.
- Action entropy.
- Generalization to unseen course layouts.
- Generalization to unseen textures.
- Sim-to-real success when available.

Evaluation should use held-out procedural seeds. Never evaluate only on training seeds.

## Initial Milestone

The first meaningful milestone is:

1. Deterministic core simulator.
2. Red-block gap-jump course generator.
3. Minecraft-like 20 Hz player movement.
4. First-person RGB renderer.
5. Shared action abstraction.
6. Human playable viewer.
7. Human demonstration recorder.
8. Deterministic replay of human demonstrations.
9. Validation that RGB, actions, privileged state, course seeds, and timing metadata align.

This milestone proves the first infrastructure loop: playable sim, human data, replay, and dataset integrity. The next milestone is a privileged state-based RL teacher and teacher-to-pixel-student distillation.

## Current Architecture Decision History

### Decision: Pixels Are Mandatory For The Deployed Policy

We decided that the deployed policy must use pixels because the research goal is vision-action learning, not state-based control. Privileged state is still useful for experts and training support, but it should not be part of the final policy input.

### Decision: Build A Lightweight Custom Simulator

We chose a custom simulator because real Minecraft is too slow and awkward for early policy iteration. The custom simulator allows deterministic fast rollouts, procedural resets, and privileged expert access.

### Decision: Prioritize Physics Accuracy Over Visual Realism

We decided that movement physics fidelity is more important than early visual fidelity. Minecraft parkour is highly sensitive to tick timing, acceleration, jump physics, collision, and friction. Visuals can begin abstract and become more realistic through domain randomization.

### Decision: Use Human Demos Before Privileged Teacher Before Pixel Student

We initially framed the plan as privileged expert demonstrations before pixel RL because pixel RL is sample-inefficient and hard to debug. We then considered training a small pixel behavior-cloning policy from human demos before the teacher as a pipeline smoke test. We pivoted away from making that a required stage because it distracts from the main research path and may spend effort on a knowingly weak baseline. The current staged pipeline is: record human demonstrations first for simulator, input, replay, and dataset validation; train a privileged state-based RL teacher second as the first learned policy; then distill that teacher into a pixel-only student. Human demos validate the simulator and provide natural behavior. The privileged teacher provides scalable competence. The distilled student preserves the final pixels-only research goal.

### Decision: Use A Shared Action Abstraction

We decided that human input, model inference, scripted experts, replay, and real Minecraft control should all map through the same internal action format. This keeps physics and control semantics consistent across training, testing, and play.

### Decision: Build A Separate Human Play Interface Around The Same Core Sim

We decided to build a local interactive viewer for mouse, keyboard, and screen testing. This viewer should not own physics. It should be a thin shell around the core simulator so human playtesting and model training use the same environment.

### Decision: Add Architecture Folders With Local README Files

We added component folders with README files before implementation because the project has multiple systems that need clear boundaries from the beginning. The simulator, control adapters, viewer, courses, experts, datasets, policies, training, evaluation, and real Minecraft integration each have different responsibilities. The README files explain what each component does and why it exists so future changes can stay aligned with the research architecture.

### Decision: Generate Maps As Compiled JSON From Seeded Generators

We decided that the simulator should consume compiled JSON maps with absolute integer block coordinates. Generation code can use higher-level relative parkour segments because that is easier for humans and curricula, but the simulator should receive a simple block grid, spawn, goal, and metadata. This lets generated maps, hand-authored maps, and future editor-created maps all enter the simulator through the same format.

### Decision: Start The Human-Side Interface With Pygame

We added `pygame` as the first viewer dependency and built a local launch script around it. This gives the project an immediate mouse, keyboard, and screen loop while keeping the simulator itself separate from the viewer. The current renderer is a simple software-projected first-person block view, not a final renderer. The purpose of this stage is to validate the shared action abstraction, map loading, 20 Hz stepping, collision loop, and human playtesting workflow before investing in a more sophisticated renderer.

### Decision: Store Block Textures Under Assets

We moved the initial wool texture to `assets/textures/wool.png` and wired it into the pygame viewer. The first renderer tints the wool luminance texture by block color and projects it onto faces. This keeps early visuals closer to Minecraft while still using a simple software renderer.

### Decision: Start With CNN-GRU Instead Of A Large Vision Model

We chose a small CNN plus GRU as the first architecture because early visuals are simple, memory is necessary for velocity and timing, and the baseline should be fast to train and easy to debug. Larger models can be introduced later if the simple baseline fails for architectural reasons.

## Open Questions

- Which implementation language should own the simulator core: Python first, Rust first, C++ first, or a hybrid?
- Should rendering begin with a simple software/raycast renderer or a GPU mesh renderer?
- What is the best source of exact Minecraft Java movement constants and validation traces?
- Should the first expert be scripted or search-based?
- How many action bins are needed for yaw and pitch?
- Should policy actions run at 20 Hz or use action repeat at 10 Hz?
- What dataset format should be used for large image-action rollouts?
- How soon should real Minecraft traces be collected for physics validation?

## Notes For Future Updates

When making major architecture changes, update this document with:

- What changed.
- Why it changed.
- What evidence or constraint motivated the change.
- What was tried before.
- What remains uncertain.

Do not erase the path. The path is the research.

# Datasets

The `datasets` component owns trajectory recording, storage, loading, metadata, and train/validation/test splits.

Rollouts should preserve RGB observations, actions, rewards, done flags, privileged state, course seed, course parameters, success/failure labels, and timing metadata.

Why this exists:

- Imitation learning depends on reliable expert trajectory data.
- Splits must happen by course seed, not by individual frame, to measure real generalization.
- Replays are essential for debugging compounding errors and policy failures.
- Dataset metadata should make experiments reproducible.

# Training

The `training` component owns imitation learning, RL fine-tuning, experiment configs, checkpointing, rollout workers, and metrics.

The expected order is behavior cloning from privileged expert data, then DAgger-style correction if needed, then RL fine-tuning once closed-loop behavior is stable.

Why this exists:

- Training code should be independent from simulator implementation details.
- Experiments need reproducible configs and checkpoint metadata.
- Closed-loop success on held-out course seeds matters more than supervised loss alone.
- RL should refine a useful imitation policy instead of starting from random pixels.

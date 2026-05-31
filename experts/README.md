# Experts

The `experts` component owns privileged controllers and planners that solve courses using simulator state.

Possible expert types include scripted controllers, short-horizon action search, beam search, trajectory optimization, MPC-style controllers, or privileged RL teachers.

Why this exists:

- Pure RL from pixels is likely too sample-inefficient for the first working system.
- Privileged experts can generate large clean datasets for imitation learning.
- Expert failures and corrections provide useful diagnostics for simulator and curriculum quality.
- Experts may use privileged state, but the deployed policy must not.

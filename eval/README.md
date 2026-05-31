# Eval

The `eval` component owns benchmark suites, held-out seeds, evaluation runners, and reporting.

Metrics should include success rate by course family, held-out seed success, completion time, fall rate, timeout rate, camera jitter, action entropy, unseen texture generalization, unseen layout generalization, and eventually real Minecraft success.

Why this exists:

- Average reward can hide important failure modes.
- The project needs stable benchmarks to compare architectures, curricula, physics changes, and domain randomization.
- Course-family metrics show which parkour skills are actually improving.
- Transfer work needs clear sim and real-client evaluation side by side.

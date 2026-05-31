# Minecraft

The `minecraft` component owns integration with a real Minecraft client or compatible tooling.

This may include trace collection for physics validation, real-frame dataset capture, policy-driven client control, human demonstration import, and sim-to-real evaluation.

Why this exists:

- The simulator must eventually be validated against real Minecraft behavior.
- Real frames are needed for final visual transfer.
- Policies should eventually control Minecraft through the same action abstraction used in sim.
- Sim success is not enough; the long-term goal is real Minecraft parkour performance.

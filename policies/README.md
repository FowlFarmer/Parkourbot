# Policies

The `policies` component owns vision-action model definitions and policy wrappers.

The first serious baseline should be a small CNN encoder, recurrent memory such as a GRU, and separate action heads for movement, jump, sprint, yaw, and pitch.

Why this exists:

- The deployed agent must act from pixels.
- Memory is needed because velocity and jump timing are not fully observable from a single frame.
- Separate model definitions keep training loops, inference adapters, and architectures cleanly separated.
- Simple recurrent pixel policies should be exhausted before moving to larger ViTs, VLAs, or diffusion-style policies.

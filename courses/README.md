# Courses

The `courses` component owns procedural generation, curriculum definitions, course metadata, and validation rules for parkour layouts.

It should generate simple early tasks such as walking targets and gap jumps, then scale toward diagonal jumps, turning jumps, momentum chains, head-hitters, neo-style jumps, and mixed full courses.

Why this exists:

- The agent needs millions of varied training situations, not a few hand-built maps.
- Curriculum difficulty should be controlled and reproducible.
- Evaluation should use held-out seeds and course families.
- Course generation must randomize starts, offsets, widths, directions, and gap lengths so the policy learns correction and recovery.

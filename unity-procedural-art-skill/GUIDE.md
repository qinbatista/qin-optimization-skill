# Unity Procedural Art

**Project rules come first.** Follow the game's current renderer and launch policy. Use the [standalone CLI gate](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#standalone-cli) when permitted and no project or registered shared owner governs Unity CLI.

Start from what the player sees. A reference can describe motion, shading and composition even when the project contains no corresponding picture. For a purely informational question, inspect the live owner and give a read-only decision. Continue active optimization work through trials, builds and verification as needed.

## Choose an operation

For game art optimization and continuations, [open every sheet before reviewing individual images](references/image-review.md#work-through-the-whole-game). Automatically repeat this on texture or importer additions and edits with `--asset` or `--changed`. Verify all eight methods and check the final review with `--check`. Keep the current framework and respect explicit read-only scope.

| Request | Procedure |
| --- | --- |
| Identify a moving visual or assess which layer can be generated | [Trace the actual draw](references/procedural-art.md#trace-the-actual-draw) with [trace_effect.py](scripts/trace_effect.py). Include [image consumers](../unity-game-assets-list-skill/GUIDE.md#review-and-optimize-textures) when a texture participates. |
| Optimize all game art or continue compression without a list | [Inspect every image](references/image-review.md#work-through-the-whole-game) with [numbered sheets and coverage checks](scripts/image_review.py). Test each candidate and follow up on every outstanding path. |
| Optimize frame animations or particles | [Trace playback](references/frame-animation.md#trace-frame-players) with [review_frames.py](scripts/review_frames.py) or [scan all hosts](scripts/sweep_effects.py). [Test Particle System, shader math, VFX Graph or fewer Blender views](references/frame-animation.md#choose-a-replacement) and [replay the cases](references/frame-animation.md#replay-the-frame-cases). |
| Choose a formula, particles, geometry, a mask or retained artwork | [Separate the visible layers](references/procedural-art.md#separate-the-visible-layers). Use [Unity Shader](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-shader-skill/SKILL.md#choose-an-operation) for surface math, [Unity VFX](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-vfx-skill/SKILL.md#choose-an-operation) for VFX Graph simulation and [Unity Effects](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/SKILL.md#choose-an-operation) for composition. |
| Create a texture-free aurora, star field or another timed 2D surface | [Generate a surface family](references/procedural-art.md#generate-a-surface-family) with [generate_surfaces.py](scripts/generate_surfaces.py). |
| Compare a candidate with the original, diagnose a mismatch or decide whether to replace | [Verify appearance and motion](references/procedural-art.md#verify-appearance-and-motion) with [compare_motion.py](scripts/compare_motion.py) and [replay the aurora](references/aurora.md#replay-the-aurora). |

Preserve existing [uGUI](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-ugui-skill/SKILL.md#choose-an-operation) structure, clipping, bindings and input. Never substitute a world quad for a mounted control. Keep art that carries unique information. A procedural solution is optional. Hold the original on visible differences, incomplete evidence or a worse cost on the target.

Use [Unity Tech Explain](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-tech-explain-skill/SKILL.md) for explanations, [review runtime costs](../unity-performance-skill/GUIDE.md#review-every-unity-task) and [share verified improvements](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/contributing.md#submit-a-skill-change).

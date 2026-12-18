# Verification

Use Python 3.11 or newer with [the reader dependencies](../../requirements.txt) and Node.js. From the receiving project's tagged run, invoke `python -B -m unittest discover -s "<checkout>/tests"`. For a single suite append `-p test_image_use.py` or another matching file name.

- Asset use, package and private gallery changes use `test_asset_audit`, `test_game_assets_list` and `test_image_use`. Replay the top and right decorated edges and the one-alpha-value counterexample in `test_decorated_edges_are_trial_only_and_require_an_exact_flat_center`. The proposed 48×5 and 5×48 source samples only establish exact reconstruction. Follow the [native trial checks](../../unity-procedural-art-skill/references/image-review.md#choose-a-trial-for-each-image) before editing a receiver.
- UI changes use `test_ui_art` and `test_ui_reuse_audit`. For [one-axis caps](../../unity-ui-art-optimization-skill/references/reuse.md#keep-an-existing-pair-of-caps) compare the source and unchanged borders under the selected profile. For one-line ramps [replay the gradient](../../unity-ui-art-optimization-skill/references/reuse.md#replay-the-gradient-example) and verify both wrap axes.
- For [per-image review](../../unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game), run `test_effect_sweep` for whole and focused runs, staged and untracked art, importer edits, Spine regions, missing sheets, incomplete decisions and stale inputs. Replay the focused and full commands against the same representative project. Inspect the evidence under the intended release profile.
- Procedural art uses `test_effect_sweep`, `test_frame_animation` and `test_procedural_art`.
- Runtime and packaging use `test_mobile_frame_pacing`, `test_performance_replay`, `test_game_saver` and the three `test_webgl_*` suites. Replay the [strict gzip comparison](../../unity-performance-skill/references/webgl-size.md#measure-each-change) with hidden single-file growth and a missed budget. Check [first use](../../unity-performance-skill/references/webgl-size.md#verify-first-use) in the receiving player.
- Run `test_site` for public cases and shared input hashes. Check all six tabs, keyboard and pointer comparison, zoom, tool prompts, source links and narrow screens on a rendered page.

For a new result use the domain replay in [the task menu](../../SKILL.md) and keep independent original and candidate outputs. Distinguish source bytes, native texture memory, isolated bundle size and complete player bytes. A static routing test cannot establish visual fidelity or device savings.

See [the native replay procedures](../../tests/native-replays.md) for asset probes, mobile pacing, graphic sizing and archive comparisons.

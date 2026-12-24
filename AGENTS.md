# Qin Optimization maintenance

Keep the [standalone daily updater](scripts/companion_update.py) aligned with Qin Unity's [launcher helper](https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/scripts/companion_update.py). Both use the same per-checkout record. Keep offline, read-only and local edits safe.

The four optimization domains and the viewer share one release. Use [VERSION](VERSION) as the release number. For each release, update it and the [README](README.md) label together. Increment the patch for fixes, the minor for compatible features or the major for breaking changes. Verify the two values match before pushing.

This independent Qin project follows the Qin workflow installed for the current assistant, Codex or Claude. It is exempt from company defaults. Read [the index](skills/ai-index/SKILL.md) at the start and finish. Keep durable guidance in English and the local case viewer in Chinese. Keep the case repositories source-only with Pages disabled. Maintain implementation, guides, templates, example evidence and domain tests here. Qin Unity owns the installed launchers and task names.

The owner delivers verified work to `origin/main` on `qinbatista/qin-optimization-skill` using the matching account, rebase and fast-forward only. Check the full outgoing range and read back the exact remote tip. External contributors submit a pull request. Never commit an installed environment, personal data, a game checkout or its generated reports.

Follow [the verification guide](skills/ai-index/verification.md). Use the receiving project's tagged workspace for tests, builds and captures. Before adding a method or a claim, replay a representative case and publish reproducible inputs and results. Include actual Unity captures for changes to appearance. Keep rejected alternatives visible when they explain a decision.

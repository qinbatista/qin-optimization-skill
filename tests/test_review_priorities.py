"""Read-only review triage. No Unity installation or game art is needed."""
from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "unity-game-assets-list-skill/scripts"))
import player_assets
import review_priorities as rank
from review_project import attach_layout, attach_play, add_layout, measure_layout


def image(name="button", packed=True, size=160000):
    return dict(path="Assets/Game/UI/" + name + ".png", dimensions=[1024, 1024], bytes=size, packed=packed)


def source(item):
    return dict(path=item["path"], bytes=item["bytes"], guid="g", sha256="s", incoming=[], literalHints=[],
                routes={}, decision="review", sceneIndices=[], packedBy=["scene"] if item["packed"] else [],
                unity=dict(guid="g", incoming=[], observations=[], layouts=[], width=1024, height=1024,
                           role="Sprite", sprites=1))


def measure(w, h, landscape=True, kind="Simple"):
    return dict(width=w, height=h, viewportWidth=1920 if landscape else 1080,
                viewportHeight=1080 if landscape else 1920, kind=kind, scene="View.prefab", node="Icon")


class ReviewPriorityTests(unittest.TestCase):
    def test_small_shader_and_unknown_bytes_remain_visible_only_as_reference(self):
        for amount, why in ((1500, "small"), (None, "unknownCost"), (0, "small")):
            item = image()
            if amount is not None:
                item["packedBytes"] = amount
            cost = rank.metrics([item, item])
            self.assertEqual((cost["files"], cost["packedBytes"], cost["sourceBytes"]), (1, amount, 160000))
            row = dict(kind="glow", members=[item], method="shader", cost=cost)
            self.assertEqual(rank.visual_reason(row, {}), why)

    def test_compare_atlas_regions_by_actual_area_instead_of_whole_files(self):
        a, b = image("a"), image("b")
        for item in (a, b):
            item["packedBytes"] = 2000000
        members = [dict(i, region="light", dimensions=[12, 12]) for i in (a, b)]
        group = dict(kind="region", method="merge", members=members, cost=rank.metrics(members))
        refs = {i["path"]: i for i in (a, b)}
        self.assertEqual(rank.visual_reason(dict(group, matchingPixels=144), refs), "smallRegion")
        self.assertEqual(rank.visual_reason(dict(group, matchingPixels=102400), refs), "regionMatch")
        self.assertEqual(rank.visual_reason(dict(group, cost=rank.metrics([a, a])), refs), "sameSheet")

    def test_equal_sources_can_have_incompatible_imports_or_language_keys(self):
        a, b = (dict(image(n), packedBytes=80000) for n in ("a", "b"))
        rows = {item["path"]: source(item) for item in (a, b)}
        group = dict(kind="exact", members=[a, b], cost=rank.metrics([a, b]))
        self.assertEqual(rank.visual_reason(group, {}, rows), "duplicate")
        rows[b["path"]]["unity"]["role"] = "Default"
        self.assertEqual(rank.visual_reason(group, {}, rows), "differentImport")
        rows[a["path"]]["incoming"] = ["Localization-Assets-Shared.asset"]
        self.assertEqual(rank.visual_reason(group, {}, rows), "localized")

    def test_distinct_files_count_once_and_locations_add(self):
        a = image()
        group = dict(kind="tiles", method="ui", members=[dict(a, region=str(i)) for i in range(3)], score=None)
        amounts = dict(site={a["path"]: 1000}, remote={a["path"]: 2000})
        n = rank.prioritize([a], [group], [source(a)], dict(webgl=dict(byLocation=amounts)),
                            project_wide=False, atlases={}, regions={})
        self.assertEqual(n, 0)
        self.assertEqual(group["cost"]["packedBytes"], 3000)
        self.assertEqual(group["cost"]["sourceBytes"], 160000)
        self.assertEqual(group["members"][0]["bytes"], 160000)

    def test_two_small_previews_prompt_measurement_without_a_resize_target(self):
        a = dict(image(), packedBytes=90000)
        row = source(a)
        row["unity"]["layouts"] = [measure(230, 190), measure(198, 241, False)]
        info = rank.resolution(a, row, set())
        self.assertEqual((info["peak"], info["reason"]), ([230, 241], "layout"))
        self.assertNotIn("target", info)
        row["unity"]["layouts"].append(measure(1080, 600))
        self.assertIsNone(rank.resolution(a, row, set()))

    def test_incomplete_budget_import_limit_slices_and_animations_never_authorize_shrink(self):
        a = dict(image(), packedBytes=90000)
        row = source(a)
        row["unity"]["layouts"] = [measure(230, 190), measure(198, 241, False)]
        for override in (dict(incoming=["open.anim"]), dict(literalHints=["loader.cs"]),
                         dict(textureReview=dict(action="preserve")), dict(textureReview=dict(budget={"decision":"inspect"}))):
            self.assertIsNone(rank.resolution(a, dict(row, **override), set()))
        self.assertIsNone(rank.resolution(dict(a, imported=[256, 256]), row, set()))
        row["unity"]["layouts"][0]["kind"] = "Sliced"
        self.assertIsNone(rank.resolution(a, row, set()))
        row["unity"]["layouts"].pop()
        self.assertIsNone(rank.resolution(a, row, set()))

    def test_only_verified_budget_can_propose_dimensions(self):
        a = dict(image(), packedBytes=90000)
        row = source(a)
        proof = dict(decision="resize", grid=[1, 1], target=[512, 512], peakCell=[500, 440],
                     evidence=dict(coverage="All panels, transitions and zoom"))
        row["textureReview"] = dict(budget=proof)
        self.assertEqual(rank.resolution(a, row, set())["target"], [512, 512])
        self.assertIsNone(rank.resolution(dict(a, imported=[512, 512]), row, set()))
        row["unity"]["observations"] = [dict(width=350, height=280, u=.5, v=1)]
        self.assertIsNone(rank.resolution(a, row, set()))
        row["unity"]["observations"] = []
        proof["grid"] = [2, 2]
        self.assertIsNone(rank.resolution(a, row, set()))

    def test_missing_player_entry_alone_is_never_deletion_evidence(self):
        a = image("unused", False)
        row = source(a)
        def candidate(item=a, evidence=row, owners=(), full=True, atlas=()):
            return rank.deletion_candidate(item, evidence, evidence["unity"], owners, full, atlas, {Path(item["path"]).parent})
        self.assertTrue(candidate())
        self.assertFalse(candidate(full=False))
        self.assertFalse(candidate(owners=["Settings"]))
        self.assertFalse(candidate(atlas=[a["path"]]))
        self.assertFalse(candidate(dict(a, packed=True)))
        for folder in ("Editor", "Preview", "StreamingAssets", "Resources", "Plugins", "Tests"):
            self.assertFalse(candidate(dict(a, path="Assets/" + folder + "/a.png")))
        for override in [dict(incoming=["Level.prefab"]), dict(routes={"fallback": ["ID"]}),
                         dict(literalHints=["Key.cs"]), dict(packedBy=["remote-addressables"]),
                         dict(textureReview=dict(action="development")), dict(sha256=None)]:
            self.assertFalse(candidate(evidence=dict(row, **override)))
        for key in ["observations", "layouts", "incoming"]:
            self.assertFalse(candidate(evidence=dict(row, unity=dict(row["unity"], **{key:["hit"]}))))

    def test_cleanup_is_one_review_per_runtime_folder_and_requires_complete_inventory(self):
        items = [image(), image("old1", False), image("old2", False), image("small", False, 123)]
        rows = [source(item) for item in items]
        for wide, full, expected in ((True, True, 1), (False, True, 0), (True, False, 0)):
            groups = []
            count = rank.prioritize(items, groups, rows, dict(layoutProbe=dict(version=3 if full else 0)),
                                    project_wide=wide, atlases={}, regions={})
            self.assertEqual(count, expected)
            if count:
                self.assertEqual(len(groups[0]["members"]), 2)
                self.assertIsNone(groups[0]["cost"]["packedBytes"])
                self.assertEqual(groups[0]["cost"]["sourceBytes"], 320000)

    def test_removal_review_distinguishes_used_namesakes_by_path(self):
        loose = image("stripe", False)
        current = dict(image("stripe"), path="Assets/Game/Image/stripe.png")
        items = [image(), loose, current]
        groups = []
        rank.prioritize(items, groups, [source(i) for i in items], dict(layoutProbe=dict(version=3)),
                        project_wide=True, atlases={}, regions={})
        self.assertEqual(groups[0]["members"], [loose])
        self.assertEqual(loose["keepNamesakes"], [current["path"]])
        self.assertNotIn("keepNamesakes", current)

    def test_reject_stale_or_incomplete_layout_graph_before_mutation(self):
        row = source(image())
        data = dict(project="/a", target="WebGL", sourceInputsFingerprint="same")
        report = dict(data, player=dict(editorVersion="6000"), rows=[row])
        native = dict(row["unity"], path=row["path"])
        probe = dict(data, schema="unity-asset-probe/1", version="6000", layoutProbe=3, fullGraph=True, rows=[native])
        before = deepcopy(report)
        for mismatch in [dict(version="unknown"), dict(project="/b"), dict(target="Android"), dict(fullGraph=False),
                         dict(profilePath="Assets/Other.asset"),
                         dict(rows=[dict(native, guid="other")]), dict(rows=[]), dict(sourceInputsFingerprint="new")]:
            with self.assertRaises(ValueError):
                attach_layout(report, dict(probe, **mismatch))
            self.assertEqual(report, before)
        attach_layout(report, probe)
        self.assertEqual(report["layoutProbe"]["images"], 0)

    def test_play_samples_preserve_layouts_and_can_veto_unrealistic_size_trials(self):
        item = dict(image(), packedBytes=80000)
        row = source(item)
        row["unity"]["layouts"] = [measure(210, 200), measure(195, 240, False)]
        data = dict(project="/a", target="WebGL", sourceInputsFingerprint="same")
        scene = "Assets/Main.unity"
        report = dict(data, player=dict(editorVersion="6000"), rows=[row, dict(path=scene)])
        hit = dict(measure(1070, 870, kind="ugui-bounds"), scene=scene)
        native = dict(row["unity"], path=row["path"], layouts=[], observations=[hit])
        probe = dict(data, schema="unity-asset-probe/1", version="6000", rows=[native], scene=scene, sampledFrames=90)
        before = deepcopy(report)
        for mismatch in (dict(target="Android"), dict(scene=""), dict(sourceInputsFingerprint="different"),
                         dict(sampledFrames=0), dict(rows=[dict(native, width=10)])):
            with self.assertRaises(ValueError):
                attach_play(report, dict(probe, **mismatch))
            self.assertEqual(report, before)
        attach_play(report, probe)
        attach_play(report, probe)
        self.assertEqual(len(row["unity"]["observations"]), 1)
        self.assertEqual(len(row["unity"]["layouts"]), 2)
        self.assertIsNone(rank.resolution(item, row, set()))
        rank.prioritize([item], [], [row], {}, project_wide=True, atlases={}, regions={})
        self.assertEqual(item["layoutSize"], [210, 240])
        self.assertEqual(item["playSize"], [1070, 870])
        self.assertEqual(item["playViews"], ["1920×1080"])

    def test_live_upgrade_uses_isolated_native_capture_with_no_game_entry(self):
        args = SimpleNamespace(task_id="test", unity_policy=None)
        item = image()
        with patch("review_project.review_directory", return_value=nullcontext(Path("work"))), \
                patch("probe_asset_use.capture") as capture, patch("unity_task_workspace.begin"):
            measure_layout(Path("project"), args, dict(rows=[source(item), dict(path="Assets/a.cs")], target="WebGL"))
        options = capture.call_args.args[0]
        self.assertTrue(options.full_graph and options.layouts)
        self.assertIsNone(options.play_scene)
        self.assertEqual((options.path, options.build_target, len(options.viewport)), ([item["path"]], "WebGL", 2))

    def test_declared_release_profile_is_used_once_and_never_executes_workflow_text(self):
        with TemporaryDirectory() as folder:
            project = Path(folder).resolve()
            profiles = project / "Assets/Settings"
            flows = project / ".github/workflows"
            profiles.mkdir(parents=True)
            flows.mkdir(parents=True)
            flow = flows / "verify-webgl.yml"
            name = "Assets/Settings/Mobile Release.asset"
            (project / name).write_text("UnityEditor.Build.Profile.BuildProfile\n  m_BuildTarget: 20\n")
            self.assertIsNone(player_assets.web_profile(project))
            flow.write_text(("    buildProfile: " + name + "\n") * 2)
            self.assertEqual(player_assets.web_profile(project), name)
            command = ["run", "--", "-nographics"]
            player_assets.select_target(command, "WebGL", name)
            self.assertEqual(command, ["run", "--", "-activeBuildProfile", name, "-nographics"])
            for other in ("Assets/Different.asset", "${{ inputs.profile }}"):
                flow.write_text("buildProfile: " + name + "\nbuildProfile: " + other)
                self.assertIsNone(player_assets.web_profile(project))
            for bad in ("Assets/../Outside.asset", "Assets/Settings/Missing.asset", "Packages/Other.asset"):
                with self.assertRaises(ValueError):
                    player_assets.web_profile(project, bad)

    def test_reusing_verified_evidence_does_not_open_unity(self):
        args = SimpleNamespace(live=True, layout_probe=True, probe=None)
        with patch("review_project.measure_layout") as collect:
            self.assertFalse(add_layout(None, args, dict(layoutProbe=dict(version=3))))
            args.layout_probe = False
            self.assertFalse(add_layout(None, args, {}))
            collect.assert_not_called()

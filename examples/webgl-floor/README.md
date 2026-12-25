# Measuring the WebGL player floor

Use this example to compare the cost of a working camera, a single visible mesh and a single Canvas Image. The lowest observed transfer depends on the editor patch, resolved packages, code generation, browser target and definition of “working”. A scene that draws no mesh is valid only for the clear test. Use [same-content verification](../../unity-performance-skill/references/webgl-size.md#preserve-game-content) for an actual game.

## Replay the probes

Run inside the receiving project's tagged Unity workspace with Qin Unity installed, the licensed Editor and WebGL module for each selected probe, Python 3.11+, Node, Chrome, Playwright and pngjs. Make Node dependencies visible to [the browser check](verify.cjs) via normal resolution or `NODE_PATH`. Set `QIN_UNITY_ROOT` for another Qin Unity installation. The [packer](package_probe.py) imports the local [transport helper](../../unity-performance-skill/scripts/web_player.py) and [section reader](../../unity-performance-skill/scripts/web_content.py). For an exported copy, `QIN_PERFORMANCE` may point to the directory containing their `scripts` folder.

Set `project` to the receiver, `run` to its active tagged directory and `example` to this folder. Each key creates a fresh project. Use new work directories for repeats. A complete run can require several GB per editor.

~~~sh
host="${QIN_UNITY_ROOT:-$HOME/.agents/skills/qin-unity-skills}"
workspace="$host/unity-code-skill/scripts/unity_task_workspace.py"
python3 -B "$workspace" exec --project "$project" --run "$run" --native-ipc -- \
  python3 -B "$example/replay.py" "$run" 63b-ozempty 67b-empty 63u-ozempty 67u-pruneempty \
  63b-oz 67b-lean 63u-oz 67u-prune 63b-canvas 67b-canvas 63u-canvas 67u-canvas
~~~

For one probe pass just its key. Use `--build-only` followed by `--measure-only` to inspect the raw player before packaging. Each result includes the ZIP, raw Unity output, settings, packed asset table, section sizes, measured entity sizes, digests, Chrome receipts and a canvas capture. For a manual replay run `python3 serve.py /path/to/probe.zip` and use the printed loopback URL. Preserve the evidence outside the run before closing it.

### Match the 6.6 and 6.7 quad

Only the single-mesh `66b-lean` and `66u-lean` keys use 6000.6.12f1. Pair each with the corresponding 6000.7.0f1 `lto` probe to keep DiskSizeLTO and WebAssembly 2023 fixed. The 6.7 `lean` key selects a different compiler mode. Use a new run for a repeat.

~~~sh
python3 -B "$example/replay.py" "$run" 66b-lean 67b-lto 66u-lean 67u-lto --build-only
~~~

For a portable installation, split the command by version and add `--editor-path <path>` to each build. On macOS supply the Editor's `.app` bundle. The runner checks the logged Editor version and, for URP, the package lock. Inspect `settings.json` and the actual compiler flags before comparing raw builds. Use the same packaging and playback checks for both outputs. Editor and package graph differences limit causal claims. See the [case comparison](../performance-cases/README.md#webgl-build-size).

### Inputs

- The first part of a key selects 6000.3.6f1 (`63`), 6000.6.12f1 (`66`) or 6000.7.0f1 (`67`) and Built-in (`b`) or URP (`u`). [The runner](replay.py) starts with an empty package manifest or the matching URP 17.3.0, 17.6.0 or 17.7.0. Canvas cases request uGUI 2.0.0 explicitly. Use the generated package lock to account for transitive dependencies.
- [FloorBuild.cs](FloorBuild.cs) creates a linear 1280 × 720 solid-clear camera. `empty` draws only the background. `lean` adds a four-vertex mesh and a directly referenced material using [one unlit pass](Flat.shader). `stock` substitutes a stock Unlit shader. `canvas` draws an Overlay Image using UI/Default and explicit exceptions. No fonts, game logic, event system, masking or external content are requested.
- Release uses IL2CPP Master, OptimizeSize, High managed stripping, engine stripping, no development symbols or fallback decompressor. Exceptions are disabled for the size experiments except `safe` and `canvas`. The generated scene alone can clear shader preload lists and lighting data. Removing its unused reflection dependency eliminated a 524,492-byte packed cubemap. That number is a decoded diagnostic.
- [The URP setup](Pipeline.cs) pins the active pipeline in Graphics and Quality, selects one Forward renderer, disables shadows, lights, post-processing, extra camera textures, HDR and MSAA, and enables unused variant stripping. Inspect the active global settings. The generated settings asset can also contain obsolete fields. This example uses a version-specific editor initialization method. Check the API again on other versions.
- On 6.3, `lean` uses DiskSizeLTO with WebAssembly 2023 off. `oz` and `ozempty` append `-Oz` to the Emscripten arguments, after the default link `-Os`. Verify the effective order in the Player Bee graph. `standard` turns WebAssembly 2023 on without extra flags. `modern` and `modernempty` test both switches.
- On 6.7, `lean` uses DiskSizeMaxLTO with WebAssembly 2023 on. `lto` uses DiskSizeLTO. Compare `63b-standard` with `67b-lto` and `63u-standard` with `67u-lto` to hold the high-level mode and WebAssembly target constant. Compiler internals and package graphs still differ. Confirm [browser feature support](https://docs.unity3d.com/ja/6000.0/ScriptReference/PlayerSettings.WebGL-wasm2023.html) before changing a target.
- Only the 6.7 URP `prune` and `pruneempty` experiments apply [a narrow variant filter](FloorVariants.cs) to unused debug, mip pyramid and other rendering paths. `min` and `minempty` additionally test an empty default volume profile. They are experimental configurations. Never copy the filter or the empty shader lists into an unverified game.

## Results

Measured response body bytes from headless Chrome 159, WebGL 2 via SwiftShader. Each ZIP served exactly one HTML, loader, framework, data and Wasm response. The four non-HTML files were Brotli encoded. HTTP headers, TLS, cache hits and ZIP framing are excluded from cold bytes. Every accepted mesh and Canvas drew 170,352 green pixels with no magenta or browser errors. Clear probes had a uniform background. Use [the server](serve.py) with [native encoding and Wasm MIME headers](https://docs.unity3d.com/es/2021.1/Manual/webgl-deploying.html).

| Probe | 6.3 Built-in | 6.3 URP | 6.7 Built-in | 6.7 URP |
| --- | ---: | ---: | ---: | ---: |
| Lowest observed clear | 2,079,126 | 4,717,468 | 2,178,782 | 3,270,307 |
| Lowest observed single pass | 2,079,030 | 4,716,879 | 2,179,850 | 3,270,601 |
| Single pass, DiskSizeLTO and WebAssembly 2023 | 2,088,464 | 4,745,539 | 2,236,345 | 3,382,059 |
| Canvas, UI/Default, explicit exceptions | 2,753,895 | 4,800,080 | 3,127,560 | 3,777,639 |

The first two rows use the keys in the replay command. The 6.3 Canvas uses DiskSizeLTO without extra arguments. The 6.7 Canvas uses DiskSizeMaxLTO. Both retain their editor's original WebAssembly target. The 6.3 core render pipeline dependency graph pulled in uGUI, Physics and Terrain. The 6.7 empty URP project did not pull in those same packages. Adding an actual Canvas materially changes the comparison.

### Isolating one change on 6.7 URP

| Current | Current bytes | Candidate | Candidate bytes | Difference |
| --- | ---: | --- | ---: | ---: |
| `nopoststrip` | 4,655,859 | `lean` | 3,289,108 | −1,366,751 |
| `lto` | 3,382,059 | `lean` | 3,289,108 | −92,951 |
| `stock` | 3,291,336 | `lean` | 3,289,108 | −2,228 |
| `lean` | 3,289,108 | `prune` | 3,271,104 | −18,004 |
| `lean` | 3,289,108 | `safe` | 3,289,457 | +349 |

With the camera and renderer post-processing already off, enabling `stripUnusedPostProcessingVariants` removed ten Film Grain textures. Both sides kept 2D stripping enabled. Packed textures totaled 2,622,640 bytes before removal. The measured data response fell from 2,141,874 to 775,123 bytes. Confirm no volume or runtime feature needs them. The separate `unstripped` case also disables 2D stripping.

The fresh `prune` replay reached 3,270,601 cold bytes and a 3,270,959-byte ZIP. Its Wasm, data, framework, loader and HTML were 2,448,365, 756,616, 56,384, 8,635 and 601 bytes. The core three files were 4,108,492 bytes as gzip and 3,261,365 with Brotli on the same decoded inputs. Look at code and dependencies before redesigning materials. A repeat of `lean` varied by 270 bytes and `prune` varied by 503. The volume experiment still packed 24 profile records. Treat small deltas as build noise until repeated and keep exception handling for a game.

## Rejected outcomes

- A pass tagged only for SRP gave a background without the intended mesh in the Built-in probe. The shared pass omits the LightMode tag. Require the center pixels as well as engine readiness.
- A package-free 6000.7.0f1 Built-in player built successfully and failed in Chrome with a missing `Unity.Loading.ContentLoadingSystem.ProcessResults` followed by a null function. The generated [link.xml](link.xml) preserves the affected type only for that Built-in editor. Reproduce the error before applying this workaround elsewhere.
- Stripping all unused-looking shaders or editing the package cache is unsafe for a shared build. Keep runtime materials, masks, UI, dynamically loaded variants, lights and fallback paths under the owning game's acceptance tests.

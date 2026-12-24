# Local case library

Open **unity-performance-skill/assets/CaseLibrary/index.html** in the installed Qin Unity pack. The numbered index includes independent comparisons, runtime exercises and delivery rules. Stored progress is browser-local. Keep GitHub Pages disabled for these cases.

[projects.json](projects.json) records repository owners, stable revisions, preview directories, entry files, URL variants and source relationships. Each source path is relative to its own repository. A trailing slash denotes a directory. Search both the source and the receiving path in the directory view.

| Independent project | Preview and source | Used by |
| --- | --- | --- |
| [UnityLightingSystem](https://github.com/qinbatista/UnityLightingSystem) | `LightingBench/Results/` holds the report, archive and camera pairs. See `LightingBench/Runtime/` and `LightingBench/Editor/` for implementation. | [Car lesson](../examples/car-lighting/index.html) and [measurement export](../unity-performance-skill/scripts/lighting_site.py) |
| [Unity2DLightingLab](https://github.com/qinbatista/Unity2DLightingLab) | **docs/index.html** uses its own art and maps. **CommonShader/** owns the source. | The installed Unity Shader preview supplies Normal, Mask and HDR for case 02. |

Qin Unity retains the original offline assets in `unity-shader-skill/assets/LightingLab/` and `unity-shader-skill/assets/CommonShader/`. Its UI pages have separate builders under `docs/ui-guide/`. The ten comparisons in [cases.js](../site/cases.js) keep their evidence in this repository. A reference or a source directory alone does not imply a downloadable demo.

## Preview a case

Use this source workflow only to retrieve original measurements or compare standalone revisions. The installed case library already contains the offline viewers.

Run from this Skill root with Python 3.11+ and Git with sparse checkout. Use the receiving project's Workflow allocator for a fresh ignored run outside the Skill. Set `RUN` to its absolute path and bind temporary directories to it. On Windows use the equivalent PowerShell variable.

```sh
python3 -B scripts/reference_index.py --query CommonShader
python3 -B scripts/case_library.py list
python3 -B scripts/case_library.py info grade
python3 -B scripts/case_library.py fetch normal --run "$RUN"
python3 -B scripts/case_library.py serve grade --run "$RUN"
```

Open the returned file URL or loopback address on request. Use `car`, `native`, `grade` or `reflection` for the car. Use `lighting-2d`, `material`, `normal`, `mask` or `hdr` for the tea house. The first fetch requires GitHub access. Further views in the same run reuse verified bytes. Stop the server after viewing and release the disposable run through its owner. Preserve changed files and use a fresh run on mismatch.

The [preview helper](../scripts/case_library.py) checks a full commit and folder digest. It runs no project setup or game code. The car uses a separate local HTML file with the Skill's lesson controls over the original media. The 2D viewer opens directly. Both replay captured results. External navigation still needs network access.

## Register another independent case

1. Keep each authorized case in an independent source repository. Provide a self-contained local entry with its captures and code. Use the existing theme. Leave explanatory text collapsed. Register the project with Qin Unity and include its regular files in the group and native package.
2. Review the public tree. Record the owner, full commit, folder, entry, guide and code directories in [projects.json](projects.json). For a clean checkout at that revision, run `python3 -B -c "from scripts.case_library import snapshot; import sys, pathlib; print(snapshot(pathlib.Path(sys.argv[1]).resolve())[0])" /path/to/preview`. Pin the resulting SHA-256. Assign unique view names including the case ID. Use a blank suffix for a plain entry or a query or fragment for a specific view. Reserve `renderer` for the local car adapter.
3. Add source and consumer pairs to `mappings`. Register hosted guides in `pages` and example directories in `examples`. Keep public citations as HTTPS Markdown links in the owning documentation. Give each featured case a short label in [the catalog](../site/catalog/app.js).
4. Run `python3 -B scripts/reference_index.py` and then `python3 -B scripts/reference_index.py --check`. Commit the [generated data](../site/catalog/data.js) with the registry. Check actual repository paths, exercise each installed mode and fetch the case into a new run. Verify local interactions, media and downloads at phone and desktop widths.

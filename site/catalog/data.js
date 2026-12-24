const library = {
  "owners": {
    "optimization": {
      "repo": "qinbatista/qin-optimization-skill",
      "ref": "main"
    },
    "unity": {
      "repo": "qinbatista/qin-unity-skills",
      "ref": "5129100b7eb49739b66c841d50216d8be5bce9e0",
      "site": "https://qinbatista.github.io/qin-unity-skills/"
    },
    "car": {
      "repo": "qinbatista/UnityLightingSystem",
      "ref": "e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0"
    },
    "lantern": {
      "repo": "qinbatista/Unity2DLightingLab",
      "ref": "1f2ae4ec97af38201066b1259f430bcbb19868b8"
    },
    "library": {
      "repo": "qinbatista/qin-unity-skills",
      "ref": "master"
    },
    "texture": {
      "repo": "qinbatista/UnityTextureSizeLab",
      "ref": "a6ee4ed30b58f838b5ab1623659da61ca9989e72"
    },
    "slice": {
      "repo": "qinbatista/UnityNineSliceLab",
      "ref": "9b693be81cb4fb41950f78aadfabf2dc3ed34fca"
    },
    "ripple": {
      "repo": "qinbatista/UnityRippleShaderLab",
      "ref": "93b9f02ba1e5a848fd2aacb326b1c65fddafa3ec"
    },
    "atlas": {
      "repo": "qinbatista/UnityAnimationAtlasLab",
      "ref": "25bc1c5f002d6a7d4c854ab929edb0cb346a5a01"
    },
    "gradient": {
      "repo": "qinbatista/UnityGradientLab",
      "ref": "e9448dc0aaf54327c64a919a4abeabac59c0d8ea"
    },
    "caps": {
      "repo": "qinbatista/UnitySingleAxisSliceLab",
      "ref": "e409987416f224289132f5e8d4cf51450e8f5e53"
    },
    "draws": {
      "repo": "qinbatista/UnityDrawCallLab",
      "ref": "b6d237a69be58d39d93c0e77a24b144f4cd1aa87"
    },
    "canvas": {
      "repo": "qinbatista/UnityCanvasBatchingLab",
      "ref": "804741312a5de6e8932312cbc71872bb31dd2a18"
    },
    "sprites": {
      "repo": "qinbatista/UnitySpriteAtlasLab",
      "ref": "192e99fd4215a8841f03e8ef27961c4112bf02a1"
    },
    "UnityLightingSystem@master": {
      "repo": "qinbatista/UnityLightingSystem",
      "ref": "master"
    },
    "qin-game-enhancement-skill@main": {
      "repo": "qinbatista/qin-game-enhancement-skill",
      "ref": "main"
    },
    "shared": {
      "repo": "qinbatista/qin-unity-skills",
      "ref": "e0ca760ed63e551c6ff82c62c4ac9956530165b2"
    }
  },
  "demos": [
    {
      "id": "car",
      "title": "UnityCar",
      "owner": "car",
      "folder": "LightingBench/Results",
      "entry": "index.html",
      "guide": "LightingBench/README.md",
      "code": [
        "LightingBench/Runtime",
        "LightingBench/Editor"
      ],
      "views": {
        "car": "#case=showroom",
        "native": "#case=native",
        "grade": "#case=grade",
        "reflection": "#case=each"
      },
      "cover": "examples/car-lighting/native.jpg",
      "sha256": "604347d2ca057a89b292992042280461c5b7136e05c1e88ccc8f51a87b67dad6",
      "links": [
        "#case=native",
        "#case=grade",
        "#case=each"
      ],
      "renderer": "examples/car-lighting/index.html",
      "pack_entry": "unity-performance-skill/assets/CaseLibrary/projects/car/index.html"
    },
    {
      "id": "lighting-2d",
      "title": "Common 2D Shader",
      "owner": "lantern",
      "folder": "docs",
      "entry": "index.html",
      "guide": "README.md",
      "code": [
        "CommonShader",
        "docs/art",
        "docs/maps"
      ],
      "views": {
        "lighting-2d": "?case=all",
        "material": "?case=material",
        "normal": "?case=normal",
        "mask": "?case=mask",
        "hdr": "?case=hdr"
      },
      "cover": "site/catalog/tea-house.webp",
      "sha256": "063d9b606d094692e155aa8e987e3c2c735b313cb51ab3c59c537cbc56a714ad",
      "links": [
        "?case=normal",
        "?case=mask",
        "?case=hdr"
      ],
      "pack_entry": "unity-shader-skill/assets/LightingLab/preview/index.html"
    }
  ],
  "pages": [
    [
      "unity",
      "unity-ui-skill/references/adaptation-guide.md",
      "",
      "docs/ui-guide/build.py"
    ],
    [
      "unity",
      "unity-ui-skill/references/gold-panner.md",
      "gold-panner.html",
      "docs/ui-guide/build.py"
    ],
    [
      "unity",
      "unity-ui-skill/references/screen-adaptation-record.md",
      "template.html",
      "docs/ui-guide/build.py"
    ],
    [
      "unity",
      "docs/ui-guide/videos.html",
      "videos/",
      "docs/ui-guide/videos.py"
    ]
  ],
  "paths": [
    [
      "library",
      "unity-code-skill/scripts/companion_update.py",
      "optimization",
      "AGENTS.md"
    ],
    [
      "car",
      "LightingBench/Results/",
      "optimization",
      "examples/car-lighting/README.md"
    ],
    [
      "UnityLightingSystem@master",
      "AI-INDEX.md",
      "optimization",
      "examples/car-lighting/README.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-cli.md",
      "optimization",
      "unity-game-assets-list-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-tech-explain-skill/SKILL.md",
      "optimization",
      "unity-game-assets-list-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-code-skill/references/contributing.md",
      "optimization",
      "unity-game-assets-list-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-cli.md",
      "optimization",
      "unity-game-assets-list-skill/references/asset-audit.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-cli.md",
      "optimization",
      "unity-game-assets-list-skill/references/build-and-review.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-cli.md",
      "optimization",
      "unity-game-assets-list-skill/references/player-build-inputs.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-cli.md",
      "optimization",
      "unity-performance-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-tech-explain-skill/SKILL.md",
      "optimization",
      "unity-performance-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-code-skill/references/contributing.md",
      "optimization",
      "unity-performance-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-assets-skill/SKILL.md",
      "optimization",
      "unity-performance-skill/GUIDE.md"
    ],
    [
      "optimization",
      "examples/image-optimization/",
      "optimization",
      "unity-performance-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-ugui-skill/SKILL.md",
      "optimization",
      "unity-performance-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-code-skill/references/so-data-controller.md",
      "optimization",
      "unity-performance-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-assets-skill/references/texture-intake.md",
      "optimization",
      "unity-performance-skill/references/draw-calls.md"
    ],
    [
      "library",
      "unity-testing-skill/references/runtime-and-artifact-evidence.md",
      "optimization",
      "unity-performance-skill/references/measure-and-verify.md"
    ],
    [
      "library",
      "unity-assets-skill/SKILL.md",
      "optimization",
      "unity-performance-skill/references/mobile-content-review.md"
    ],
    [
      "library",
      "unity-assets-skill/references/texture-intake.md",
      "optimization",
      "unity-performance-skill/references/mobile-content-review.md"
    ],
    [
      "library",
      "unity-code-skill/references/scriptableobject-data-contracts.md",
      "optimization",
      "unity-performance-skill/references/mobile-content-review.md"
    ],
    [
      "library",
      "unity-assets-skill/references/texture-intake.md",
      "optimization",
      "unity-performance-skill/references/performance-cases.md"
    ],
    [
      "library",
      "unity-ui-skill/references/artwork-intake.md",
      "optimization",
      "unity-performance-skill/references/performance-cases.md"
    ],
    [
      "library",
      "unity-effects-skill/references/particle-graph-replay.md",
      "optimization",
      "unity-performance-skill/references/performance-cases.md"
    ],
    [
      "library",
      "unity-effects-skill/references/fluid-mixer.md",
      "optimization",
      "unity-performance-skill/references/performance-cases.md"
    ],
    [
      "optimization",
      "examples/image-optimization/",
      "optimization",
      "unity-performance-skill/references/performance-cases.md"
    ],
    [
      "library",
      "unity-code-skill/references/contributing.md",
      "optimization",
      "unity-performance-skill/references/performance-cases.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-lifecycle-and-serialization.md",
      "optimization",
      "unity-performance-skill/references/runtime-code.md"
    ],
    [
      "library",
      "unity-code-skill/references/allocation-and-ownership-patterns.md",
      "optimization",
      "unity-performance-skill/references/runtime-code.md"
    ],
    [
      "library",
      "unity-code-skill/references/runtime-resources-and-gc.md",
      "optimization",
      "unity-performance-skill/references/runtime-code.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-game-code-structure-design.md",
      "optimization",
      "unity-performance-skill/references/simulation-and-effects.md"
    ],
    [
      "library",
      "unity-effects-skill/references/rendering-and-verification.md",
      "optimization",
      "unity-performance-skill/references/simulation-and-effects.md"
    ],
    [
      "qin-game-enhancement-skill@main",
      "references/portable-vfx.md",
      "optimization",
      "unity-performance-skill/references/web-player.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-cli.md",
      "optimization",
      "unity-procedural-art-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-shader-skill/SKILL.md",
      "optimization",
      "unity-procedural-art-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-vfx-skill/SKILL.md",
      "optimization",
      "unity-procedural-art-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-effects-skill/SKILL.md",
      "optimization",
      "unity-procedural-art-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-ugui-skill/SKILL.md",
      "optimization",
      "unity-procedural-art-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-tech-explain-skill/SKILL.md",
      "optimization",
      "unity-procedural-art-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-code-skill/references/contributing.md",
      "optimization",
      "unity-procedural-art-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-vfx-skill/SKILL.md",
      "optimization",
      "unity-procedural-art-skill/references/frame-animation.md"
    ],
    [
      "library",
      "unity-shader-skill/SKILL.md",
      "optimization",
      "unity-procedural-art-skill/references/frame-animation.md"
    ],
    [
      "library",
      "unity-effects-skill/references/rendering-and-verification.md",
      "optimization",
      "unity-procedural-art-skill/references/frame-animation.md"
    ],
    [
      "library",
      "unity-effects-skill/references/particle-graph-replay.md",
      "optimization",
      "unity-procedural-art-skill/references/frame-animation.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-cli.md",
      "optimization",
      "unity-procedural-art-skill/references/image-review.md"
    ],
    [
      "library",
      "unity-effects-skill/references/effect-cases.md",
      "optimization",
      "unity-procedural-art-skill/references/procedural-art.md"
    ],
    [
      "library",
      "unity-effects-skill/references/flow-sky-2d.md",
      "optimization",
      "unity-procedural-art-skill/references/procedural-art.md"
    ],
    [
      "library",
      "unity-effects-skill/references/rendering-and-verification.md",
      "optimization",
      "unity-procedural-art-skill/references/procedural-art.md"
    ],
    [
      "library",
      "unity-code-skill/references/unity-cli.md",
      "optimization",
      "unity-ui-art-optimization-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-ugui-skill/SKILL.md",
      "optimization",
      "unity-ui-art-optimization-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-tech-explain-skill/SKILL.md",
      "optimization",
      "unity-ui-art-optimization-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-code-skill/references/contributing.md",
      "optimization",
      "unity-ui-art-optimization-skill/GUIDE.md"
    ],
    [
      "library",
      "unity-assets-skill/SKILL.md",
      "optimization",
      "unity-ui-art-optimization-skill/GUIDE.md"
    ],
    [
      "lantern",
      "docs/all-59.webp",
      "optimization",
      "site/catalog/tea-house.webp"
    ],
    [
      "car",
      "LightingBench/Results/data.json",
      "optimization",
      "unity-performance-skill/scripts/lighting_site.py"
    ],
    [
      "car",
      "LightingBench/Results/evidence.zip",
      "optimization",
      "unity-performance-skill/scripts/lighting_site.py"
    ],
    [
      "car",
      "LightingBench/Results/media/",
      "optimization",
      "site/lighting/player.js"
    ],
    [
      "car",
      "LightingBench/Results/media/current.jpg",
      "optimization",
      "examples/car-lighting/current.jpg"
    ],
    [
      "car",
      "LightingBench/Results/media/native.jpg",
      "optimization",
      "examples/car-lighting/native.jpg"
    ],
    [
      "optimization",
      "unity-performance-skill/scripts/lighting_site.py",
      "optimization",
      "site/lighting/data.js"
    ],
    [
      "optimization",
      "site/lighting/",
      "optimization",
      "examples/car-lighting/index.html"
    ],
    [
      "optimization",
      "site/lighting/",
      "optimization",
      "scripts/case_library.py"
    ],
    [
      "unity",
      "unity-shader-skill/assets/LightingLab/",
      "lantern",
      "docs/"
    ],
    [
      "unity",
      "unity-shader-skill/assets/CommonShader/",
      "lantern",
      "CommonShader/"
    ],
    [
      "unity",
      "unity-shader-skill/assets/LightingLab/",
      "unity",
      "unity-shader-skill/scripts/common_shader.py"
    ],
    [
      "unity",
      "unity-shader-skill/assets/LightingLab/preview/index.html",
      "unity",
      "unity-shader-skill/references/lighting-lab.md"
    ],
    [
      "lantern",
      "CommonShader/",
      "lantern",
      "docs/CommonShader.zip"
    ],
    [
      "lantern",
      "docs/CommonShader.zip",
      "lantern",
      "docs/index.html"
    ],
    [
      "lantern",
      "docs/art/",
      "lantern",
      "docs/index.html"
    ],
    [
      "lantern",
      "docs/maps/",
      "lantern",
      "docs/lab.js"
    ],
    [
      "optimization",
      "references/projects.json",
      "optimization",
      "scripts/case_library.py"
    ],
    [
      "optimization",
      "references/projects.json",
      "optimization",
      "scripts/reference_index.py"
    ],
    [
      "optimization",
      "site/catalog/",
      "optimization",
      "references/index.html"
    ],
    [
      "optimization",
      "site/cases.js",
      "optimization",
      "index.html"
    ],
    [
      "optimization",
      "site/cases.js",
      "optimization",
      "references/index.html"
    ],
    [
      "texture",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/texture/index.html"
    ],
    [
      "texture",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/texture/source/"
    ],
    [
      "slice",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/slice/index.html"
    ],
    [
      "slice",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/slice/source/"
    ],
    [
      "ripple",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/ripple/index.html"
    ],
    [
      "ripple",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/ripple/source/"
    ],
    [
      "atlas",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/atlas/index.html"
    ],
    [
      "atlas",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/atlas/source/"
    ],
    [
      "gradient",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/gradient/index.html"
    ],
    [
      "gradient",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/gradient/source/"
    ],
    [
      "caps",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/caps/index.html"
    ],
    [
      "caps",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/caps/source/"
    ],
    [
      "draws",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/draws/index.html"
    ],
    [
      "draws",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/draws/source/"
    ],
    [
      "canvas",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/canvas/index.html"
    ],
    [
      "canvas",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/canvas/source/"
    ],
    [
      "sprites",
      "index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/sprites/index.html"
    ],
    [
      "sprites",
      "source/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/sprites/source/"
    ],
    [
      "car",
      "LightingBench/Results/media/",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/car/media/"
    ],
    [
      "lantern",
      "docs/",
      "library",
      "unity-shader-skill/assets/LightingLab/preview/"
    ],
    [
      "optimization",
      "examples/performance-cases/",
      "library",
      "docs/local-cases/build.py"
    ],
    [
      "optimization",
      "examples/webgl-floor/",
      "library",
      "docs/local-cases/build.py"
    ],
    [
      "optimization",
      "examples/webgl-delivery/",
      "library",
      "docs/local-cases/build.py"
    ],
    [
      "library",
      "docs/local-cases/build.py",
      "library",
      "unity-performance-skill/assets/CaseLibrary/"
    ],
    [
      "optimization",
      "examples/car-lighting/native.jpg",
      "optimization",
      "references/index.html"
    ],
    [
      "car",
      "LightingBench/Results/",
      "optimization",
      "scripts/case_library.py"
    ],
    [
      "car",
      "LightingBench/Results/index.html",
      "optimization",
      "references/index.html"
    ],
    [
      "car",
      "LightingBench/README.md",
      "optimization",
      "references/index.html"
    ],
    [
      "car",
      "LightingBench/Runtime/",
      "optimization",
      "references/index.html"
    ],
    [
      "car",
      "LightingBench/Editor/",
      "optimization",
      "references/index.html"
    ],
    [
      "car",
      "LightingBench/Results/index.html",
      "library",
      "unity-performance-skill/assets/CaseLibrary/projects/car/index.html"
    ],
    [
      "optimization",
      "site/catalog/tea-house.webp",
      "optimization",
      "references/index.html"
    ],
    [
      "lantern",
      "docs/",
      "optimization",
      "scripts/case_library.py"
    ],
    [
      "lantern",
      "docs/index.html",
      "optimization",
      "references/index.html"
    ],
    [
      "lantern",
      "README.md",
      "optimization",
      "references/index.html"
    ],
    [
      "lantern",
      "CommonShader/",
      "optimization",
      "references/index.html"
    ],
    [
      "lantern",
      "docs/art/",
      "optimization",
      "references/index.html"
    ],
    [
      "lantern",
      "docs/maps/",
      "optimization",
      "references/index.html"
    ],
    [
      "lantern",
      "docs/index.html",
      "library",
      "unity-shader-skill/assets/LightingLab/preview/index.html"
    ],
    [
      "unity",
      "unity-ui-skill/references/adaptation-guide.md",
      "unity",
      "docs/ui-guide/build.py"
    ],
    [
      "unity",
      "docs/ui-guide/build.py",
      null,
      "https://qinbatista.github.io/qin-unity-skills/"
    ],
    [
      "unity",
      "unity-ui-skill/references/gold-panner.md",
      "unity",
      "docs/ui-guide/build.py"
    ],
    [
      "unity",
      "docs/ui-guide/build.py",
      null,
      "https://qinbatista.github.io/qin-unity-skills/gold-panner.html"
    ],
    [
      "unity",
      "unity-ui-skill/references/screen-adaptation-record.md",
      "unity",
      "docs/ui-guide/build.py"
    ],
    [
      "unity",
      "docs/ui-guide/build.py",
      null,
      "https://qinbatista.github.io/qin-unity-skills/template.html"
    ],
    [
      "unity",
      "docs/ui-guide/videos.html",
      "unity",
      "docs/ui-guide/videos.py"
    ],
    [
      "unity",
      "docs/ui-guide/videos.py",
      null,
      "https://qinbatista.github.io/qin-unity-skills/videos/"
    ],
    [
      "optimization",
      "examples/car-lighting/",
      "optimization",
      "references/index.html"
    ],
    [
      "optimization",
      "examples/draw-calls/",
      "optimization",
      "references/index.html"
    ],
    [
      "optimization",
      "examples/draw-calls/sprites/",
      "optimization",
      "references/index.html"
    ],
    [
      "optimization",
      "examples/image-optimization/",
      "optimization",
      "references/index.html"
    ],
    [
      "optimization",
      "examples/performance-cases/",
      "optimization",
      "references/index.html"
    ],
    [
      "optimization",
      "examples/webgl-delivery/",
      "optimization",
      "references/index.html"
    ],
    [
      "optimization",
      "examples/webgl-floor/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/charge-pulse/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/charge-pulse/iphone-adaptation/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/common-shader-2d/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/element-frames/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/flow-sky-2d/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/fluid-mixer/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/job-state-batches/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/natural-motion/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/particle-graphs/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/spell-lab/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/sprite-lit-tint/",
      "optimization",
      "references/index.html"
    ],
    [
      "unity",
      "examples/ui-motion/",
      "optimization",
      "references/index.html"
    ],
    [
      "shared",
      "unity-assets-skill/assets/Editor/WorldRepeatSprite.cs",
      "optimization",
      "unity-assets-skill/assets/Editor/WorldRepeatSprite.cs"
    ],
    [
      "shared",
      "unity-code-skill/scripts/hidden_process.py",
      "optimization",
      "unity-code-skill/scripts/hidden_process.py"
    ],
    [
      "shared",
      "unity-code-skill/scripts/unity_cli_daily.py",
      "optimization",
      "unity-code-skill/scripts/unity_cli_daily.py"
    ],
    [
      "shared",
      "unity-code-skill/scripts/unity_task_workspace.py",
      "optimization",
      "unity-code-skill/scripts/unity_task_workspace.py"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.cginc",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.cginc"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.cginc.meta",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.cginc.meta"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.mat",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.mat"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.mat.meta",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.mat.meta"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.prefab",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.prefab"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.prefab.meta",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.prefab.meta"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.shader",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.shader"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.shader.meta",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2D.shader.meta"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2DPlayer.cs",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2DPlayer.cs"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2DPlayer.cs.meta",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/FlowSky2DPlayer.cs.meta"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/Qin.UnityEffects.FlowSky2D.asmdef",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/Qin.UnityEffects.FlowSky2D.asmdef"
    ],
    [
      "shared",
      "unity-effects-skill/assets/FlowSky2D/Qin.UnityEffects.FlowSky2D.asmdef.meta",
      "optimization",
      "unity-effects-skill/assets/FlowSky2D/Qin.UnityEffects.FlowSky2D.asmdef.meta"
    ],
    [
      "shared",
      "unity-ugui-skill/scripts/saved_controls.py",
      "optimization",
      "unity-ugui-skill/scripts/saved_controls.py"
    ],
    [
      "shared",
      "unity-ui-skill/assets/ResizableBacking.uss",
      "optimization",
      "unity-ui-skill/assets/ResizableBacking.uss"
    ],
    [
      "car",
      "LightingBench/Results/measurements.csv",
      "optimization",
      "site/lighting/app.js"
    ],
    [
      "car",
      "LightingBench/Results/data.json",
      "optimization",
      "site/lighting/app.js"
    ],
    [
      "car",
      "LightingBench/Results/evidence.zip",
      "optimization",
      "site/lighting/app.js"
    ],
    [
      "car",
      "LightingBench/Findings.md",
      "optimization",
      "site/lighting/app.js"
    ],
    [
      "car",
      "LightingBench/Runtime/CarRig.cs",
      "optimization",
      "site/lighting/app.js"
    ],
    [
      "optimization",
      "unity-procedural-art-skill/references/image-review.md",
      "optimization",
      "site/app.js"
    ],
    [
      "optimization",
      "unity-game-assets-list-skill/references/texture-optimization.md",
      "optimization",
      "site/app.js"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/references/game-audit.md",
      "optimization",
      "site/app.js"
    ],
    [
      "optimization",
      "unity-procedural-art-skill/references/frame-animation.md",
      "optimization",
      "site/app.js"
    ],
    [
      "optimization",
      "unity-game-assets-list-skill/GUIDE.md",
      "optimization",
      "site/app.js"
    ],
    [
      "optimization",
      "unity-performance-skill/references/game-saver.md",
      "optimization",
      "site/app.js"
    ],
    [
      "optimization",
      "unity-performance-skill/references/performance-cases.md",
      "optimization",
      "site/app.js"
    ],
    [
      "optimization",
      "examples/image-optimization/README.md",
      "optimization",
      "index.html#case=texture"
    ],
    [
      "optimization",
      "examples/image-optimization/Captures/Import-Before.png",
      "optimization",
      "index.html#case=texture"
    ],
    [
      "optimization",
      "examples/image-optimization/Captures/Import-After.png",
      "optimization",
      "index.html#case=texture"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/references/reuse.md",
      "optimization",
      "index.html#case=slice"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/assets/captures/rounded-before.png",
      "optimization",
      "index.html#case=slice"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/assets/captures/rounded-after.png",
      "optimization",
      "index.html#case=slice"
    ],
    [
      "optimization",
      "unity-procedural-art-skill/references/frame-animation.md",
      "optimization",
      "index.html#case=ripple"
    ],
    [
      "optimization",
      "unity-procedural-art-skill/assets/flipbook/sheet.png",
      "optimization",
      "index.html#case=ripple"
    ],
    [
      "optimization",
      "unity-procedural-art-skill/assets/flipbook/math.png",
      "optimization",
      "index.html#case=ripple"
    ],
    [
      "optimization",
      "unity-procedural-art-skill/references/frame-animation.md",
      "optimization",
      "index.html#case=atlas"
    ],
    [
      "optimization",
      "unity-procedural-art-skill/assets/flipbook/full-capture.png",
      "optimization",
      "index.html#case=atlas"
    ],
    [
      "optimization",
      "unity-procedural-art-skill/assets/flipbook/keys-capture.png",
      "optimization",
      "index.html#case=atlas"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/references/reuse.md",
      "optimization",
      "index.html#case=gradient"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/assets/captures/gradient-before.png",
      "optimization",
      "index.html#case=gradient"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/assets/captures/gradient-after.png",
      "optimization",
      "index.html#case=gradient"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/references/reuse.md",
      "optimization",
      "index.html#case=caps"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/assets/captures/rounded-caps-before.png",
      "optimization",
      "index.html#case=caps"
    ],
    [
      "optimization",
      "unity-ui-art-optimization-skill/assets/captures/rounded-caps-after.png",
      "optimization",
      "index.html#case=caps"
    ],
    [
      "optimization",
      "examples/draw-calls/README.md",
      "optimization",
      "index.html#case=draws"
    ],
    [
      "optimization",
      "examples/draw-calls/grid/cubes/current-0.png",
      "optimization",
      "index.html#case=draws"
    ],
    [
      "optimization",
      "examples/draw-calls/grid/cubes/candidate-0.png",
      "optimization",
      "index.html#case=draws"
    ],
    [
      "optimization",
      "examples/draw-calls/README.md",
      "optimization",
      "index.html#case=canvas"
    ],
    [
      "optimization",
      "examples/draw-calls/canvas/icons/current-0.png",
      "optimization",
      "index.html#case=canvas"
    ],
    [
      "optimization",
      "examples/draw-calls/canvas/icons/candidate-0.png",
      "optimization",
      "index.html#case=canvas"
    ],
    [
      "optimization",
      "examples/car-lighting/README.md",
      "optimization",
      "index.html#case=lighting"
    ],
    [
      "optimization",
      "examples/car-lighting/current.jpg",
      "optimization",
      "index.html#case=lighting"
    ],
    [
      "optimization",
      "examples/car-lighting/native.jpg",
      "optimization",
      "index.html#case=lighting"
    ],
    [
      "optimization",
      "examples/draw-calls/sprites/README.md",
      "optimization",
      "index.html#case=sprites"
    ],
    [
      "optimization",
      "examples/draw-calls/sprites/current.png",
      "optimization",
      "index.html#case=sprites"
    ],
    [
      "optimization",
      "examples/draw-calls/sprites/tuned.png",
      "optimization",
      "index.html#case=sprites"
    ]
  ],
  "references": [
    {
      "url": "https://discussions.unity.com/t/new-feature-direct-link/847493",
      "title": "Unity's direct event example",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity.com/en-us/engine/6000.3/manual/unity2d/2d-physics-api/get-started/introduction",
      "title": "Unity low-level 2D physics",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity.com/en-us/unity-cli/reference/editor-project-commands",
      "title": "Unity CLI",
      "used": [
        "unity-game-assets-list-skill/references/build-and-review.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/2022.3/Documentation/Manual/performance-garbage-collection-best-practices.html",
      "title": "Unity GC guidance",
      "used": [
        "unity-performance-skill/references/runtime-code.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/FrameDebugger.html",
      "title": "Frame Debugger",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/PhysicsSection.html",
      "title": "Unity physics engines",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/ProfilerCPU.html",
      "title": "CPU Usage Profiler",
      "used": [
        "unity-performance-skill/references/measure-and-verify.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/ProfilerRendering.html",
      "title": "Rendering Profiler",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/SL-ShaderPerformance.html",
      "title": "Unity shader optimization",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/SRPBatcher.html",
      "title": "SRP Batcher",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/UIE-performance-consideration-runtime.html",
      "title": "UI Toolkit runtime performance",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/job-system-overview.html",
      "title": "Unity Job system",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/profiler-profiling-applications.html",
      "title": "Unity Profiler data collection",
      "used": [
        "unity-performance-skill/references/measure-and-verify.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/sprite/atlas/atlas-landing.html",
      "title": "Sprite Atlas",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/Manual/urp/gpu-resident-drawer.html",
      "title": "GPU Resident Drawer",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-targetFrameRate.html",
      "title": "Unity target frame rate",
      "used": [
        "unity-performance-skill/references/mobile-frame-pacing.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Build.Reporting.PackedAssetInfo.html",
      "title": "PackedAssetInfo",
      "used": [
        "unity-game-assets-list-skill/references/build-and-review.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/ScriptReference/ParticleSystem.Emit.html",
      "title": "Particle System emission",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Pool.ObjectPool_1.html",
      "title": "Unity ObjectPool API",
      "used": [
        "unity-performance-skill/references/runtime-code.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/6000.0/Documentation/ScriptReference/StaticBatchingUtility.Combine.html",
      "title": "StaticBatchingUtility.Combine",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Manual/best-practice-guides/ui-toolkit-for-advanced-unity-developers/optimizing-performance.html",
      "title": "Unity UI Toolkit performance",
      "used": [
        "unity-performance-skill/references/mobile-content-review.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/BuildLayoutReport.html",
      "title": "Addressables Build Layout Report",
      "used": [
        "unity-game-assets-list-skill/references/evidence.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.addressables@2.11/api/UnityEngine.AddressableAssets.Addressables.InstantiateAsync.html",
      "title": "Addressables instantiation API",
      "used": [
        "unity-performance-skill/references/runtime-code.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.addressables@2.11/manual/memory-assets.html",
      "title": "Addressables memory management",
      "used": [
        "unity-performance-skill/references/runtime-code.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.entities@1.3/manual/concepts-archetypes.html",
      "title": "Entities archetypes",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.physics@1.3/manual/index.html",
      "title": "Unity Physics package",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.0/manual/ComponentAPI.html",
      "title": "VFX component API",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.0/manual/System-Requirements.html",
      "title": "VFX Graph requirements",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.0/manual/visual-effect-bounds.html",
      "title": "VFX bounds and culling",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.3/manual/System-Requirements.html",
      "title": "versioned requirements",
      "used": [
        "unity-procedural-art-skill/references/frame-animation.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/es/2021.1/Manual/webgl-deploying.html",
      "title": "native encoding and Wasm MIME headers",
      "used": [
        "examples/webgl-floor/README.md"
      ]
    },
    {
      "url": "https://docs.unity3d.com/ja/6000.0/ScriptReference/PlayerSettings.WebGL-wasm2023.html",
      "title": "browser feature support",
      "used": [
        "examples/webgl-floor/README.md"
      ]
    },
    {
      "url": "https://github.com/K0lb3/UnityPy",
      "title": "UnityPy reader",
      "used": [
        "unity-game-assets-list-skill/references/evidence.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/Unity2DLightingLab",
      "title": "Unity2DLightingLab",
      "used": [
        "references/README.md",
        "references/projects.json",
        "site/shell.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityAnimationAtlasLab",
      "title": "qinbatista/UnityAnimationAtlasLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityCanvasBatchingLab",
      "title": "qinbatista/UnityCanvasBatchingLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityDrawCallLab",
      "title": "qinbatista/UnityDrawCallLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityGradientLab",
      "title": "qinbatista/UnityGradientLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityLightingSystem",
      "title": "UnityLightingSystem",
      "used": [
        "references/README.md",
        "references/projects.json",
        "site/shell.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityLightingSystem/blob/e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0/LightingBench/Findings.md",
      "title": "Findings.md",
      "used": [
        "site/lighting/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityLightingSystem/blob/e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0/LightingBench/Results/data.json",
      "title": "Results/data.json",
      "used": [
        "site/lighting/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityLightingSystem/blob/e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0/LightingBench/Results/evidence.zip",
      "title": "Results/evidence.zip",
      "used": [
        "site/lighting/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityLightingSystem/blob/e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0/LightingBench/Results/measurements.csv",
      "title": "Results/measurements.csv",
      "used": [
        "site/lighting/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityLightingSystem/blob/e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0/LightingBench/Runtime/CarRig.cs",
      "title": "Runtime/CarRig.cs",
      "used": [
        "site/lighting/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityLightingSystem/blob/master/AI-INDEX.md",
      "title": "demo entry",
      "used": [
        "examples/car-lighting/README.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityLightingSystem/tree/e059a0dbd1cbde1c7187f5e2e9b761a9d377fbd0/LightingBench/Results",
      "title": "46 recorded setups",
      "used": [
        "examples/car-lighting/README.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityNineSliceLab",
      "title": "qinbatista/UnityNineSliceLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityRippleShaderLab",
      "title": "qinbatista/UnityRippleShaderLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnitySingleAxisSliceLab",
      "title": "qinbatista/UnitySingleAxisSliceLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnitySpriteAtlasLab",
      "title": "qinbatista/UnitySpriteAtlasLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/UnityTextureSizeLab",
      "title": "qinbatista/UnityTextureSizeLab",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-game-enhancement-skill/blob/main/references/portable-vfx.md",
      "title": "the gameplay contract",
      "used": [
        "unity-performance-skill/references/web-player.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill",
      "title": "qinbatista/qin-optimization-skill",
      "used": [
        "references/projects.json",
        "site/shell.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/examples/car-lighting/README.md#replay-the-car",
      "title": "3D 光照",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/examples/draw-calls/README.md#reproduce-the-canvas",
      "title": "UI 合批",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/examples/draw-calls/README.md#reproduce-the-grid",
      "title": "Draw Call",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/examples/draw-calls/sprites/README.md#replay-the-board",
      "title": "UI 图集",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/examples/image-optimization/README.md#import-size-at-the-game-camera",
      "title": "纹理尺寸",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-game-assets-list-skill/GUIDE.md#open-asset-review-mode",
      "title": "GUIDE.md#open-asset-review-mode",
      "used": [
        "site/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-game-assets-list-skill/references/texture-optimization.md",
      "title": "texture-optimization.md",
      "used": [
        "site/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-performance-skill/references/game-saver.md",
      "title": "game-saver.md",
      "used": [
        "site/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-performance-skill/references/performance-cases.md",
      "title": "performance-cases.md",
      "used": [
        "site/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-procedural-art-skill/references/frame-animation.md",
      "title": "frame-animation.md",
      "used": [
        "site/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-procedural-art-skill/references/frame-animation.md#shader-and-blender",
      "title": "水波特效",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game",
      "title": "image-review.md#work-through-the-whole-game",
      "used": [
        "site/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-ui-art-optimization-skill/references/game-audit.md",
      "title": "game-audit.md",
      "used": [
        "site/app.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-ui-art-optimization-skill/references/reuse.md#keep-an-existing-pair-of-caps",
      "title": "单轴切片",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-ui-art-optimization-skill/references/reuse.md#replay-the-gradient-example",
      "title": "单线渐变",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/blob/main/unity-ui-art-optimization-skill/references/reuse.md#reproduce-the-two-frame-cases",
      "title": "UI 九宫格",
      "used": [
        "site/cases.js"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-optimization-skill/tree/main/examples/image-optimization",
      "title": "woodland examples",
      "used": [
        "unity-performance-skill/GUIDE.md",
        "unity-performance-skill/references/performance-cases.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills",
      "title": "Qin Unity",
      "used": [
        "README.md",
        "references/projects.json"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills#install-the-global-skill-pack",
      "title": "Qin Unity",
      "used": [
        "README.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-assets-skill/SKILL.md#admit-artwork-and-textures",
      "title": "Open Qin Artstation via Unity Assets",
      "used": [
        "unity-ui-art-optimization-skill/GUIDE.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-assets-skill/SKILL.md#establish-who-uses-each-asset",
      "title": "establish its production or authoring use",
      "used": [
        "unity-performance-skill/GUIDE.md",
        "unity-performance-skill/references/mobile-content-review.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-assets-skill/references/texture-intake.md#build-resizable-world-sprites",
      "title": "Tiled world sprites",
      "used": [
        "unity-performance-skill/references/mobile-content-review.md",
        "unity-performance-skill/references/performance-cases.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-assets-skill/references/texture-intake.md#choose-settings-by-use-and-target",
      "title": "Texture intake and native import",
      "used": [
        "unity-performance-skill/references/mobile-content-review.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-assets-skill/references/texture-intake.md#pack-sprites-that-load-together",
      "title": "texture intake",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/allocation-and-ownership-patterns.md#recurring-managed-work",
      "title": "recurring operations",
      "used": [
        "unity-performance-skill/references/runtime-code.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/contributing.md#submit-a-skill-change",
      "title": "share verified improvements",
      "used": [
        "unity-game-assets-list-skill/GUIDE.md",
        "unity-performance-skill/GUIDE.md",
        "unity-performance-skill/references/performance-cases.md",
        "unity-procedural-art-skill/GUIDE.md",
        "unity-ui-art-optimization-skill/GUIDE.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/runtime-resources-and-gc.md#measure-a-recurring-path",
      "title": "calibrated measurement",
      "used": [
        "unity-performance-skill/references/runtime-code.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/runtime-resources-and-gc.md#own-acquisition-and-release",
      "title": "Unity Code's acquisition and release rules",
      "used": [
        "unity-performance-skill/references/runtime-code.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/scriptableobject-data-contracts.md#enum-keyed-addressables-catalogs",
      "title": "enum-keyed catalog contract",
      "used": [
        "unity-performance-skill/references/mobile-content-review.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/so-data-controller.md#audit-storage-cost-by-mode",
      "title": "Storage costs and measured workloads for all six modes",
      "used": [
        "unity-performance-skill/GUIDE.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#install-only-required-unity-packages",
      "title": "per-package Unity setup guide",
      "used": [
        "unity-game-assets-list-skill/references/build-and-review.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#standalone-cli",
      "title": "standalone CLI gate",
      "used": [
        "unity-game-assets-list-skill/GUIDE.md",
        "unity-game-assets-list-skill/references/asset-audit.md",
        "unity-game-assets-list-skill/references/player-build-inputs.md",
        "unity-performance-skill/GUIDE.md",
        "unity-procedural-art-skill/GUIDE.md",
        "unity-ui-art-optimization-skill/GUIDE.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-cli.md#unity-cli-and-recording-output-locations",
      "title": "tagged workspace",
      "used": [
        "unity-game-assets-list-skill/GUIDE.md",
        "unity-game-assets-list-skill/references/asset-audit.md",
        "unity-game-assets-list-skill/references/build-and-review.md",
        "unity-performance-skill/GUIDE.md",
        "unity-procedural-art-skill/references/image-review.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-game-code-structure-design.md#completed-job-batches",
      "title": "Completed Job batches",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/references/unity-lifecycle-and-serialization.md#frame-callbacks",
      "title": "Unity Code's frame callbacks",
      "used": [
        "unity-performance-skill/references/runtime-code.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-code-skill/scripts/companion_update.py",
      "title": "launcher helper",
      "used": [
        "AGENTS.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/SKILL.md#choose-an-operation",
      "title": "Unity Effects",
      "used": [
        "unity-procedural-art-skill/GUIDE.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/effect-cases.md#select-a-case-for-each-job",
      "title": "effect case procedure",
      "used": [
        "unity-procedural-art-skill/references/procedural-art.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/flow-sky-2d.md#pick-a-subject",
      "title": "24 named subjects and existing player",
      "used": [
        "unity-procedural-art-skill/references/procedural-art.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/fluid-mixer.md#verify-resource-reuse-across-casts",
      "title": "RockImpact resource reuse",
      "used": [
        "unity-performance-skill/references/performance-cases.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/particle-graph-replay.md#create-and-compare-the-five-effects",
      "title": "Five VFX Graph replays",
      "used": [
        "unity-performance-skill/references/performance-cases.md",
        "unity-procedural-art-skill/references/frame-animation.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/rendering-and-verification.md#compare-the-native-effect-with-the-original",
      "title": "timed cues across seeds",
      "used": [
        "unity-procedural-art-skill/references/frame-animation.md",
        "unity-procedural-art-skill/references/procedural-art.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-effects-skill/references/rendering-and-verification.md#observe-the-actual-render-path-and-lifetime",
      "title": "Native effect verification",
      "used": [
        "unity-performance-skill/references/simulation-and-effects.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-shader-skill/SKILL.md#choose-an-operation",
      "title": "Unity Shader",
      "used": [
        "unity-procedural-art-skill/GUIDE.md",
        "unity-procedural-art-skill/references/frame-animation.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-tech-explain-skill/SKILL.md",
      "title": "Unity Tech Explain",
      "used": [
        "unity-game-assets-list-skill/GUIDE.md",
        "unity-performance-skill/GUIDE.md",
        "unity-procedural-art-skill/GUIDE.md",
        "unity-ui-art-optimization-skill/GUIDE.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-testing-skill/references/runtime-and-artifact-evidence.md#observe-the-native-runtime",
      "title": "runtime evidence workflow",
      "used": [
        "unity-performance-skill/references/measure-and-verify.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-ugui-skill/SKILL.md#choose-an-operation",
      "title": "Unity uGUI",
      "used": [
        "unity-performance-skill/GUIDE.md",
        "unity-procedural-art-skill/GUIDE.md",
        "unity-ui-art-optimization-skill/GUIDE.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-ui-skill/references/artwork-intake.md#resize-buttons-and-panels",
      "title": "resizable buttons and panels",
      "used": [
        "unity-performance-skill/references/performance-cases.md"
      ]
    },
    {
      "url": "https://github.com/qinbatista/qin-unity-skills/blob/master/unity-vfx-skill/SKILL.md#choose-an-operation",
      "title": "Unity VFX",
      "used": [
        "unity-procedural-art-skill/GUIDE.md",
        "unity-procedural-art-skill/references/frame-animation.md"
      ]
    },
    {
      "url": "https://qinbatista.github.io/qin-unity-skills/",
      "title": "adaptation-guide",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://qinbatista.github.io/qin-unity-skills/gold-panner.html",
      "title": "gold-panner",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://qinbatista.github.io/qin-unity-skills/template.html",
      "title": "screen-adaptation-record",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://qinbatista.github.io/qin-unity-skills/videos/",
      "title": "videos",
      "used": [
        "references/projects.json"
      ]
    },
    {
      "url": "https://unity.com/how-to/unity-ui-optimization-tips",
      "title": "Unity UI optimization guidance",
      "used": [
        "unity-performance-skill/references/draw-calls.md"
      ]
    }
  ]
};

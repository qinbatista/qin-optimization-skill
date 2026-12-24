// Native captures and measurements are checked against their published sources in tests/test_site.py.
const cases = [
  {
    "id":"texture", "tab":"纹理尺寸", "title":"按实际显示尺寸导入树冠",
    "text":"树冠在游戏中最多显示为 192 × 144 像素。调整导入上限和每单位像素数，保持世界尺寸不变，减少纹理内存。",
    "metric":"纹理对象内存", "values":[3539952,394224],
    "rows":[["导入分辨率","768 × 576  →  256 × 192"],["轮廓重合率","99.965%"]],
    "captures":["examples/image-optimization/Captures/Import-Before.png","examples/image-optimization/Captures/Import-After.png"],
    "source":"examples/image-optimization/README.md#import-size-at-the-game-camera",
    "prompt":"用 Qin Unity 优化当前游戏的纹理尺寸。先总览全库，再逐图核对用途、适配、最大缩放、PPU 和内存。按目标格式实测导入上限，保留画面达标并有实际收益的改动，复审修改项。"
  },
  {
    "id":"slice", "tab":"UI 九宫格", "title":"把圆角边框缩成九宫格",
    "text":"保留四角，只拉伸中间区域。八组画面逐像素一致，顶点从 4 个增加到 36 个，独立资源包仅减少 105 字节。",
    "metric":"纹理首层数据量", "values":[14080,400],
    "rows":[["独立包大小","4,550 B  →  4,445 B"],["逐像素一致","8 / 8 组画面"]],
    "captures":["unity-ui-art-optimization-skill/assets/captures/rounded-before.png","unity-ui-art-optimization-skill/assets/captures/rounded-after.png"],
    "source":"unity-ui-art-optimization-skill/references/reuse.md#reproduce-the-two-frame-cases",
    "prompt":"用 Qin Unity 优化 UI 边框和按钮。先总览全库，再逐图测试九宫格、单轴切片、Repeat 和复用。保持控件结构，验证目标格式下的接缝、缩放、顶点和包体，应用有效改动并复审。"
  },
  {
    "id":"ripple", "tab":"水波特效", "title":"用着色器计算水波",
    "text":"把 512 × 512 水波序列图替换为实时公式。两种背景下全部帧一致，简单隔帧播放则有 64 帧不同。还需在目标设备测算 GPU 开销。",
    "metric":"LZ4 材质包大小", "values":[68223,18631],
    "rows":[["序列图","512 × 512  →  无贴图"],["像素变化帧","0 / 130 帧"]],
    "captures":["unity-procedural-art-skill/assets/flipbook/sheet.png","unity-procedural-art-skill/assets/flipbook/math.png"],
    "source":"unity-procedural-art-skill/references/frame-animation.md#shader-and-blender",
    "prompt":"用 Qin Unity 优化当前游戏的序列帧和水波效果。先总览全库，检查 Shader 复用与替代方案。保留原框架，逐帧检查循环和画面，对照包体和 GPU 开销，复审验证通过的改动。"
  },
  {
    "id":"atlas", "tab":"动画图集", "title":"复用水晶旋转的对称视角",
    "text":"保留八个独立角度，按原时序反向读取对应视图。图集高度减半，在两种背景下对照完整旋转和循环处的画面。",
    "metric":"LZ4 材质包大小", "values":[156024,87563],
    "rows":[["图集分辨率","512 × 512  →  512 × 256"],["像素变化帧","0 / 130 帧"]],
    "captures":["unity-procedural-art-skill/assets/flipbook/full-capture.png","unity-procedural-art-skill/assets/flipbook/keys-capture.png"],
    "source":"unity-procedural-art-skill/references/frame-animation.md#shader-and-blender",
    "prompt":"用 Qin Unity 优化当前游戏的动画图集。先总览全库，追踪播放方式并检查重复帧、共享区域和对称视角。保留时序、材质和框架，验证循环、逐帧差异和包体后复审改动。"
  },
  {
    "id":"gradient", "tab":"单线渐变", "title":"一列像素铺满渐变背景",
    "text":"把 192 × 128 的纵向渐变缩成 1 × 128。横向用 Repeat，纵向用 Clamp，避免上下两端串色。明暗背景下的四档缩放都逐像素一致，仍用 4 个顶点。",
    "metric":"纹理首层数据量", "values":[98304,512],
    "rows":[["独立包大小","5,313 B  →  4,607 B"],["逐像素一致","8 / 8 组画面"]],
    "captures":["unity-ui-art-optimization-skill/assets/captures/gradient-before.png","unity-ui-art-optimization-skill/assets/captures/gradient-after.png"],
    "source":"unity-ui-art-optimization-skill/references/reuse.md#replay-the-gradient-example",
    "prompt":"用 Qin Unity 优化页签、悬停态、遮罩和高光的渐变。先总览全库，再读取原图 RGBA，试提取一列或一行，只在恒定方向用 Repeat。验证透明边缘、接缝、顶点和包体，区分无损与抖色近似，应用有效改动并复审。"
  },
  {
    "id":"caps", "tab":"单轴切片", "title":"只缩短按钮中间的纯色段",
    "text":"左右各保留 16 像素，按 ASTC 4×4 的压缩块对齐，只留下 4 像素的中段。按钮宽度不变，仍用 12 个顶点。独立包实际减少 82 字节。",
    "metric":"纹理首层数据量", "values":[14080,3168],
    "rows":[["导入分辨率","160 × 88  →  36 × 88"],["逐像素一致","8 / 8 组画面"]],
    "captures":["unity-ui-art-optimization-skill/assets/captures/rounded-caps-before.png","unity-ui-art-optimization-skill/assets/captures/rounded-caps-after.png"],
    "source":"unity-ui-art-optimization-skill/references/reuse.md#keep-an-existing-pair-of-caps",
    "prompt":"用 Qin Unity 优化已有左右或上下边框的 Sliced 按钮和状态条。先总览全库，逐图检查单轴切片、Repeat 和复用。保持边框和代码框架不变，在目标格式下验证最小宽度、缩放、顶点和包体，应用有效改动并复审。"
  },
  {
    "id":"draws", "tab":"Draw Call", "title":"把 35 个静止方块合成静态批次",
    "text":"同一材质、两个机位，合批前后截图逐像素一致。引用的网格内存从 5,912 增至 103,976 字节，实际帧耗时还需在目标设备验证。",
    "metric":"每帧 Draw Call", "unit":" 次", "values":[36,2],
    "rows":[["SetPass","2 → 2"],["三角形","422 → 422"]],
    "captures":["examples/draw-calls/grid/cubes/current-0.png","examples/draw-calls/grid/cubes/candidate-0.png"],
    "source":"examples/draw-calls/README.md#reproduce-the-grid",
    "prompt":"用 Qin Unity 优化这个场景的 Draw Call。先定位开销，分别试验静态合批、阴影和后处理，在原机位和转向后复审逐像素差异、SetPass、三角形和内存，报告真机帧耗时的验证范围。"
  },
  {
    "id":"canvas", "tab":"UI 合批", "title":"把 24 个界面图标放进同一页",
    "text":"两个方向的截图逐像素一致，8 个点击目标保持不变。临时页比原图占用更多基础像素，应用前还要验证图集内存和触控。",
    "metric":"每帧 Draw Call", "unit":" 次", "values":[25,2],
    "rows":[["贴图页","24 → 1"],["SetPass","2 → 2"],["三角形","50 → 50"]],
    "captures":["examples/draw-calls/canvas/icons/current-0.png","examples/draw-calls/canvas/icons/candidate-0.png"],
    "source":"examples/draw-calls/README.md#reproduce-the-canvas",
    "prompt":"用 Qin Unity 优化整帧 Draw Call。逐项复审模型、材质、贴图、UI、字体、粒子、相机、阴影和后处理。检查实际提交和合批中断。UI 按横竖屏检查图集、遮罩与点击，对照左侧当前版和右侧优化版，列出像素差、耗时、内存和未验证项。"
  },
  {
    "id":"lighting", "tab":"3D 光照", "title":"先把车库的渲染比例从 2× 调到 1×",
    "text":"在 M4 上固定输出 1280×720，保留原灯光和反射探针，先单测超采样。放大看顶边和轮胎。再用同一比例比较烘焙、实时反射、渲染路径与 Volume。",
    "metric":"平均帧间隔", "unit":" ms", "values":[3.246,1.471],
    "rows":[["不限帧 FPS","308.1 → 679.7"],["P95 帧间隔","4.04 → 2.24 ms"]],
    "captures":["examples/car-lighting/current.jpg","examples/car-lighting/native.jpg"],
    "source":"examples/car-lighting/README.md#replay-the-car",
    "prompt":"用 Qin Unity 实测这个游戏的 3D 光照优化。先复审当前相机和光照数据，固定分辨率、画质与运动轨迹，按场景逐项录制灯光、烘焙、反射、渲染路径与 Volume。左边当前版本，右边候选。核对 FPS、P95、CPU、GPU 和常驻内存，标明画质代价与复测条件。"
  },
  {
    "id":"sprites", "tab":"UI 图集", "title":"让 120 个按钮共用一张图集",
    "text":"15 种徽章在同一界面出现。直接打图集会多下载 18,252 字节。过度缩小会让橙色徽章变糊。保留 128 像素后，再逐档测试压缩。放大检查轮廓与细线。",
    "metric":"每帧 Draw Call", "unit":" 次", "values":[16,2],
    "rows":[["贴图数量","32 → 18"],["压缩后下载","4,921,513 → 4,919,645 B"]],
    "captures":["examples/draw-calls/sprites/current.png","examples/draw-calls/sprites/tuned.png"],
    "source":"examples/draw-calls/sprites/README.md#replay-the-board",
    "prompt":"用 Qin Unity 优化这次新增、修改或打包的 2D 和 UI 图片。按界面和加载时机复审已有图集与最大显示尺寸。逐项对比绘制次数、显存、下载、画质、点击和布局，用同一玩家包场景轮流测速并回退无效改动。"
  }
];

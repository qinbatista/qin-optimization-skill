// Native captures and measurements are checked against their published sources in tests/test_site.py.
const cases = [
  {
    "id":"texture", "tab":"纹理尺寸", "title":"按实际显示尺寸导入树冠",
    "text":"树冠在游戏中最多显示为 192 × 144 像素。调整导入上限和每单位像素数，保持世界尺寸不变，减少纹理内存。",
    "metric":"纹理对象内存", "values":[3539952,394224],
    "rows":[["导入分辨率","768 × 576  →  256 × 192"],["轮廓重合率","99.965%"]],
    "captures":["examples/image-optimization/Captures/Import-Before.png","examples/image-optimization/Captures/Import-After.png"],
    "source":"examples/image-optimization/README.md#import-size-at-the-game-camera",
    "prompt":"用 Qin Unity 核对当前游戏的纹理尺寸。追踪实际用途、屏幕适配和最大缩放，逐图列出可安全调整的导入上限、PPU、内存预算和 Unity 同机位验证方案，先只读检查。"
  },
  {
    "id":"slice", "tab":"UI 九宫格", "title":"把圆角边框缩成九宫格",
    "text":"保留四角，只拉伸中间区域。八组画面逐像素一致，顶点从 4 个增加到 36 个，独立资源包仅减少 105 字节。",
    "metric":"纹理首层数据量", "values":[14080,400],
    "rows":[["独立包大小","4,550 B  →  4,445 B"],["逐像素一致","8 / 8 组画面"]],
    "captures":["unity-ui-art-optimization-skill/assets/captures/rounded-before.png","unity-ui-art-optimization-skill/assets/captures/rounded-after.png"],
    "source":"unity-ui-art-optimization-skill/references/reuse.md#reproduce-the-two-frame-cases",
    "prompt":"用 Qin Unity 只读审查相似 UI 边框和按钮，保留现有 uGUI 或 UI Toolkit 结构。列出可九宫格复用的区域，说明如何验证压缩后接缝、各缩放档位、顶点数和打包净收益。"
  },
  {
    "id":"ripple", "tab":"水波特效", "title":"用着色器计算水波",
    "text":"把 512 × 512 水波序列图替换为实时公式。两种背景下全部帧一致，简单隔帧播放则有 64 帧不同。还需在目标设备测算 GPU 开销。",
    "metric":"LZ4 材质包大小", "values":[68223,18631],
    "rows":[["序列图","512 × 512  →  无贴图"],["像素变化帧","0 / 130 帧"]],
    "captures":["unity-procedural-art-skill/assets/flipbook/sheet.png","unity-procedural-art-skill/assets/flipbook/math.png"],
    "source":"unity-procedural-art-skill/references/frame-animation.md#shader-and-blender",
    "prompt":"用 Qin Unity 追踪当前游戏中的序列帧和水波效果，评估可用 Shader 公式替代的素材。先只读列出候选，并给出逐帧、循环接缝、包体和真机 GPU 开销的对照方案。"
  },
  {
    "id":"atlas", "tab":"动画图集", "title":"复用水晶旋转的对称视角",
    "text":"保留八个独立角度，按原时序反向读取对应视图。图集高度减半，在两种背景下对照完整旋转和循环处的画面。",
    "metric":"LZ4 材质包大小", "values":[156024,87563],
    "rows":[["图集分辨率","512 × 512  →  512 × 256"],["像素变化帧","0 / 130 帧"]],
    "captures":["unity-procedural-art-skill/assets/flipbook/full-capture.png","unity-procedural-art-skill/assets/flipbook/keys-capture.png"],
    "source":"unity-procedural-art-skill/references/frame-animation.md#shader-and-blender",
    "prompt":"用 Qin Unity 只读核对当前游戏的动画图集，追踪播放代码，找出重复帧与可复用的对称视角，提供原时序、循环过渡、逐帧差异和压缩后包体的验证方案。"
  },
  {
    "id":"gradient", "tab":"单线渐变", "title":"一列像素铺满渐变背景",
    "text":"把 192 × 128 的纵向渐变缩成 1 × 128。横向用 Repeat，纵向用 Clamp，避免上下两端串色。明暗背景下的四档缩放都逐像素一致，仍用 4 个顶点。",
    "metric":"纹理首层数据量", "values":[98304,512],
    "rows":[["独立包大小","5,313 B  →  4,607 B"],["逐像素一致","8 / 8 组画面"]],
    "captures":["unity-ui-art-optimization-skill/assets/captures/gradient-before.png","unity-ui-art-optimization-skill/assets/captures/gradient-after.png"],
    "source":"unity-ui-art-optimization-skill/references/reuse.md#replay-the-gradient-example",
    "prompt":"用 Qin Unity 检查页签、悬停态、遮罩和高光的单轴渐变。读取原图 RGBA，试提取一列或一行，只在恒定方向使用 Repeat。逐项检查透明边缘、接缝、顶点数和打包收益，区分无损与抖色近似方案，先给出实际对比。"
  },
  {
    "id":"caps", "tab":"单轴切片", "title":"只缩短按钮中间的纯色段",
    "text":"左右各保留 16 像素，按 ASTC 4×4 的压缩块对齐，只留下 4 像素的中段。按钮宽度不变，仍用 12 个顶点。独立包实际减少 82 字节。",
    "metric":"纹理首层数据量", "values":[14080,3168],
    "rows":[["导入分辨率","160 × 88  →  36 × 88"],["逐像素一致","8 / 8 组画面"]],
    "captures":["unity-ui-art-optimization-skill/assets/captures/rounded-caps-before.png","unity-ui-art-optimization-skill/assets/captures/rounded-caps-after.png"],
    "source":"unity-ui-art-optimization-skill/references/reuse.md#keep-an-existing-pair-of-caps",
    "prompt":"用 Qin Unity 优化已有左右或上下边框的 Sliced 按钮和状态条。先总览全库，再逐图检查单轴切片、Repeat 和复用。保持边框和代码框架不变，在实际目标格式下验证最小宽度、缩放、顶点数和包体，只保留验证通过的改动。"
  }
];

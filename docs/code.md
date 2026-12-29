# 源码导航和开发调试

[项目首页](../README.md) · [制作步骤](reproduction.md) · [渲染拆解](rendering.md) · [时间轴](animation.md)

## 入口与数据流

[run.py](../run.py) 是外部调度器。它给子进程设置 `CANVAS_BUILD`，明确区分 `Build/demo` 和 `Build/local`。系统 Python 负责数值处理与媒体文件，Blender 用自己内置的 Python 读写场景。无需给系统 Python 安装 `bpy`。

```text
sample/strokes.json ─┬→ sample/prepare.py ───→ Ink.json、遮罩与音效
sample/plates.py ────┘                          │
sample/make_actor.py 或 Local/actor.blend         │
               ↓                               ↓
      Source/studio.py → scene.py → solve.py + perform.py
                       │        └→ drape.py ↔ Cloth/
                       ├→ paint.py + lookdev.py + objects.py
                       ├→ Stage.blend → render_saved.py → Actor/*.png
                       └→ metric.py → Blocking.json
                                             ↓
          director.py → screen.py → composite.py → edit_layers.py
                   │                    │                ├→ Playback/ → assemble.py → Canvas.blend
                   └→ foley.py → master.py → Audio/ ──────┤
                                                        └→ package_film.py → Canvas.mp4
                                                             ↓
                                            tools/review.py → Review.html
```

工作目录下的素材都是可再生数据。`sample/inputs.py` 只允许同名替换已定义的图片、笔画与音效。`Local/Assets/Reaction05.wav` 由本地声音步骤单独读取。没有网络请求、远程模型服务或真实应用控制。

## 改一处，去哪个文件

| 目标 | 代码 | 要留意的地方 |
| --- | --- | --- |
| 默认参数、GPU 后端、PNG 格式 | [run.py](../run.py)、[studio.py](../Source/studio.py)、[devices.py](../Source/devices.py) | `setrender` 设置颜色和采样。`render_saved.py` 会再应用命令行的设备、采样、尺寸 |
| 制作静止示例、模型入口检查 | [make_actor.py](../sample/make_actor.py)、[compat.py](../Source/compat.py) | 顶点标签、颜色图集、顶点组、骨骼与形态键 |
| 帧号、按钮、画纸缩放 | [plan.py](../Source/plan.py) | 分镜时刻用 `frame_at` 转成成片帧。画纸局部坐标通过 `screen_at` 映射 |
| 走位和焦距 | [camera.py](../Source/camera.py)、[scene.py](../Source/scene.py) | `p.size`、`p.fl`、`p.dist` 和光轴偏移共同决定屏幕位置 |
| 姿势、手势、手臂长度 | [controls.py](../Source/controls.py)、[solve.py](../Source/solve.py)、[perform.py](../Source/perform.py) | `handstyle` 定方向、`fingers` 定各指弯曲、`interact` 做接触求解 |
| 时间曲线和烘焙 | [keys.py](../Source/keys.py)、[channels.py](../Source/channels.py) | `Track` 负责采样。`curve` 将分量共用的时间点写到 Action、Slot 和 Channelbag |
| 表情控制 | [firstlook.py](../Source/firstlook.py)、[patience.py](../Source/patience.py)、[acting.py](../Source/acting.py) | 修改眉、眼、口的峰值与先后关系。具体键见 `controls.expr` |
| 二次形变与衣服 | [drape.py](../Source/drape.py)、[Cloth](../Cloth/) | `costume` 输出导向，读取模拟结果，再按方向回写关键帧 |
| 笔触、底板和色环 | [prepare.py](../sample/prepare.py)、[plates.py](../sample/plates.py)、[screen.py](../Source/screen.py) | 图片层的数组用 BGR。Pillow 绘制的内容用 RGB |
| 点击和手掌移动 | [director.py](../Source/director.py)、[composite.py](../Source/composite.py) | `cursor` 计算图块位置。`pointer` 绘制图块与击掌放射线 |
| 阴影、遮挡和独立剪辑层 | [edit_layers.py](../Source/edit_layers.py)、[assemble.py](../Source/assemble.py) | `Edit.json` 的一行就是一帧所需的图层引用和光标位置 |
| 声音和编码 | [foley.py](../Source/foley.py)、[master.py](../Source/master.py)、[package_film.py](../Source/package_film.py) | 分轨先统一处理再求和。视频流只编码一次，封装时直接复制视频流 |
| 检查、审片和图解 | [tools](../tools/) | `verify.py`、`check_blend.py`、`review.py`、`gallery.py` 和 `passes.py` 各自独立 |

### 为什么有些 Blender 文件看不到 import

[studio.py](../Source/studio.py) 的 `module(name)` 依次读取仓库内的同级脚本，在共享的 Blender 上下文中执行。`scene.py` 先装载曲线、基础材质、骨架、控制表和时间映射，再装载各段表演。`invite.py` 引入 `panel.py`，`perform.py` 引入 `camera.py`。`scene.build` 统一解算、烘焙和保存。首选入口是 `run.py`，单独执行一个动作表会缺少全局变量。仅运行你信任并已检查过的源代码和工程。

### 拆开检查 Blender 生成步骤

先执行 `python run.py prepare`，再从项目根目录运行下方命令。这里用短路径别名指向可执行程序，若已将 Blender 放进 PATH，也可直接使用 `blender`。

```powershell
$env:CANVAS_BUILD = (Resolve-Path .\Build\demo).Path
$blenderExe = (Get-Command blender -ErrorAction Stop).Source
& $blenderExe -b --factory-startup --disable-autoexec "$env:CANVAS_BUILD\actor.blend" --python-exit-code 1 -P Source/studio.py -- lookdev script scene mode H device AUTO width 1280 spp 6 solve 1-2670 full audit auditname Render/Debug save saveas "$env:CANVAS_BUILD\Render\Debug.blend" build
```

`--` 左边由 Blender 解析，右边由 `studio.py` 的 `opt` 解析，使用成对的名称和值。`solve 1-2670` 一直计算到末帧，`full` 整理工作区并打包纹理，`audit` 写出姿态坐标，`save` 保存场景，末尾的 `build` 在保存后退出。这里使用独立的 `Debug.blend` 和 `Debug.json`，方便比较。

- 额外加 `probe probename Render/TestMotion` 可以输出含骨骼四元数、肩肘腕、相机和手部数据的 NPZ，见 [probe.py](../Source/probe.py)。
- 额外加 `eval` 会在每帧读取已烘焙骨骼和相机，速度明显慢于只做投影统计。结果写在每行的 `optical` 和 `readback`。
- 需要局部碰撞排查时，先读 [intersect.py](../Source/intersect.py) 的分区条件。它使用原模型的材质索引和顶点组。换角色后要先检查分区映射。通过 `python run.py contacts --frames 125-148,2580,2654` 查看候选帧，详见[服装排查](garments.md)。
- [study.py](../tools/study.py) 生成角色教学工程副本。它检查内置示例的角色结构和图片清单，同时处理贴图路径、文件浏览器目录和贴图内的附加信息。自备工程仍需逐项排查，不能用它保证任意文件适合公开。
- 要重做教程图，可在完成 `demo` 配置的 `full` 后运行 `python tools/gallery.py`。图片输出到 `Build/demo/Guide/`，额外的四阶段材质图由 `python run.py light --spp 12` 生成。`tools/legends.py` 会选择已安装的中文字体，若未找到则显示英文标签。

## 测试与验证边界

```sh
python -m unittest discover -s tests -v
python run.py verify
python tools/public_check.py
```

第一条在临时目录生成数据，检查分镜映射、插值、笔触、接触目标、遮挡和素材隔离。第二条需要完整构建。第三条需要 Git 工作树和已暂存文件，适用于准备发布时，直接下载 ZIP 的读者可以跳过。

**本版复核记录。** 在 Windows 和 Blender 5.2.2 上用自备的原绑定、数据图和布料结果运行本地配置，抽渲 28 个画面。把输出的 `Blocking.json` 与制作工程的同名文件逐帧比对，2670 条记录一致。这一对照只检查动作数据。仓库内置的原创角色使用自己的接触偏移，不应拿它和另一套角色逐像素比较。

控制点误差衡量的是算法给出的骨骼位置。渲染图上的指腹大小、眼皮相交、头发与手指之间的遮挡仍然需要检查画面。不同驱动、采样和视频编码器会产生少量像素差别。复现时先对齐帧号、姿态、透明层、剪辑长度和图像内容。

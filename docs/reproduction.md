# 从空目录复现 89 秒动画

[回到首页](../README.md) · [换角色](character.md) · [角色如何渲染](rendering.md) · [动作设计](animation.md) · [剪辑与回渲](editing.md)

下面所有命令从含 `run.py` 的仓库根目录执行。示例使用本地文件和独立的 Blender 后台进程。它不操作真实桌面，不需要登录游戏、启动绘图软件或提供接口密钥。依赖安装好以后可离线生成。

## 1　选一种开始方式

| 想做的事 | 命令 | 主要结果 |
| --- | --- | --- |
| 检查环境 | `python run.py doctor` | Python、四个库、Blender、FFmpeg 与 FFprobe 的版本 |
| 先看一张 | `python run.py demo --frames 402 --width 1280 --spp 6` | `Build/demo/Demo/Composite/0402.png` |
| 看原始绑定 | `python run.py standin` | `Build/demo/actor.blend` |
| 备齐示例底板与遮罩 | `python run.py prepare` | `Build/demo/Assets/` 和 `Fields/` |
| 查模型接口 | `python run.py check --profile local` | 骨架、材质、表情和贴图检查 |
| 比较四种材质输出 | `python run.py light --frames 695 --spp 12` | `Build/demo/Lighting/Comparison.jpg` |
| 看默认 12 个关键画面 | `python run.py demo` | `Build/demo/Demo/Actor/` 和 `Composite/` |
| 看等待到笑场 | `python run.py clip --frames 307-442` | `Build/demo/Clip/Preview.mp4` |
| 只生成三维表演工程 | `python run.py stage` | `Build/demo/Render/Stage.blend` |
| 提取独立教学场景 | `python run.py study` | 从已生成的示例舞台导出 `Build/demo/Study/Canvas-Studio-Character.blend` |
| 查找手、裙摆等局部网格相交 | `python run.py contacts` | 在现有舞台逐帧检查，输出 `Build/demo/Render/Contacts.json` |
| 完整重建 | `python run.py full` | `Build/demo/Render/Canvas.mp4`、`Canvas.blend` 和 `Review.html` |

先看关键帧，再决定是否渲染全部 2670 帧。生成的文件始终在 `Build/`。建议整片预留至少 15 GB 空间，实际大小随贴图、分辨率、压缩和角色复杂度而变。有多个版本或自备高清资源时需留更多。`demo`、`clip`、`light` 使用自己的输出子目录，便于保留完整工程。

## 2　安装

在 GitHub 的 **Code → Download ZIP** 下载并解压，或复制本仓库的 HTTPS 地址后用 Git 克隆。选择一个有写权限的短路径。仓库目录中应能同时看到 `run.py`、`Source/`、`sample/` 和 `requirements.txt`。

| 软件 | 本项目的用途 |
| --- | --- |
| Python 3.12，64 位 | 生成底板、还原笔画、合成、声音、校验。建议使用独立虚拟环境 |
| Blender 5.2 LTS | 后台建模、动作烘焙、Cycles 渲染和 VSE 剪辑。脚本使用这一代的 Action Slot 和序列 API |
| FFmpeg 与 FFprobe | 生成 MP4、审片缩略图和校验媒体。FFmpeg 需有 `libx264` 和 AAC。只做静帧或角色工程可暂时跳过 |
| NumPy、SciPy、Pillow、OpenCV Headless | 由 `requirements.txt` 安装到系统 Python 的虚拟环境。Blender 自带的 Python 用自己的 NumPy |

用于干净环境验收的组合为 Python 3.12.10、Blender 5.2.2 LTS、NumPy 2.6.0、SciPy 1.18.1、Pillow 12.3.0 和 opencv-python-headless 5.1.0.95。若之后依赖更新造成差异，可在另一个 Python 3.12 虚拟环境里按下面的版本重试。

```sh
python -m pip install numpy==2.6.0 scipy==1.18.1 Pillow==12.3.0 opencv-python-headless==5.1.0.95
```

### Windows PowerShell

以下写法直接指定虚拟环境的解释器，无需更改脚本执行策略。进入项目目录后运行。

```powershell
py -3.12 -m venv .venv
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install -r requirements.txt
& $py run.py doctor
& $py run.py demo --frames 402 --width 1280 --spp 6
```

若系统只提供 `python` 命令，先检查 `python --version`，确认是 3.12 后用 `python -m venv .venv`。若 Blender 不在 PATH，且未安装在默认位置，用以下写法在当前终端指定安装位置。将示例中的相对路径替换成你自己的可执行文件路径。

```powershell
$env:BLENDER = (Resolve-Path '..\blender\blender.exe').Path
$env:PATH = (Resolve-Path '..\ffmpeg\bin').Path + [IO.Path]::PathSeparator + $env:PATH
& $py run.py doctor
```

后续命令若写作 `python run.py ...`，可继续写成 `& $py run.py ...`。重新打开 PowerShell 时重新设置 `$py` 和必要的环境变量。也可以为单次调用加上 `--blender "实际的可执行文件路径"`。

### Linux 或 macOS

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py doctor
python run.py demo --frames 402
```

让 `blender`、`ffmpeg`、`ffprobe` 在 PATH 中可用，或用 `BLENDER` 环境变量指向 Blender 可执行文件。Windows 是实际验收平台。其他系统的驱动、编码器和中文字体需要在本机确认。命令中的 `--device CPU` 可用于先排查设备问题。

## 3　第一轮检查

```sh
python -m unittest discover -s tests -v
python run.py demo --frames 1,164,228,318,402,561,695,1012,1399,2319,2580,2654
python run.py clip --frames 307-442 --width 1280 --spp 6 --speed fast
```

第一条命令只用临时目录和程序化素材，检查时间换算、按键位置、笔触、遮挡和输入结构。第二条命令也会求解**完整时间线**，只对选中的帧执行 Cycles 出图。这样能保留视线跟随、发束惯性和布料的历史状态。第三条命令输出 136 帧、约 4.53 秒的连续画面，音频按成片帧号裁切。

```text
Build/demo/
├── actor.blend
├── Assets/
├── Fields/
├── Cloth/
├── Demo/
│   ├── Stage.blend          摄影机、人物、表情、材质，含完整动作
│   ├── Blocking.json        每帧屏幕投影和接触点
│   ├── Actor/               透明 PNG
│   └── Composite/           带完整桌面的 PNG
├── Clip/Preview.mp4
├── Lighting/Comparison.jpg
└── Render/                  完整成片、分层素材与剪辑
```

`--frames` 支持单帧 `402`、闭区间 `382-419` 或列表 `164,228,396-402,2580`。`clip` 只接受一个连续区间，`light` 只接受一帧。`demo` 和 `clip` 默认 1280 × 720。`light` 默认 2560 × 1440。三者可选宽度 640、960、1280、1920、2560，高度按 16:9 自动确定。完整剪辑固定 2560 × 1440。

### 只生成角色教学文件

若只想看成品，下载 **Releases → v1.0.0 → Canvas-Studio-Character.blend**，直接用 Blender 5.2 LTS 打开，按 F12。自行构建同一场景时，下面三步可以省去长时间的整片出图。

```sh
python run.py cloth
python run.py stage --cloth --spp 12
python run.py study
```

`study` 读取示例的 `Build/demo/Render/Stage.blend`，另存至 `Build/demo/Study/`。默认显示第 695 帧，内置一张调色板和四张数据图。已做完示例 `full` 时只运行最后一步即可。教学文件不能作为未绑定的输入反复构建。`study` 只支持原样生成的示例，不对自备模型做隐私处理。

## 4　用布料模拟完成整片

快速路线直接运行 `python run.py full`，角色有骨骼导向和避让。若要重现公开放映版使用的布料步骤，按顺序执行以下两条命令。

```sh
python run.py cloth
python run.py full --cloth --spp 12 --crf 12 --speed medium
```

`cloth` 在 `Build/demo/Cloth/Trial/` 生成 `Drape.blend`、MDD 动作缓存、模拟结果和 `filtered.npz`。下一步加 `--cloth` 才会把结果转回裙骨和袖骨。公开示例为短袖，袖骨接口用于兼容长袖模型。换角色或改动作后重做布料，避免使用旧姿态的模拟。

| 过程 | 做法 | 源码 |
| --- | --- | --- |
| 动作导向 | 每帧收集裙摆、袖片、关节与身体朝向，保存 `trajTrial.npz` | [drape.py](../Source/drape.py) |
| 低模代理 | 裙摆用 7 圈 × 16 列，双袖各用 19 行 × 3 列，建立碰撞胶囊并加 30 帧预滚 | [cut.py](../Cloth/cut.py) |
| 模拟 | 重力 Z 为 −7.6。裙摆质量 0.137、质量步数（Quality Steps）7，袖片质量 0.116、质量步数（Quality Steps）6。碰撞距离 5.5 mm，解算碰撞质量 4，关闭自碰撞 | [drift.py](../Cloth/drift.py) |
| 回写 | 平滑不连续位移，沿边长约束回收偏移。将过滤后各段方向转成骨骼旋转并烘焙 | [finish.py](../Cloth/finish.py)、[drape.py](../Source/drape.py) |

布料在代理网格上计算，高模沿原蒙皮变形。原始服装上的贴图、装饰和材质编号都能保留。手部仍需要姿态避让。碰撞骨的近似形状与新模型差距过大时，回到 `cut.py` 调整胶囊半径，检查第 228、488、610、1012 和 2580 帧。

要区分权重、衣料碰撞和手势问题，参考[衣服不贴身或手穿过裙摆时怎么查](garments.md)。

**出片过程。** `full` 准备素材，写出 `Stage.blend` 与 `Blocking.json`，重新打开三维场景渲染透明序列，生成音效分轨，叠加界面、光标和接触阴影，编码视频，组装 `Canvas.blend`，生成离线审片页，最后调用校验。只需要其中几步时可以分开运行。

```sh
python run.py stage --cloth --spp 12
python run.py render --spp 12
python run.py finish --crf 12 --speed medium
python run.py verify
```

`--spp` 影响 Cycles 的每像素采样，`--crf` 影响 H.264 有损压缩，数值越小通常保留更多细节。`--speed` 是编码速度预设。修改编码参数不用重渲人物。`--device AUTO` 会尝试可用的 GPU 后端，实际采用的设备可在 `Cycles device` 一行看到。

### 中途停止后继续

若是完整人物序列渲到一半，保持相同的采样数与配置名称，执行下列命令。

```sh
python run.py full --resume --spp 12
```

继续时直接读已保存的 `Render/Stage.blend`，已烘焙的布料保存在里面，不再加 `--cloth`。脚本比对场景、姿态文件、宽度和采样，按当前批次的时间戳检查 PNG 头尾及尺寸。单帧先写 `.partial.png`，写完才替换正式文件。如果素材、动作或采样已变，请重建相关步骤。手动局部补帧后应使用 `finish` 而非继续旧批次。若角色图都已完成，仅导出或剪辑失败，修复后直接 `python run.py finish`。仅审片页需要重建时用 `python run.py review`。

## 5　换成本地素材

先按 [角色接入说明](character.md) 准备 `Local/actor.blend`。下列输入都留在本机。脚本先做一份完整示例，再按明确的文件名选择替换。`--profile local` 的产物在 `Build/local/`。

```sh
python run.py check --profile local
python run.py prepare --profile local
python run.py demo --profile local --frames 141,164,204,402,561,1012,2319,2580,2654 --width 1920
python run.py cloth --profile local
python run.py full --profile local --cloth --spp 40
```

不替换界面时，自己的角色也能出现在示例港口与画室中。自备界面建议从 `Build/demo/Assets/` 的空白模板开始，按原尺寸对齐。图片为 RGB PNG，最后三类光标另带 Alpha。每个文件都有独立的像素坐标约定。

| `Local/Assets/` 内文件 | 尺寸或格式 | 要点 |
| --- | --- | --- |
| `Locked.png` | 2560 × 1440 | 已清除原人物的固定底板。中下方状态条在 x=965–1528、y=1300–1354 一带 |
| `Desktop.png` | 2560 × 1440 | 干净桌面，绘画图标中心在 (565,451)。不要烘入任务栏和光标 |
| `Title2560.png`、`Title1480.png` | 2560 × 48、1480 × 48 | 取左右两端，客户区实际宽度由时间线决定 |
| `TaskGame.png`、`TaskDesk.png`、`TaskClip.png`、`TaskPaint.png` | 各 2560 × 72 | 四个激活状态，放在 y=1368 |
| `Studio.png` | 1690 × 873 | 全局起点 (424,234)，启动区中心在局部 (58,187) |
| `Empty.png` | 2560 × 1368 | 新建图标中心在 (416,92) |
| `Create.png` | 750 × 864 | 全局起点 (905,243)，确认按钮在局部 (667,70) |
| `UI_tool.png`、`UI_pencil.png`、`UI_brush.png`、`UI_hand.png` | 2560 × 1368 | 画面窗口从 (370,162) 开始，大小 1639 × 1075。导航器从 (2155,137) 开始，大小 345 × 244 |
| `Tools_toolK.png`、`Tools_pencilK.png`、`Tools_brushK/V/B/Y/G/R`、`Tools_handK/R` | 各 349 × 1262 | 后缀表示多个独立 PNG，例如 `Tools_brushV.png`。工具栏从 (0,106) 开始，色环全局中心 (207,770)，半径 129 |
| `Arrow.png` | 240 × 368 RGBA | 箭头尖靠左上角 |
| `Hand.png` | 360 × 360 RGBA | 击掌时把手掌中心放在目标上 |
| `Cursor_K/V/B/Y/G/R` | 各 256 × 256 RGBA | 每色一个 PNG，例如 `Cursor_R.png`。圆心是笔尖 |

- `Idle.npz` 可含一小块局部循环。`party` 是 uint8 BGR 数组，形状为 `(帧数,264,152,3)`，`matte` 是 `(264,152)` 的 uint8 遮罩，起点为 (2080,608)。示例遮罩全零，实际灯光和萤火由程序计算。
- 替换线稿优先修改 [strokes.json](../sample/strokes.json)。若已有整套栅格缓存，需要同时放入 `Ink.json`、`Canvas.png`、`StrokeTimes.png`、`Overlaps.npz`。四者时序一致才会正确叠画。[inputs.py](../sample/inputs.py) 检查尺寸、帧号和数据类型。
- `Local/Fields/` 可以单独覆盖任意一张 RGB 遮罩。原片的 `FaceDir`、`Makeup`、`HairBrush` 为 1250 × 1250，`EyeCrystal` 为 700 × 700。示例以 768 × 768 生成，关键在于通道布局和 UV。
- `Touch.wav` 是选用的 48 kHz 立体声 PCM16 音效库，时长至少 12.47 秒。要替换它，参照 `sample/prepare.py` 里的 `foley_bank` 保持各段时间槽。可选的 `Local/Assets/Reaction05.wav` 只在本地配置末尾启用，使用自己有权使用的短促声音。
- 若替换素材带有中文标题，可给 `CANVAS_FONT` 环境变量指定本机支持中文的字体路径。示例界面中的英文标签使用 Pillow 内置字体。

### 采集底板时的做法

在干净的临时桌面上操作，关闭消息弹窗，隐藏账户标记和最近打开的文件。录制原尺寸无损静帧时要统一系统缩放比例。若源画面是 2560 × 1600，原开场相机以中间 1440 行为参照，即上下各裁掉 80 px。桌面与绘画底板按各自的模板重排。把鼠标单独作为透明图，避免录下第二个箭头。不要把含个人信息的帧、缩略图或本地缓存发到仓库。

## 6　常见问题

| 现象 | 优先检查 |
| --- | --- |
| 找不到 Blender | 用 `--blender` 指向程序本身，再跑 `doctor`。确认使用 5.2 LTS |
| `No module named bpy` | 通过 `run.py` 启动后台 Blender。用普通 Python 直接运行 `Source/studio.py` 找不到 Blender 内置模块 |
| `cv2`、`scipy` 缺失 | 确认安装依赖和运行 `run.py` 使用同一个 Python。避免在同一环境混装多个 OpenCV 轮子 |
| 文件已经生成，预览还是旧的 | 核对 `demo` 或 `local` 目录、选帧和修改的是 `Stage.blend` 还是 `Canvas.blend`。未选中的旧帧会保留 |
| 图标点不准 | 用 [坐标表](animation.md) 核对窗口的全局位置与图标局部位置。检查真实分辨率和 DPI |
| 本地模型报缺骨骼 | 核对全角数字、.L/.R、手捩和裙骨编号。先用 `check`，再用少量关键帧试渲 |
| `Resume refused` | 核对采样、场景和动作文件。若改过，去掉 `--resume` 重新渲染所需帧 |
| `verify` 只在换角色后报触点偏差 | 看 `Blocking.json` 和 [角色验收顺序](character.md)。修骨长、指尖或控制姿态，不要只放宽测试阈值 |

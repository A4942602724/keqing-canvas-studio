# 刻晴和我一起画画 · Canvas Studio

用 Blender 和 Python 做一段连续的桌面动画。角色从港口走到窗口前，伸手够标题栏，从任务栏后面探出身子，点开画室，用食指画下第一笔。鼠标接过她的画，最后变成一只手，与她击掌。

**89 秒 · 2670 帧 · 30 fps · 2560 × 1440 · Blender 5.2 LTS · Cycles**

![开源示例小墨从港口进入桌面，和鼠标共同画画](docs/images/scene.jpg)

这是《刻晴和我一起画画》的制作源码。公开版用程序生成的原创角色**小墨**、虚构港口和绘画界面演示同一套摄影机、表情、手势、布料、指绘、合成和剪辑流程。下载后可以直接跑通整片，无需游戏、绘画软件或第三方角色模型。原片的模型、真实录屏、私人语音和原版视频不随仓库分发。希望替换角色或背景时，请准备有权使用的素材。

## 先看效果，或直接打开角色

在仓库首页打开 **Releases → v1.0.0 → Assets**。下面三份文件可独立使用。

| 想做什么 | 下载哪一份 | 打开后怎么做 |
| --- | --- | --- |
| 快速看完 89 秒 | `Canvas-Studio-Preview-720p.mp4` | 直接播放，附程序生成的音效 |
| 逐帧看表情和指尖 | `Canvas-Studio-Demo-v1.0.0.zip` | 解压，保留 `Review.html` 与 `Canvas.mp4` 在同一目录。打开网页，按 1、2、3 切换全画面、表情、手部 |
| 直接渲染角色 | `Canvas-Studio-Character.blend` | 用 Blender 5.2 LTS 打开，按 **F12**。5 张纹理和整段动作已打包，无需安装 Python 或插件 |

教学工程默认停在第 **695** 帧。把帧号改到 **145** 看港口冷光，**204** 看光色交接，**402** 看皱眉笑，**1399** 看指绘，**2654** 看双手比耶。教学工程单独输出透明角色。要编辑界面、光标与声音，请按下面步骤生成完整剪辑。

## 从源码渲染五张关键帧

安装 64 位 Python 3.12 与 Blender 5.2 LTS。做视频还需要 PATH 中有 FFmpeg 和 FFprobe。下载代码，解压到有写权限的目录，在含 `run.py` 的文件夹打开终端。以下是 Windows PowerShell 示例。

```powershell
py -3.12 -m venv .venv
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -m pip install -r requirements.txt
& $py run.py doctor
& $py run.py demo --frames 164,402,1399,2580,2654
```

若程序找不到 Blender，可在命令末尾加 `--blender "你的 Blender 可执行文件路径"`。其他平台、设备选择和分步操作见[从空目录开始](docs/reproduction.md)。

打开 `Build/demo/Demo/Composite/0402.png` 看皱着眉头的笑容。旁边的 `Actor/0402.png` 是能直接合成的透明人物层。`Stage.blend` 有完整三维表演和时间线，即使这次只选了五张图也能拖动查看动作。

## 角色怎么渲染

```powershell
& $py run.py light --frames 695 --spp 12
```

![基础色、港口夜色、桌面光、墨线四张真实渲染](docs/images/materials.jpg)

打开 `Build/demo/Lighting/Comparison.jpg` 对比四张图，再打开同目录 `Stage.blend`，跳到第 695 帧按 F12。角色在 Cycles 节点里用法线和光向量做分色，用头部空间的方向图控制脸颊与刘海投影，复制蒙皮网格生成随景别调整的轮廓线。港口与桌面有两套光色，第 185–228 帧逐渐交接。

- **想照着搭材质**，看[角色渲染手册](docs/rendering.md)。内含光向量、明暗门限、四张遮罩的 RGB 通道、肤色、发丝、描边和透明输出设置。
- **想换成自己的角色**，看[模型与绑定接口](docs/character.md)。先准备 `Local/actor.blend`，再运行 `& $py run.py check --profile local`。通用模型需要适配骨架、表情、比例和材质槽。
- **想修衣服悬空和穿模**，看[权重、姿势修形和布料碰撞](docs/garments.md)。已有三维舞台时运行 `& $py run.py contacts`，逐帧标出手、裙摆等部位可能相交的位置。
- **想知道她怎么精准点到按钮**，看[从屏幕坐标到三维表演](docs/animation.md)。包含分镜时刻和成片帧的换算、相机反投影、手臂求解、笔触和改按钮的实践。

## 让角色等一下，再笑

![等待、点击、皱眉笑和放松四帧表情](docs/images/acting.jpg)

原分镜在等待用户帮忙处放慢了节奏。第 382 帧鼠标点下最小化，第 400 帧双眼已经闭成弧线，眉心还保持着压力，第 431 帧才放松并转头。表情数值可以在 [patience.py](Source/patience.py) 里直接修改。

```powershell
& $py run.py clip --frames 307-442 --width 1280 --spp 6
```

结果是带音效的 `Build/demo/Clip/Preview.mp4`。要查看画心时的微表情，可以把区间换成 `2256-2360`。

## 生成整片和可编辑工程

```powershell
& $py run.py cloth
& $py run.py full --cloth --spp 12
```

第一条为低模裙摆和袖片做布料模拟，第二条把结果写回三维动画，再生成整片。若先测试无模拟版本，直接运行 `& $py run.py full`。耗时取决于设备，建议先用 `demo` 确认画面。完整构建后会自动检查影片与工程。

| `Build/demo/Render/` 内文件 | 用途 |
| --- | --- |
| `Canvas.mp4`、`Review.html` | 播放成片，逐帧定位 18 段动作 |
| `Stage.blend` | 编辑绑定、动作、形态键、摄影机与材质 |
| `Canvas.blend` | 11 轨剪辑，带五条声音轨、缓存角色和可切换的三维场景 |
| `Actor/`、`Playback/`、`Audio/` | 透明人物、可重用的分层图片和声音 |
| `Blocking.json` | 每帧的人物、手指、接触点和误差 |

**继续学习**　[安装与断点续渲](docs/reproduction.md) · [角色和材质](docs/character.md) · [打光与出图](docs/rendering.md) · [动作和窗口](docs/animation.md) · [服装修正](docs/garments.md) · [剪辑、补帧与审片](docs/editing.md) · [代码导航](docs/code.md)

## 公开范围

项目代码与原创示例按 [GPL-3.0-or-later](LICENSE) 发布。第三方素材需自行取得使用权。公开示例沿用制作方法与动作时序，画面因角色、底板和贴图不同而有区别。`Local/`、`Build/` 和本地配置默认排除在 Git 之外。公开自己的版本前请阅读[许可、素材与隐私](NOTICE.md)。

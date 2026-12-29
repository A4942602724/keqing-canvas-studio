# 从屏幕坐标到三维表演

[首页](../README.md) · [角色接入](character.md) · [渲染](rendering.md) · [剪辑](editing.md)

动画在三处共用一套坐标。Blender 用它求出手指应到的地方，二维合成器用它决定窗口和画布的位置，音效脚本用它确定触发时刻和左右声像。基准画面为 2560 × 1440，原点是左上角，X 向右、Y 向下。只在输出小样时整体缩放。

![示例角色等待、皱眉笑和放松的关键帧](images/acting.jpg)

## 1　先找到要改的那一帧

`f` 是从 1 开始的成片帧，播放器时间为 `(f − 1) / 30` 秒。`b` 是剧本里的分镜时刻。等待用户帮忙的段落加长了 60 帧。[plan.py](../Source/plan.py) 提供 `frame_at(b)` 和 `beat_at(f)`，中间有两段缓冲。分镜时刻在 316 以前与成片帧相同，384 起统一加 60。中间请用函数换算。`patience.py` 的表格已经按成片帧填写，进主轨前会转换一次。

| 成片帧 | 分镜时刻 | 事件 | 主入口 |
| --- | --- | --- | --- |
| 1–164 | 1–164 | 走近、抬眼、触碰还原 | [arrival](../Source/arrival.py)、[firstlook](../Source/firstlook.py) |
| 164–228 | 164–228 | 缩窗、探身、从夜光转为桌面光 | [camera](../Source/camera.py)、[objects](../Source/objects.py) |
| 269、298 | 269、298 | 尝试够最小化按钮 | [gentle](../Source/gentle.py)、[perform](../Source/perform.py) |
| 318–365 | `beat_at(f)` | 抿嘴等候，目光跟向鼠标 | [patience](../Source/patience.py) |
| 382 | 351 | 鼠标按最小化 | [director](../Source/director.py)、[screen](../Source/screen.py) |
| 396–419 | 358–369.5 | 眯眼笑，眉心还皱着 | [patience](../Source/patience.py) |
| 420–438 | `beat_at(f)` | 睁眼、松眉、转回桌面 | [patience](../Source/patience.py) |
| 488、494、528 | 428、434、468 | 双击图标、进入绘画 | [panel](../Source/panel.py) |
| 561、610 | 501、550 | 小跳点新建、确认画布 | [hop](../Source/hop.py)、[panel](../Source/panel.py) |
| 695–748 | 635–688 | 扶任务栏、招呼对方 | [invite](../Source/invite.py) |
| 844、885 | 784、825 | 选笔刷、点紫色 | [panel](../Source/panel.py) |
| 1012–1594 | 952–1534 | 食指画 22 笔紫线 | [finger](../Source/finger.py)、[perform](../Source/perform.py) |
| 1656、1714 | 1596、1654 | 鼠标接手、第一笔蓝花 | [director](../Source/director.py)、[together](../Source/together.py) |
| 1979、2118 | 1919、2058 | 太阳、草地 | [together](../Source/together.py) |
| 2272–2338 | 2212–2278 | 画心、放大眼睛、短暂小圆口、淡粉 | [acting](../Source/acting.py)、[nuances](../Source/nuances.py)、[oval](../Source/oval.py) |
| 2580 | 2520 | 鼠标变小手，掌心击掌 | [director](../Source/director.py)、[composite](../Source/composite.py) |
| 2626–2670 | 2566–2610 | 露出笑眼，双手比耶 | [together](../Source/together.py)、[acting](../Source/acting.py) |

**改表情的小练习。** 对照 [patience.py](../Source/patience.py) 的第 354、382、396、400、419、426、431 帧。第 354 帧的 `flat=0.604` 压低眼睑，`pout=0.781` 收窄嘴角。第 400 帧 `joy=1` 把双眼闭成弧，`brow=0.712` 保留眉间压力，`arc=0.904` 和 `crook=0.213` 让嘴角略微不对称。第 419 帧还保留少量皱眉，随后先松嘴角再放松眉心。要改成更早释然，可以只降低 408 到 419 帧的 `brow` 与 `ranger`，保留眼睑时序。运行下面的小段看节奏。

```sh
python run.py clip --frames 307-442 --width 1280 --spp 6
```

[scene.py](../Source/scene.py) 先依次执行分段脚本，再按时间整理表格。后面的 `acting.py` 和 `patience.py` 会覆盖特定区间。若前面的数值改了却没生效，先查是否有后续覆盖。[keys.py](../Source/keys.py) 用分段三次曲线衔接关键姿态，在斜率换向处收住速度，烘焙时按误差删减冗余键。

## 2　让缩窗和透视同时成立

背景使用一张稳定的 `Locked.png`。先在原始分辨率完成背景清理，再按 [window](../Source/plan.py) 给出的矩形缩放。不要在每一帧独立补背景，柱子和屋顶容易漂。萤光和灯笼亮度另算，主体位移来自真实的三维走位。

| 时刻 | 窗口或相机 |
| --- | --- |
| 第 1–54 帧 | 底板占满 2560 × 1440。第 54–72 帧移入 48 px 标题栏 |
| 第 164 帧 | 人物左手指向 `(2457,24)`，开始缩小窗口 |
| 第 185 帧 | 左上角 `(44,483)`，客户区 1488 × 837，标题栏高 48，右沿 x=1532 |
| 第 186–235 帧 | 相机主点从客户区中心过渡到屏幕中心，焦距用倒数插值，俯角从 14.015° 降至 1° |
| 第 382 帧 | 鼠标到达 `(1364,507)`。第 383–400 帧完成最小化 |

摄影机水平传感器为 36 mm。原视角的水平焦距为 1918 px，对应约 26.97 mm。窗口缩小时，焦距先按客户区宽度同步乘 `w / 2560`，第 185 帧约为 15.68 mm。出窗后逐渐接到 6850 px，约 96.33 mm。焦距变长的同时，脚本用角色目标屏幕尺寸反推相机距离。只改焦距会让人突然变大。

```text
u = ramp(f, 186, 235)
F = 1 / mix(1 / (1918 × w / 2560), 1 / 6850, u)
镜头毫米数 = F × 36 / 2560
shift_x = (1280 − cx) / 2560
shift_y = (cy − 720) / 2560
```

[`camera.py`](../Source/camera.py) 的 `shifted`、`place_camera`、`project` 和 `worldpt` 分别负责机位、位置、投影和反投影。[objects.py](../Source/objects.py) 把标题栏、右框和任务栏做成带 Holdout 材质的平面，按相机空间的深度逐帧反推位置。第 209 帧右框退出，任务栏上边界为 y=1368。合成里再用 [`body`](../Source/composite.py) 限制下沿，扶栏时只给手指附近留出一段可见区间。

## 3　让手指碰到正确位置

![指尖点击、落笔与击掌的局部对位](images/hand.jpg)

| 成片帧 | 目标点 | 谁接触 |
| --- | --- | --- |
| 164 | `(2457,24)` | 左食指，还原 |
| 382 | `(1364,507)` | 用户光标，最小化。此处角色有意够不到 |
| 488、494 | `(565,451)` | 左食指，双击绘图入口 |
| 528 | `(482,421)` | 左食指，打开绘画工作区 |
| 561 | `(416,92)` | 左食指，小跳点新建 |
| 610 | `(1572,313)` | 右食指，确认 |
| 844、885 | `(231,252)`、`(95,834)` | 左食指，选画笔和紫色 |
| 2580 | `(1333,693)` | 右掌心与光标手掌重合 |

1. 以按钮中心为目标，给手指定接触深度、手指方向和掌心法线。`worldpt` 从屏幕和深度得到三维位置。
2. [`twolink`](../Source/solve.py) 以肩、腕和极向量确定肘的位置。骨长来自模型。设上臂和前臂长为 `a,b`，肩腕距离为 `d`，则肘沿肩腕轴的投影是 `(d²+a²−b²)/(2d)`。极向量决定肘弯朝向。
3. [`interact`](../Source/perform.py) 先摆手与各指，再用「目标减实际接触点」回推腕部，至多迭代 7 次。手指离开后先沿深度收回，再平移。另一只手走 `loose` 和 [drape.py](../Source/drape.py) 的裙摆避让。
4. 第 561 帧的跳跃取分镜时刻 `b=501` 为最高点。中间一段用 `0.163 − 9.81 × (b−501)² / 1800` 米，起落两侧接有速度约束的缓动。前一小段先下沉约 5.3 cm，落地后再屈膝吸收。
5. 检查 `Blocking.json` 的 `lock`、`arms` 和 `penmiss`。这是骨骼空间的检查。完整构建还会重新打开剪辑工程，用摄影机重新投影抽样指尖骨。最后用透明图看手指网格有没有偏离骨端。

### 实例　把新建按钮向右挪 24 px

先保留一份未改动版本。把目标 x 从 416 改到 440，按以下顺序修改。

- 在 [sample/plates.py](../sample/plates.py) 的 `paper_ui` 移动新建图标。若使用自备素材，则移动 `Empty.png` 中相应的图标。
- 在 [plan.py](../Source/plan.py) 的 `buttons`、[panel.py](../Source/panel.py)、[hop.py](../Source/hop.py) 和 [perform.py](../Source/perform.py) 搜索 `416` 和 `501`。只改变与新建动作有关的目标和靠近点，保留转身和预备动作。`buttons` 是对照表，部分动作表直接存了屏幕坐标。
- 在 [screen.py](../Source/screen.py) 中将高亮区域 x=399–434 同步移动，再把 [verify.py](../tools/verify.py) 的第 561 帧预期坐标改为新目标。
- 用 `python run.py demo --frames 552,558,561,566,571 --width 1920` 检查。若指尖跟随但肘部伸直，微调身体的水平站位和肘部极向量。

## 4　让笔触与手指共用时间线

[sample/strokes.json](../sample/strokes.json) 只保存 41 笔、804 个数值采样。每条记录有编号、分镜起始时刻和连续的二维点，一个点对应一帧。前缀 `V` 为紫色人物，`B` 为蓝花和手，`Y` 为太阳，`G` 为草地，`R` 为心形。换成自己的线稿时，入门做法是保留编号、时刻和点数，只替换坐标。

```text
画纸逻辑原点 = (378.84, 117.46)
画纸逻辑尺寸 = (842.74, 596.06)
a, b, zoom = page(分镜时刻)
屏幕位置 = (a + (x−378.84) × zoom, b + (y−117.46) × zoom)
```

[sample/prepare.py](../sample/prepare.py) 生成 1248 × 883 的白底终稿 `Canvas.png`、记录首次落笔分镜时刻的单通道 16 位 `StrokeTimes.png`、记录复写旧色的 `Overlaps.npz` 和 `Ink.json`。脚本会重建线宽和抗锯齿。第一笔 `V1` 从 `(624.0791,371.0097)` 出发，分镜 952 对应成片 1012，缩放后约在 `(1061.93,595.13)`。

有采样的帧，手指和画面都使用 `screen_at`。没落笔时，`nibmotion` 在相邻笔段间抬起指尖，走一条短弧线。用户接手后，[director.py](../Source/director.py) 用同一份采样控制鼠标。画布、导航器和图层缩略图取自同一时刻的画。若要改笔数或时长，还要同步修改 `director.py` 的指针区间、`perform.py` 的落笔区间、`finger.py` 的走位、[foley.py](../Source/foley.py) 的触发点和相应测试。

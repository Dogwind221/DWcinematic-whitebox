# 标准化分镜执行及技术检查

新稿的 quality、performance、gestures 与手势峰值图见[轻量预演](lightweight-previs.md)。

## JSON v1 数据合同

单场生成、换摄影及锁定规则见[导演与摄影执行](director-execution.md)。静态资产支持 shape 为 box、cylinder、sphere、shade，材质可选 iron、brass、slate、milkglass、opal。区域灯 color 和 practical_color 为 0–1 线性 RGB。镜头 include_point 为额外检查的世界坐标。

Codex、DSH、Claude Code 均先完成剧本语义解析，将结果转换为相同 UTF-8 JSON。agents/storyboard.py 用标准库校验，agents/blender_execute.py 读取并生成独立 .blend、摄影机、灯光、角色和道具关键帧。世界坐标米、Z 向上、输出帧从 1 开始。每个 shot 的 start/end 都含端点，相邻段严格连续。shot.id 只使用英文字母、数字、下划线或连字符，供文件命名。

| 根字段 | 内容 |
|---|---|
| version | 1 |
| title/script | 原创剧本标题与正文或当前剧本锚点 |
| fps/resolution | 输出帧率、偶数宽高 |
| assets | id、position、size、material（concrete/plaster/wood/metal/floor/glass/paper）、bevel、collision |
| actors | id、position、height、yaw（度，0=+Y）、gray；可选 path/facing/posture/attention/blinks/hands |
| props | id、position、size、material；可选 path、ownership |
| lights | id、position、target、energy、size，区域灯 |
| ambient/render_samples | 世界光强及 Cycles 采样数 |
| shots | id、start、end、subjects、intent、loc、aim、lens、move；可选 focus、checks、key_frames、fstop |

轨迹为 [{ "frame": 1, "position": [0,0,0] }, ...]，按实际输出帧严格递增。facing 为 frame/yaw，posture 为 frame/sit/lean/breath（sit 0–1）。attention 为 [{ "start":1, "end":24, "target":"B", "turn_frames":5 }]，target 可以是角色 ID 或三维点，from 可选。hands 为 {"R":[{"start":10,"end":24,"target":[0,0,1.1],"blend":5,"release":false}]}。ownership 为 [{"start":1,"end":12,"actor":"A","hand":"R"},{"start":13,"end":24,"actor":"B","hand":"L"}]，同一物品在同帧只能有一个持有者。姿势与相机分别解算。所有资产均为独立灰阶几何代理，复杂模型可由制作任务替换。

镜头运镜沿用 [camera-movement-design.md](camera-movement-design.md) 的接口。checks 是面向当前实际剧情的可测条件。例如：

    {"type":"attention","actor":"A","target":"B","frame":15}
    {"type":"hand_contact","actor":"A","hand":"R","other":"B","other_hand":"L","frame":22,"tolerance":0.1,"allow_step":true}
    {"type":"seated","actor":"A","frame":25}
    {"type":"at_position","actor":"A","target":[1,2,0],"frame":20}

## 执行及返工

执行以下命令时将 blender 换成已安装的 Blender 路径。Python 工具要求 Pillow（技术检查时读取真实图像），视频编码需要 FFmpeg。

    python agents/demo_cases.py ./cases
    blender --background --factory-startup --python-exit-code 1 --python agents/blender_execute.py -- ./cases/01_reunion/storyboard.json ./preview --mode stills
    python agents/shot_score.py ./cases/01_reunion/storyboard.json ./preview --revise ./revised.json

可直接使用 agents/run_storyboard.py 自动运行渲染→客观技术检查→修订→复查→完整预演，分版保留证据。例如 python agents/run_storyboard.py storyboard.json ./result --blender Blender路径 --revisions 2。自动选版后仍需真实视频视觉复核。

stills 为首中尾与指定关键帧；both 同时执行完整帧序列；build 输出工程/几何证据。使用真实渲染图做检查时，技术检查以 stills 文件和 evidence.json 为输入。保存初版，再输出修订版到独立目录，复用相同 JSON 合同。

### 技术检查与视觉观察

shot_score.py 沿用旧命令名，输出 technical.json。status 为 pass 或 fail，独立技术检查命令未通过时返回非零退出码。按镜头报告采样头部可见性和边界、声明的动作检查、平均亮度与对比、极端像素比例、相机运动、时长及逐帧几何告警。缺少动作声明时 action_status 为 not_checked。缺少必需的帧、人物证据或图像时停止，不能将旧报告当作本轮通过。

技术阈值只适用于当前预演。暗调、刻意遮挡和快速切镜可能触发提示。逐镜检查剧情因果、目光交接、光线动机与切点，并保留审美判断和分歧。--visual 接收带 shots 的 JSON，每镜填写 id、evidence 和 issues，观察只作附注。--revise 可调整焦距、光照与允许调整的接触关系，修订后须复渲。

完整预演由 Blender 的镜头标记按输出帧切换，导出连续 PNG 后编码：

    ffmpeg -framerate 12 -i ./preview/frames/%04d.png -c:v libx264 -pix_fmt yuv420p ./preview.mp4

将 12 替换为项目 fps。验证媒体帧数、时长、实际播放与 .blend 可重开性。固定回归使用 agents/fixtures 中的五份 JSON。

## 直接编辑与运行

从 [对话分镜](../agents/fixtures/01_reunion.json) 复制一份，修改 script、actors 和 shots。loc 与 aim 各写起止两个三维点。镜头变更后同步调整关键帧、动作区间和检查帧。Python 先用 storyboard.load 解析和校验，调用者要使用它返回的已填充副本。Blender 从同一份 JSON 构建场景。原文到分镜由代理负责。

    python agents/geometry_qa.py storyboard.json
    python agents/run_storyboard.py storyboard.json ./take01 --revisions 2
    blender -b --factory-startup --python-exit-code 1 --python agents/blender_execute.py -- storyboard.json ./scene01 --mode build

run_storyboard 的目标目录须为空。run.json 记录各次试算的 geometry、选中版本及 rework_count。初版不算返工，未采用的重试计入。先比较几何问题数量，再优先选择技术问题更少的版本，持平保留较早版本。相机穿墙会中止烘焙，先检查 geometry.json。

## 预设及检索

根字段 style 可省略或写 auto。指定风格优先，然后按 genre、script 的关键词依次判断，同一字段多项命中按下表顺序。对混合题材、反讽和时序复杂的段落由代理复核。已有镜头 lens、世界 ambient、灯光 size 优先。更换预设时删除想让预设控制的显式值。检索时传入相同的 --style 或 --genre。resolved_style 是解析结果。预设提供摄影参考和缺省参数，具体构图和调度由分镜决定。

| 预设 | 适用场次 | 焦距 mm | 环境强度 | 面光尺寸 m |
|---|---|---:|---:|---:|
| action | 追逐、动作 | 32 | 0.28 | 2.8 |
| ensemble | 多人群戏 | 38 | 0.32 | 4 |
| suspense | 悬疑、隐藏信息 | 48 | 0.10 | 1.5 |
| fanhua | 《繁花》、爱情、重逢 | 58 | 0.18 | 2.2 |
| poetic | 文艺、独处 | 42 | 0.23 | 3.5 |
| dialogue | 对话 | 45 | 0.30 | 3 |
| neutral | 未识别 | 40 | 0.25 | 3 |

## 每帧几何检查

- subjects 列出必须在画内的人。framing_points 默认只看 head，可选 chest、hip、hand_L、hand_R、foot_L、foot_R。safe_margin 是四边各自预留的画幅比例，范围 [0, 0.5)。投影按水平 36 mm 片门。故意的局部特写可改检查点。
- 轴线取双主体或显式 axis 双人 ID，群戏和单人反打都应明确填写同一对。角色名排序不影响方向。跟踪同一对的水平有向侧别，缺少轴线或更换人物将中断比较。axis_reset=true 仅用于已交代空间的跨切换轴，不豁免镜内越轴。
- attention 等转头结束再比眼神与目标，max_angle 默认 20 度。视线指向另一演员时检查静态障碍，剧情允许隔墙时可写 allow_occlusion=true。
- 人物检查头、躯干、膝、手脚等采样点与静态资产之间的线段，另检查演员之间头、胸、髋的近似重合。相机检测相邻采样点的扫掠，camera_radius 默认 0.1 米。collision=false 的资产跳过。按镜头、类别、对象合并连续告警，报告帧段。有告警时独立检查命令返回 1。包围盒及骨架点近似会漏掉局部网格交叉、动态道具和画内遮挡，应复看渲染。
- 固定样例在 agents/fixtures，执行 python agents/regression.py --output ./qa01。快速检查只需标准库，返工数为空。追加 --render --blender blender 在新的输出目录跑静帧技术检查和修订，需 Pillow。regression.json 保留逐例原始区间与选版数据。几何通过仅表示声明的检查没有触发。

## AI 短剧首尾帧和深度图

使用 Blender 5.2，在独立目录对最终选中版本执行，路径中的 v01 按 run.json 的 selected 替换。

    blender -b --factory-startup --python-exit-code 1 --python agents/blender_execute.py -- ./take01/v01/storyboard.json ./video-input --mode conditioning

读取 conditioning/manifest.json，每个镜头 first、last 的 frame、rgb、depth 路径均以清单所在目录为基准。RGB PNG 与同次渲染的 16 位单通道深度 PNG 一一对应。全片统一 depth_range，默认 [0.1, 15] 米。线性 Z 近白远黑，范围外截断，深度米数约为 far − 像素值 × (far − near) / 65535。远景全黑时先调整全片范围并重新导出。按目标视频模型要求适配位深、极性和尺寸，首尾图无法代替逐帧深度序列。

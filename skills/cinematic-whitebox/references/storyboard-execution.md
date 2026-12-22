# 标准化分镜执行及评分

## JSON v1 数据合同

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

执行以下命令时将 blender 换成已安装的 Blender 路径。Python 工具要求 Pillow（评分时读取真实图像），视频编码需要 FFmpeg。

    python agents/demo_cases.py ./cases
    blender --background --factory-startup --python-exit-code 1 --python agents/blender_execute.py -- ./cases/01_reunion/storyboard.json ./preview --mode stills
    python agents/shot_score.py ./cases/01_reunion/storyboard.json ./preview --revise ./revised.json

可直接使用 agents/run_storyboard.py 自动运行渲染→客观评分→修订→复查→完整预演，分版保留证据。例如 python agents/run_storyboard.py storyboard.json ./result --blender Blender路径 --revisions 2。自动选版后仍需真实视频视觉复核。

stills 为首中尾与指定关键帧；both 同时执行完整帧序列；build 输出工程/几何证据。使用真实渲染图做检查时，评分以 stills 文件和 evidence.json 为输入。保存初版，再输出修订版到独立目录，复用相同 JSON 合同。

| 评分维度 | 权重 | 数值测量及视觉复查 |
|---|---:|---|
| 剧情表达 | 25% | 可见主体与剧本关键动作；判断信息是否清晰且按正确时点交付 |
| 构图与空间层次 | 20% | 主体投影边界、遮挡、空间锚点；复核画面平衡和深度 |
| 人物表演与调度 | 20% | 视线目标和实际视线角差、已声明动作检查；复核眼神、身体、动作阶段和关系 |
| 光影表现 | 15% | 图像亮度、对比、极端像素；复核主体分离和动机光源 |
| 运镜质量 | 10% | camera_motion 路径、效果、碰撞；复核运动目的和平滑 |
| 剪辑节奏 | 10% | 片段长度、切点；播放确认节拍、连续性及信息时序 |

shot_score.py 返回逐镜分项、加权分数、证据覆盖及具体问题。缺少动作验收条件时该项自动分数为 null，覆盖率相应下降。自动分数是客观代理，人物表演质量、观众理解与节奏需要 Agent 实际查看图像及视频。Agent 按同六维提供视觉评价 JSON（每镜 id、scores 六项 0–100、evidence、issues），通过 --visual 合并，数值和视觉评分等权融合；两类证据都保留。基于问题修改镜头焦距、机位、区域灯、演员姿态及路径，保持场次剧情及动作连续性。--revise 可执行焦距扩展、光影曝光调整、手部目标修正及允许的接触靠近；其他问题由 Agent 修改对应 JSON。每次都需重新渲染、重新评分；保留最符合剧本的一版。避免无穷优化：已达验收约定则结束；无改善就恢复更合适版本或报告限制。

完整预演由 Blender 的镜头标记按输出帧切换，导出连续 PNG 后编码：

    ffmpeg -framerate 12 -i ./preview/frames/%04d.png -c:v libx264 -pix_fmt yuv420p ./preview.mp4

将 12 替换为项目 fps。验证媒体帧数、时长、实际播放与 .blend 可重开性。使用 agents/demo_cases.py 生成的五个原创场景作为回归素材。

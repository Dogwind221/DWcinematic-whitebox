# 轻量试拍、表演、接戏与 AI 素材交付

按任务挑步骤。只有剧本和分镜需求时跳过渲染。制作预演先锁定叙事、人物和动作，再选机位。主要成本留给身体表演、摄影运动、构图、动作节奏和切点连续性。大贴图、数字人皮肤和高密度服装网格交给后续视觉制作。每项额外细节都应有可说明的叙事或遮挡用途。

## 1. 单场表演

沿用[单场导演合同](director-execution.md)和[轻量预演](lightweight-previs.md)。在 brief 的 beats 数组中加入下列形式的条目。先用原文确认动作，再给出设计推断。无需手势时省略 gesture。

```json
{
  "source":"苏宁抬手示意停下，何澈绷紧肩膀。",
  "actor":"苏宁",
  "action":"hold",
  "gesture":"stop",
  "listener":"何澈",
  "reaction":"tense",
  "amount":0.85,
  "framing":"group",
  "seconds":1.8
}
```

reaction 可选 hesitate 迟疑、listen 倾听、tense 绷紧、release 放松、nod 点头、guard 警觉。listener 默认为 actor。amount 范围大于 0 且不超过 1.5。起止回到基础姿态，动作中间分别改变眉部、呼吸、头部俯仰、肩高、身体前倾和重心。原有手部接触目标继续优先。头部注视与肩部意图冲突时先调弱反应，再查视线。纯文本仅按有限字面线索匹配。多人、否定、隐喻和刻意压抑的动作应写 brief。手指表演与复杂接触仍需专门设计。

## 2. 候选取景

以下命令在技能根目录运行。Python 需 Pillow，试拍需可执行的 Blender，打包视频需 FFmpeg。输出目录请保持独立。

    python agents/director.py scene.txt take --brief brief.json
    python agents/audition.py take/storyboard.json selected --limit 3

每镜最多 9 种候选，包括原稿、左右偏角、侧拍、高低、近远。用投影、视线留白、画内尺度、主体间距、相邻机位相似度和手脸分离筛选。剔除发现越轴、障碍物遮挡、出画、相机碰撞或对焦失效的方案。可行时保留原稿以便对照。对候选逐帧做几何检查，遇到不合格的机位提前淘汰。每镜最多入围 3 个机位，每个机位试渲首尾、动作检查点和代表帧。射线可见性与画面亮度、对比度辅助排序。结果仅为技术建议，保留入选的动机与取舍理由。Agent 需要读 trials 中的画面，比较人物关系和情绪。没有调用远程视觉模型自动评判。

- --geometry-only 跳过试渲。--limit 1 到 3 用来控成本。--pick R03=original 可指定入围且可见的机位，使用新目录。--blender 可以指定程序路径。
- camera、motion 锁定或已有 move 求解器轨迹时仅保留原稿。lens 锁定保持焦距。灯光、演员、时长、对焦和轴向不随候选重写。
- 查看 audition.json 中每镜的 rejected、feasible、shortlist 和 choice。若几何检查有告警，先修原稿或换选再交付。最终仅对 selected/storyboard.json 渲染完整预演。原始 direction.json 记录初稿，选片后的镜头参数以新分镜为准。

## 3. 多场接戏

长剧本拆场，角色、道具和地点跨场使用相同 ID。先确定第一场定稿，为后场准备独立分镜。project.json 使用相对清单的路径。

```json
{"scenes":[
  {"plan":"selected/storyboard.json"},
  {"plan":"next/storyboard.json","transition":"carry"},
  {"plan":"later/storyboard.json","transition":"cut","reason":"次日换地点"}
]}
```

    python agents/continuity.py project.json checked

默认 match 比较状态。carry 显式承接同一地点的连续时刻，复用角色外观、呼吸时间、静态站位、基础朝向、未指定的坐姿和视线、缺失的道具及其持有人、同布局未锁灯光和缺失的 set_state。显式走位、已有持物动画和灯光锁定优先。carry 需要相同的世界坐标，输出到新分镜。原有机位、动作检查点及焦点不会自动重算，若改动站位需复查构图和景深。cut 仅在明确的时空变化并写出原因时使用，仍核对角色身份。主动换轴在镜头中声明 axis_reset。

continuity.json 含切点两侧的实际姿态、视线、屏幕运动方向、轴向、手部、持物及变化记录。对跳位、跨手、视线翻转、姿态变化、静态资产或灯光差异等给出 review，并返回非零。阈值只能提示复查。正常递物、角色进出、快速移动也可能触发。可用分镜根字段 set_state 记录门窗等状态，状态比对不会驱动门窗网格。跨场不自动续接未完成的复杂动作。场次之间的时间省略和表演逻辑由 Agent 复核。

## 4. 按镜交付

每场分别执行。下面用选定分镜演示。如已承接上一场，改用 checked/scene_002/storyboard.json。只需试拍时不执行以下命令。

    blender -b --factory-startup --python-exit-code 1 --python agents/blender_execute.py -- selected/storyboard.json render --mode both
    python agents/shot_score.py selected/storyboard.json render
    python agents/video_package.py selected/storyboard.json render delivery --level standard

只在需要遮罩和深度时执行额外通道。每个角色使用独立物体索引，遮罩只包含实际可见区域，完全出画或遮挡时允许全黑。

    blender -b --factory-startup --python-exit-code 1 --python agents/blender_execute.py -- selected/storyboard.json channels --mode controls
    python agents/video_package.py selected/storyboard.json render controlled --level control --controls channels/conditioning

| 档位 | 逐镜交付内容 |
|---|---|
| minimal | MP4、中文及英文提示词、清单 |
| standard | 再加首尾、中点和动作峰值图，相同帧合并 |
| control | 再加逐帧关节 JSON、关键帧骨架图、首尾与动作峰值的深度和各演员遮罩 |
| full | 再加逐帧相机参数、原始表演轨迹、切点记录、整场分镜 |

输出目录和同名 ZIP 同时保留。保留清单里的原始帧号。pose.json 以左上为原点，像素坐标和相机纵深单位米，包含被遮挡关节，镜后为空。骨架是自定义关节拓扑，非特定模型协议。全档的 performance.json 含全场角色轨迹，按清单起止帧截取。提示词受动作词表限制，英文为画面指令，不能用作台词翻译。brief 每拍可用 prompt_zh、prompt_en 指定完整文本。交付前核对镜头运动、人物左右、顺序和下游格式要求。使用同一版分镜与新输出目录，防止混入旧帧。

## 5. 表演节奏与切镜

新文本默认启用 auto。先确定观众要读懂的动作，再安排运镜和切点。动作戏可用 tight 缩短等待，重逢或沉默可用 linger 多停片刻。off 保留旧版整镜插值。已有分镜保持原时间，不通过命令行重新定时。

    python agents/director.py examples/audition/street.txt take-auto --rhythm auto
    python agents/director.py examples/audition/street.txt take-tight --rhythm tight
    python agents/director.py examples/audition/street.txt take-held --rhythm linger

在 brief 顶层设置 rhythm，命令行可以覆盖整场默认值，单拍 rhythm 优先。以下条目可替换双人示例第三拍。

```json
{
  "source":"苏宁抬手示意停下，何澈绷紧肩膀。",
  "actor":"苏宁", "action":"hold", "gesture":"stop",
  "listener":"何澈", "reaction":"tense",
  "listener_lag":0.13, "tail":0.27, "camera_timing":"follow"
}
```

- seconds 锁定镜长。未指定时，根据动作准备、反应、恢复和留白决定镜长。delay 指从本镜开始到转移视线的秒数，需有 target。listener_lag 是另一人开始反应前的秒数，从手势到位、视线开始转移或本镜起点依次择一计算。tail 是动作结束至切点的留白秒数。数值按帧率取整，冲突时先调整锁定时长。off 下不要填新增时间参数。
- camera_timing 可选 follow 随动作启动和停稳、still 固定、continuous 全镜运动。跟随只调整既有轨迹的时间，静态风格可保持不动。焦点独立追踪。改用自定义 move 时移除本镜 timing 并复查演员关键帧。
- timing.json 采用场内从 1 起算的帧号。move_start 与 move_end 是运镜窗口，cues 标出视线、手势及身体反应，settle 为动作收束帧，cut_after 为切出前最后一帧。素材包清单保留场内帧号，生成的提示词使用镜内相对秒数。自写提示词优先。
- 重点比较动作启动前、手势到位、听者反应和切出前后。确认动作留白内呼吸仍然自然。若视线转移过快，试着增加 seconds 或减少 tail。规则只处理单拍主要动作与一个反应，无法从音频判断对白气口。复杂潜台词和多人抢话需手工拆拍。修改原始 brief 再生成，避免只改时间表导致表演轨迹错位。

## 6. 从原文到机位

在仓库根目录运行对照。使用已安装的技能时，将输入路径替换为自己的剧本。

    python agents/director.py examples/direction/street.txt on
    python agents/director.py examples/direction/street.txt off --no-methods
    python agents/audition.py on/storyboard.json selected --limit 2

对照时先比较 on 和 off 的同帧草案，演员、场景与时间应一致。再看 selected 的整场选镜，区分摄影方法和选镜带来的差别。每次用独立输出目录。

**读剧本**。direction.json 记录原文范围、台词 dialogue、去掉对白后的舞台描述 observed、前后拍关系 depends_on 和待复核项 review。interpretation 是推断。检查原文里的主体、指代、否定、回忆和剧本未交代的动作。嵌套引号、抢话、代词、多重同时动作和三人以上场面需要人工拆拍。uncovered 只检查文本覆盖。语义正确性需逐拍核对。

**动作约束**。明示停顿可用 pause 秒数，计入 seconds 总长。hold_from 填上一镜发起手势的角色名，下一镜回应时沿用同一手部轨迹。优先直接检查手势峰值到回应启动之间的帧数。短句中明确“马上”时，自动分拍可以把切点移到举手到位的帧。手已举起却无前镜时须核对 review。双人站定握手可填 handshake 为对方名字，hand 与 other_hand 默认 R。保留两人同框，检查接触起止帧。不可达时调整站位。简化手掌按中心间距验证，手指没有抓握模拟。

**摄影来源**。启用时用本地检索结果和场景条件共同选择方法。method 保存文档、理由与预演参数，数值由本技能设计。来源含时间码时供复核。未触发的候选只作阅读参考。以下为当前可执行的十一组方法。

| 条件 | 参考 | 实际调整 |
|---|---|---|
| 双方辨认 | [南海十三郎](asymmetric-recognition-and-return.md) | 加宽取景，减小推进幅度 |
| 同框反应 | [枪火](ensemble-depth-and-held-reactions.md) | 收小光圈，反应峰值将焦点交给听者，显式焦点优先 |
| 迟疑与停顿 | [一代宗师](grandmaster-action-memory.md) | 保留视线空间，减缓推进 |
| 独处与环境尺度 | [骆驼祥子](camel-livelihood-care-night-space-and-isolation.md) | 拉开机距，减弱轴向运动 |
| 多人权力关系 | [茶馆](power-geometry-in-ensemble-conflict.md) | 保留群像和可比空间 |
| 繁花近景 | [繁花](fanhua-case.md) | 偏轴取景并调整光圈 |
| 递物 | [交接](witnessed-handoff-and-first-duty.md) | 收紧构图，换手时稳住机位 |
| 搀扶 | [照料](return-to-dust-labor-care.md) | 保留肩臂与支撑点 |
| 拥抱 | [亲密距离](journey-axis-and-intimate-distance.md) | 沿原轴小幅移动，保留肩线 |
| 打断 | [群戏](single-location-ensemble-blocking.md) | 同框保留被打断者，回应时换焦 |
| 告别 | [离场](departure-reaction-and-residual-space.md) | 放宽画面，保留空位 |

**选镜与复查**。audition.json 的 evaluated_frames 表示每个入围机位检查的帧数。trial_frames 为实际试拍计划，geometry-only 跳过渲染。比较可行组合的构图偏差、相邻镜头相似度和视线空间，剔除抽样中发生遮挡的机位。短片也要看连剪，检查手势延续、反应时差、换焦是否抢戏。最终相机参数以 selected/storyboard.json 为准。

## 无声表演

多人场景遇到“她点头”时先核对 review。可在 brief 填入 `{"cast":["林乔","许安"],"pronouns":{"她":"许安"}}`。同一代词变更对象时分拍写 actor。引语里的动作不执行。台词与紧接的身体反应不一致时只标出可能的落差。抢话用 interrupt 指定被打断者，连续插话默认接上一拍，重叠或非相邻对白应人工指定。

两人站定后可单独写一拍 `{"source":"林乔把信封递给许安。","actor":"林乔","interaction":"handoff","partner":"许安","object":"信封"}`。也可用 support 或 embrace 并去掉 object。每场使用一种接触布局，递物限一次，自动识别信封、卡片、小盒、文件夹。核对 touch 至 withdraw 的手部目标误差和 transfer 前后物件归属。手指为简化姿态，不模拟独立指节受力。拥抱与搀扶可能遮挡手掌，另看肩肘轮廓与身体穿插。技术检查不能代替盲评与模型验证。

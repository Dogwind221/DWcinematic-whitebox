---
name: cinematic-whitebox
description: 读取不同题材剧本，默认以《繁花》摄影为主，并按叙事需要选择其他导演的代表镜头手法，拆场、推导资产、设计分镜并制作 Blender 白模预演。按剧情语义转译风、重逢等意境为可播放的调度与镜头。用于剧本生成白模、导演风格分镜与镜头感优化，无需预先提供资产清单。摄影方法来自参考研习并独立实现。
---

# 有镜头感的白模预演

目标：让观众从实际渲染中看懂主体、人物关系、动作因果与情绪变化。以镜头画面决定建模优先级。灰阶预演保留可信尺度、接触关系、轮廓和光影，不将简化角色称为最终写实成品。

## 输入与依据

剧本是主要输入；资产清单、分镜、参考视频和已有工程均为可选。先完成下方“通读与结构化”，再设计镜头。已有视频分析足够时直接复用；需要新拉片时使用可用的视频分析工具或 video-deconstruct 技能，保留时间码、抽帧和证据。区分剧本明示事实、视频可观察事实、讲解者观点和本项目设计推断。资料缺失时说明，不虚构已观看或用户已验收。

本技能适用于不同题材，不预设时代、场景、人物数量或片长。默认以《繁花》摄影风格为主，读取 [references/fanhua-case.md](references/fanhua-case.md) 提取框景、人物关系、中长焦近景、侧上方塑形、反射层次与情绪停留；同时读取 [references/motivated-camera.md](references/motivated-camera.md)，补充动作驱动运镜和可衔接的动作覆盖。风格服务新剧本，不搬入参考案例的场景编号、道具或剧情。用户明确指定其他风格时以新要求为准。

## 按节拍检索镜头知识

通读剧本并拆分为叙事节拍后，先确认实际情绪、人物关系起止、空间约束、叙事速度和信息变化。运行技能根目录下的本地检索器，按需要填写明确维度，用候选定位参考文件。

    python agents/shot_search.py --query "雨夜重逢" --emotion "克制" --relationship "重逢" --space "雨夜" --rhythm "停留" --limit 5

支持输入 UTF-8 JSON（--input 文件），字段为 query、emotion、relationship、space、rhythm、narrative、limit；全部可选。每次从现有 references Markdown 建索引。输出包括默认《繁花》参考、匹配维度、排序、证据摘录、已有时间码和未覆盖维度。显式维度优先于自然语言自动判别；先处理否定、比喻、回忆等语义，避免把虚构或未发生的事实作为环境/关系触发。检索结果是候选，阅读命中文件的完整适用条件与证据边界后，选择互补的一至三条方法转译为当前场次的调度、景别、机位、节奏和验收条件。保留剧本事实；无有效匹配时使用默认摄影和剧情覆盖。检索的分数仅表示相关度，并非艺术质量或观测置信度。

## 默认摄影风格：《繁花》为主，动作运镜为辅

默认摄影方案还需读取 [references/fanhua-dongkente.md](references/fanhua-dongkente.md)：把前景碎片切镜、回头揭示、侧向留白、稳定构图下的抽帧、镜面虚实、局部光影与剧情触发音乐转成动作和时间轴设计。它补充原有《繁花》案例，具体手法按节拍选用。

摄影风格来源：对《繁花》摄影艺术的研习，但独立实现。构图、光影与运镜方法由本项目自行归纳并重新实现，不复制该剧素材，与该剧制作方无关。风格只服务当前剧本，不搬入参考案例的场景、道具或剧情。

- 人物与关系优先：以中景、近景和有意的细节插入建立情绪；需要交代地理或动作时保留可读的宽景，避免长焦造成空间不明。
- 用具有场景依据的前景、框架、明暗和适度虚化组织层次；把视线与人物距离变化转成构图变化，不将装饰遮挡铺满所有画面。
- 侧上方主光与受控暗部塑形，动机光、反射和背景亮点参与层次。默认灰阶白模用明度、粗糙度和轮廓承载风格；只有用户要求彩色预演或写实阶段时，才进一步设计冷暖与饱和度关系。
- 给审视、犹豫、目送和关系转折留下时间，选择性使用缓推、缓拉与慢动作。关键操作和动作结果必须能看清，快节奏剧情不强行拖慢。
- 新视频的移动、跟随和动作切点用于增强局部段落。快速运动、甩镜和速度变化只在动作或情绪需要时采用，不能冲散整片的主体风格。
- 分镜表增加“风格落点”：本镜头采用什么《繁花》摄影原则、为何适合这个节拍；需要偏离时写明动作可读性或叙事原因。无需每镜同时使用所有手法。
- 对适用镜头补记回头/前景揭示锚点、留白用途、反射观看路径、抽帧与拖影的独立设置、音乐触发与起落帧。无配乐时交付提示标记，不能宣称已完成音画效果；碎片式切镜也必须通过剧情覆盖与连续性检查。

实际操作 Blender 前读取可用的 blender-mcp 技能，先检查当前场景、对象、相机、帧率和输出设置，再做局部修改，保留已有版本。遵循项目 AGENTS.md。建筑建模前查找真实结构与材质参考，按资产逐个创建并分批渲染复查。白模阶段按用户指定的灰阶用途执行，后续写实阶段再落实统一色调、年份磨损和合理局部破损。

## 通读与结构化

接受粘贴文本、本地文档或可访问链接。按格式使用可用的文件读取能力；扫描稿需 OCR 并标记不确定字句。读取完整正文，核对章节/页数覆盖；长剧本分块提取，维护统一人物、地点、道具和事件索引，最终跨块复核。未读到的部分不得用猜测补齐。无法读取时请求可访问的正文，而非宣称已吸收。

1. 识别输入是梗概、文学剧本、对白稿、广告脚本还是已有分镜。保留原场次、行号或段落锚点，以便追溯。已有分镜和机位约束优先遵守，发现不可拍或相互矛盾处明确指出。
2. 提取故事目标、题材、时代、现实规则、叙事视角、人物目标与关系变化。拆出场景和叙事节拍：一个节拍是行动、知识或情绪发生变化的最小单元，不等同于一句对白或一个镜头。
3. 每个节拍记录起始状态、触发、动作/对白、结果、观众此刻知道与尚不知道的信息、情绪变化。闪回、梦境、平行叙事分别标记故事时序和播放顺序，避免“整理”掉悬念。
4. 从剧本推导资产清单：角色代理、场景、关键道具、动作接触点、活动机构及镜头可见的背景。标明明示/推断、首次使用镜头、复用关系和优先级。重复出现的同一对象保持稳定 ID。
5. 内心独白、气味和抽象情绪不能直接建模。提出可观察的表演停顿、站位、视线、环境反应或声音提示作为视觉转译，并标明为设计补充；不擅自新增剧情、台词、角色或结局。对白镜头时长需容纳说话与反应；无声画面检查动作逻辑，不能要求纯画面替代全部对白信息。
6. 缺少非关键参数时采用明确的工作假设继续，不要求用户先补齐专业分镜。画幅、时长采用用户要求；未给定时记录拟定值。只在缺失会改变核心剧情或产生不可兼容结果时集中澄清。指定时长无法容纳内容时给出保留剧情与压缩改编的差异，不静默删戏。

保存紧凑的“剧本理解与覆盖表”：源段落 → 场景/节拍 → 必须呈现的信息 → 镜头 ID → 资产 ID → 假设或待确认。每个关键节拍必须有对应镜头；合并与省略需有依据。所谓“吸收”指本项目可追溯的解析，不自动改写技能或长期记忆。

## 从剧情到镜头

### 按剧情意境选择镜头

剧本含风、重逢、回眸、告别、等待等意境，或人物行动呈现类似关系变化时，读取 [references/mood-routing.md](references/mood-routing.md)。先标明实景、比喻、引用、否定或回忆/梦境，再根据人物目标和关系变化选择一个主意境，必要时增加一个环境辅助。不能只按词命中：风头不生成风，未能重逢不安排见面，重逢也不默认和解。

把选择落实为“剧本锚点 → 语义分支 → 可见状态变化 → 角色/环境/相机关键帧 → 验收条件”，沿用《繁花》主摄影逻辑。风需要可见受风对象与反应，重逢需要谁先认出、是否回应及距离结果；只有静态构图依据时，相机轨迹标为本片设计推导。按需检索 [references/mood-source-index.md](references/mood-source-index.md) 中 124 条逐集抽样记录，不将抽帧覆盖说成全片逐镜精读，也不把参考人物与剧情搬入新剧本。

剧本涉及故地重访、似曾相识或克制告别时，可读取 [references/last-letter-encounter.md](references/last-letter-encounter.md)：以进入旧地、视线发现、反应停留和环境距离组织段落，不将参考片段擅自解释为回忆或重逢，也不改变《繁花》默认方向。

群像生活场景需要相继介绍人物、对照关系或将镜头交给下一主体时，可读取 [references/kung-fu-ensemble.md](references/kung-fu-ensemble.md)：用共同路线上的不同回应、动作驱动的注意力交接和有时机的群演穿行组织节拍，反转与夸张仅在剧本支持时采用。

剧本出现三方谈判、真假身份、道具流转或群体响应时，读取 [references/let-bullets-fly.md](references/let-bullets-fly.md)：按人物知情范围安排反应与揭示，用站位和人群状态呈现关系变化；四个分 P 的拉片与花絮分开取证，不把隐喻解释当作剧情事实。

涉及陌生场所进入、偷听躲藏、限时行动汇合，或同一环境变化造成不同后果时，读取 [references/parasite-space.md](references/parasite-space.md)：先确定空间权限、角色视线与观众知情，再反推遮挡、通道和机位；气味等不可见刺激转译为反应链，保持《繁花》主摄影方向。

涉及自我排练、身份逐步改变、同地重返的身体对照，或想象与屏幕视角时，读取 [references/joker-subjective-body.md](references/joker-subjective-body.md)：用姿态、步态和停顿组织变化，分清现场、想象与媒介中的形象；镜面与屏幕需有一致的空间和时间关系，保持《繁花》默认方向。

涉及长期搭档的亲疏变化、角色被替代、跨年成长、舞台与观众互动或旧物归还时，读取 [references/farewell-concubine-relations.md](references/farewell-concubine-relations.md)：通过重复空间中的分组变化、反应、时间匹配和物件交接组织关系，不把光色或镜形固定对应人物命运。

涉及欲言又止、离开后流露情绪、画外行动延后揭示、反复尝试或机会落空时，读取 [references/king-of-comedy-reveal.md](references/king-of-comedy-reveal.md)：分别记录真实行动与观众知情，通过可行的画外路径、克制反应、物件信息和日常变化组织节拍，不为模仿喜剧添加无关笑料。

涉及小动作暴露风险、多人限时协作、计划失效、主观记忆或团队关系改变时，读取 [references/bad-genius-tension.md](references/bad-genius-tension.md)：结合《天才枪手》上中下篇，以道具、信息接力、现实/演练/主观时间层和选择动作组织节拍；声音设计与已验证画面分开记录。

涉及以动作试探关系、围绕小物件交锋、等待转为行动、移动环境限制动作、旧物留存或克制告别时，读取 [references/grandmaster-action-memory.md](references/grandmaster-action-memory.md)：结合《一代宗师》上中下篇，把局部动作接回空间关系，追踪物件与环境状态，保留反应、主观时间层和开放问题；不同剪辑版本分别记录，《繁花》仍为默认摄影方向。

110 项长电影拉片研习已完整纳入本技能。按 [references/film-study-routing.md](references/film-study-routing.md) 的剧情需求选参考，来源和覆盖见 [references/film-study-source-index.md](references/film-study-source-index.md)。以当前节拍的信息、动作和关系问题为准，只读匹配条目；分篇的实际覆盖与限制见对应参考，不把电影名当作风格模板。 新剧本确有受限儿童视点、进入陌生社区、在人群中找人、初识关系推进、重访地点或回忆/转述时，可读取 [references/old-beijing-child-viewpoint-place-memory.md](references/old-beijing-child-viewpoint-place-memory.md)。 新剧本若有生计工具、居住/工作混合空间、照料、遮挡、夜间相遇、大空间孤立或重复地点状态变化，可读取 [references/camel-livelihood-care-night-space-and-isolation.md](references/camel-livelihood-care-night-space-and-isolation.md)。 新剧本有群体公开场景、冲突见证、公开转入私人空间、重复家庭空间、劳动分工冲突或物件状态变化时，可读取 [references/camel-ensemble-conflict-ceremony-domestic-space.md](references/camel-ensemble-conflict-ceremony-domestic-space.md)。 新剧本出现亲密互动、公共劳动、夜间力量差、季节跳转、照料或动机光源时，再读 [references/camel-intimate-ensemble-season-and-night-space.md](references/camel-intimate-ensemble-season-and-night-space.md)。

- 离场、告别后的反应与残留空间：[references/departure-reaction-and-residual-space.md](references/departure-reaction-and-residual-space.md)

- 三人谈话的听者切换与空场尾声：[references/three-person-address-and-empty-room-coda.md](references/three-person-address-and-empty-room-coda.md)

- 长途移动与人物关系距离：[references/journey-axis-and-intimate-distance.md](references/journey-axis-and-intimate-distance.md)

### 按剧本选择导演手法

读取 [references/director-routing.md](references/director-routing.md) 的选用表。默认仍以《繁花》组织人物关系与情绪；当剧本的叙事目标明显更适合其他导演手法时，可主动在该段落采用，并说明理由。用户明确指定全片风格时优先遵守。

先确定节拍要解决的问题：控制/压迫、发现/惊奇、空间沉浸、权力关系、眩晕/认知突变、多线汇合等；再检查候选手法是否能增加可见信息、是否有必要场景和表演条件、是否与相邻镜头兼容。不能只按“科幻=某导演、对称=某导演”自动分配。

一个段落以一种摄影逻辑为主，只增加有明确作用的辅助手法。需要全片切换主风格时，在摄影方案中明确；不要每个镜头换一种招牌动作。将“风格落点”扩展为：叙事需求 → 导演/手法 → 选择依据 → 相机/调度实现 → 与前后镜头衔接 → 失败条件。未采用的手法无需逐条解释。

导演风格不能只写进提示词：需在相机位置、镜头轨迹、角色动作、布景尺度或剪辑时间轴中落地。先做代表性片段的中性版本与风格版本对照，依据剧情可读性、情绪和空间判断取舍，避免为了风格牺牲信息。只有实际渲染并播放检查后才报告效果通过。此视频仅提供代表性手法，不代表任何导演的全部风格或不可变规则。

设计前读取 [references/story-to-camera.md](references/story-to-camera.md)，按叙事需要选手法。先形成简短摄影方案：观众立场、空间表现、摄影距离、运动密度、光影对比和节奏弧线。选一个有代表性的高要求片段做预览，确认构图、动作和光影方法可行后推广到其余场景；无需为每步额外等待用户批准。

设计与复检时读取 [references/cinematography-intent.md](references/cinematography-intent.md)：分别明确机位、构图、运动，以剧情语境判断意义；关键镜头检查视线留白与头顶空间，必要时比较合理替代机位或固定镜头。将观众体验、选择依据和实际画面证据记入现有分镜/QA 表，不能将摄影术语直接等同于某种情绪。

构图需要进一步优化时读取 [references/composition-hierarchy.md](references/composition-hierarchy.md)：区分视觉兴趣点与光学焦点，检查视觉重心、画内框架和空间层次；拉焦按信息交接设计，灰阶明暗可采用亮主体或暗轮廓。复用已有分镜和 QA 记录，不强制每镜套用全部构图方法。

当剧本涉及重复中的异动、繁密环境、横竖画幅调整或移动中的信息揭示时，读取 [references/composition-elements.md](references/composition-elements.md)：将纹理密度、图案例外和构图状态变化转成调度与灰阶检查，保持《繁花》为默认风格。

需要扩展转场、空镜、身体细节、光线维度、画幅或主观/正反打设计时，按需读取 [references/film-aesthetics-series.md](references/film-aesthetics-series.md)。该参考覆盖“电影美学”合集 14 集；以剧情信息决定选用，明确转场两端、意象状态和有效画面，分类标签不作为固定情绪公式。

先为每个镜头写清一句话：观众在这一刻应看见什么，以及为什么要看。再建立分镜表：

| 字段 | 必须明确的内容 |
|---|---|
| 标识与时序 | 段落、镜头 ID、时长、输出起止帧、切点 |
| 叙事 | 信息重点、情绪、动作起点/转折/结果；适用时记录意境语义分支与剧本锚点 |
| 调度 | 主体、视线、行动轴、接触对象、屏幕运动方向 |
| 摄影 | 景别、画幅、传感器尺寸与 fit、焦距、机位高度、目标、焦点、光圈 |
| 空间 | 前景/主体/背景各自作用、框景边界、预留合成或字幕区 |
| 光影 | 光源动机、主光方向、轮廓分离、背景明度 |
| 时间 | 运镜目的、速度变化、场景帧到输出帧的映射；运镜须落到显式 `move` 字段（类型/位移/缓动/取景跟踪），不用坐标差暗示 |
| 验收 | 关键可读信息、可能遮挡/穿插的位置、对应预览图 |

不强制每段固定镜头数。按信息递进安排环境交代、关系、动作细节与结果；避免同一动作反复覆盖。对白、递物、对峙保持行动轴和视线连续，跨轴需有可理解的过渡。

将分镜落实为可执行预演：角色站位及视线目标、动作关键姿势、道具接触与交接、相机路径和切换标记、灯光与时间轴。角色代理的细节以该镜头的可读需求决定；表情承担关键信息时不能只给无朝向的球形头。输出要让动作和机位可播放、可编辑，不能用静态模型加无关环绕漫游代替剧本。

## 镜头驱动的资产与相机

1. 先确定画幅与基本人物尺度，用必要的地面、主体代理和相机验证构图；随后逐个完成对镜头有贡献的资产。不要一次性生成全区域再寻找可拍角度。
2. 用门柱、窗框、车门、桥栏或茶具建立前后关系。遮挡必须有场景依据，并保留脸、手、递物和动作转折的可读性；不要求每个镜头都加前景。
3. 三分法用于分配注意力；对称可强调对峙或仪式；框景可表达联系或隔阂；旁观机位可营造距离。选择服务当前关系的手法，不将居中构图一律视为错误。
4. 焦距与相机距离共同设计。透视压缩源于观察距离；焦距用于匹配取景，不能把单纯增大焦距等同于改变透视。记录传感器、fit 与画幅，不盲搬案例毫米数。避免无意的贴脸广角畸变；有叙事目的时允许广角。
5. 焦点落在当前信息主体。浅景深不能模糊交接中的手和物件；必要时收光圈、调整站位或做有动机的拉焦。必须在实际渲染器中检查景深，不能仅凭保存了相机参数宣称生效。
6. 运镜用于跟随、揭示、靠近或疏离。静止镜头同样有效。推拉、横移、跟拍须检查完整路径的遮挡、穿墙、主体出框和视线漂移。
7. 运镜写入显式 move 字段（类型/位移/缓动/取景跟踪），逐帧解算路径及焦距，分镜元数据记录声明、解算结果与自检。主体投影大小近似由焦距与光轴深度决定，framing 改变瞄准方向；实际跟拍使用目标路径，滑动变焦使用逐帧焦距补偿。低于 0.06 m 的位置变化按静态阈值判断，同时检查焦距、朝向和焦点是否有效变化。

设计运镜路径时读取 [references/camera-movement-design.md](references/camera-movement-design.md)：按剧情触发选择运动，分开控制位置、朝向、滚转、焦距和焦点；记录起停与结束构图，检查复合运动及有动机的稳定/不稳定视角对照。

## 逐帧解算与 Blender 相机关键帧

在分镜中声明 move，并调用 agents/camera_motion.py 的 camera_state_at(sub, frame) 或 bake_camera(camera, sub) 生成逐帧位置、注视点、焦距和可选焦点距离。resolve_move 与 aim_endpoints 提供旧格式端点；环绕、跟拍、复合和滑动变焦必须逐帧解算，端点直线插值无法还原轨迹。verify_motion 检查路径长度、实际主体的投影放大（焦距/光轴深度）、取景位移、主体点是否在有效画幅及声明的障碍物碰撞。传入真实 subject 或 subject_path，设置与相机画幅匹配的 sensor_size，给出当前镜头相关障碍物的世界坐标 AABB。碰撞状态 not_checked 表示缺少场景障碍数据；相机中心的保守包围盒检测只覆盖声明的障碍物，画面遮挡、完整人体入框、动画障碍及最终视觉效果仍需按工程预览核对。详见 [references/camera-movement-design.md](references/camera-movement-design.md)。

## 灰阶光影与动作节奏

- 可从侧上方主光开始塑造面部体积，依据灯笼、门缝、车灯、月光、炭火等布置动机光。只有渲染中出现相应面部明暗特征时才称为伦勃朗光，灯的角度本身不构成证明。
- 保留主体与背景的灰阶分离，夜景检查远山/天空、黑发/背景是否粘连。轮廓光和补光按需要加入，避免均匀照亮所有物体。
- 反射用于引导视线和增强空间；限制湿地和水面的亮斑，避免争抢焦点。灰阶预演不能宣称已实现原片的彩色氛围或肤质。
- 慢动作用于关键动作或情绪延续；抽帧用于有意的不连续节奏。用明确时间映射实现并核对总时长，不能把降低输出帧率直接称为升格。避免对动作、物理和相机使用不一致的时间映射。
- 连续镜头的相机位置、旋转、焦距、焦点和速度在连接处都需检查；剪辑切换则检查方向、动作阶段和视觉落点。音乐未确定时先保证无声观看仍可理解动作。

## 人物表演、标准分镜与闭环评分

当执行完整白模制作时，先依据 [人物表演与调度](references/performance-and-blocking.md) 拆分人物注意、呼吸/停顿、走位、坐立和手部交接节拍。把已解析剧本转换成统一 JSON v1，使用 [标准分镜执行及评分](references/storyboard-execution.md) 的字段和执行命令，复用 agents/performance.py、storyboard.py、blender_execute.py 与 shot_score.py。生成可编辑 Blender 工程与实际预演后，按剧情 25%、构图空间 20%、表演调度 20%、光影 15%、运镜 10%、剪辑 10% 评估。自动测量与 Agent 看图、播放的视觉评价共同保留；针对具体问题修改 JSON、重新渲染复检。按剧本要求确定质量门槛，缺少证据标明。五个可重新生成的原创类型案例见 agents/demo_cases.py。

## 渲染验收与返工

每完成一批资产，以实际交付相机渲染检查，失败先返工再进入下一批。优先修构图、尺度、动作和光影，再增加装饰细节。

- 每个镜头检查首帧、中间动作关键帧、末帧；检查所有切点前后帧。长路径额外检查遮挡与转向节点。
- 看缩略图确认第一视觉焦点；看全分辨率确认脸、手、关键道具与接触关系。检查人物是否漂浮、穿插、递物是否真的交接、运动中焦点是否丢失。
- 同一角色跨镜头核对轮廓、发型、服装和道具状态。合成镜头记录占位尺寸、视线和机位，按用户要求输出空景；不能擅自推断真人外貌。
- 同时播放片段检查节奏、突然加速、焦点跳变和转场；静帧通过不代表视频通过。
- 对照剧本覆盖表检查遗漏、提前泄露、人物动机和道具状态。镜头要能说明“为何此时选择此景别、此机位、此运动”；删除没有信息或情绪作用的炫技运动。按摄影方案复核风格一致性，同时保留转折所需的有意变化。
- 每个运镜核对完整路径、主体投影倍率、屏幕偏移、焦距/焦点曲线与碰撞检查。跟拍、环绕和滑动变焦可能同时存在显著位移及接近 1.0 的主体倍率；结合声明类型与逐帧取景判断。数值及实际画面均需符合设计。
- 技术检查记录分辨率、帧率、帧数、时长、完整解码结果及工程可重开情况。数值检查不能代替视觉检查；无法查看图像时注明视觉验收未完成。
- 保存简短 QA 记录：问题、修改、复检证据、遗留限制。没有实际执行不得写“通过”。

## 输出

制作任务按当前项目范围交付可编辑 .blend、英雄机位图及按剧本顺序剪辑的白模预演视频，并附剧本覆盖表、推导资产清单、分镜表与 QA 记录。长剧本按场景分批交付并保留总体进度，不能以短片样例冒充全剧完成。用户要求的较短镜头漫游可另附，不代替剧情预演。最终交付保存在用户指定的项目目录；未指定时使用当前工作区下的独立项目文件夹。已有项目优先保留原版并新增版本；写入遵循实际环境权限。

用户只要求设计、分析或创建技能时，仅完成相应内容，不擅自启动整套建模渲染。


当新剧本涉及儿童或受限观察者、雨夜门窗阈限、隐藏空间逐步揭示、照料后的空间转入或重复地点时，读取 [references/old-beijing-limited-view-rain-threshold-hidden-space.md](references/old-beijing-limited-view-rain-threshold-hidden-space.md)。只按实际视点和行动触发；雨不固定象征情绪，遮挡揭示须先建立路线和位置；默认《繁花》，不复制来源影片内容。


当新剧本包含道德判断冲突、儿童有限视点、重复声音/物件、跨时地点回访、照料任务或多人告别时，读取 [references/old-beijing-moral-memory-care-and-farewell.md](references/old-beijing-moral-memory-care-and-farewell.md)。用信息差、动作/物件状态、反应顺序和离开路线落实镜头；声音/象征须由剧本建立，不复制来源影片情节。


当新剧本有封闭建筑、多方信息差、文件/消息传递、会议/审讯或监视行动时，读取 [references/closed-room-information-geometry-and-document-route.md](references/closed-room-information-geometry-and-document-route.md)。先定入口、路线、席位、视线和文书状态，再安排镜头与反应；低调照明仅由剧本触发，不复制原片叙事内容。


若封闭剧情进一步涉及持续监视、房间隔离、私下交往与公开审查并行、笔迹/清单证据或多轮嫌疑变化，读取 [references/closed-room-surveillance-private-task-evidence.md](references/closed-room-surveillance-private-task-evidence.md)，并与封闭空间信息路径参考合用。维护空间方向、可听/可视范围、证据持有人和反应次序；关系与象征需由剧本支持。


若剧本在封闭空间内并行推进审问、监视或秘密传递，或有视点限制、嫌疑变化和强迫场面，读取 [references/closed-room-parallel-lines-coercion-signals.md](references/closed-room-parallel-lines-coercion-signals.md)。按时间/空间/视听权限与证据状态组织切换；单一反应不是定罪证据，暴力呈现关注空间控制、人物反应和后果。


后续长片研习：当新剧本包含隐蔽信号、并行危机、双人关系转折、事后揭示或时间回返时，读取 [references/closed-room-signal-reveal-time-and-aftermath.md](references/closed-room-signal-reveal-time-and-aftermath.md)。先明确谁能接收信号及其视听条件，再用行动或证据验证；维护载体状态和时空锚点，揭示后安排可见后果。重复图像不自动代表象征，默认《繁花》，不移植原片剧情或专属信号。


后续长片研习：共享场所的群体格局发生改变、追逐出现喜剧性停顿、画外声引发行动、房间暂时被误认或旧物触发重逢时，按需读取 [references/kung-fu-crowd-space-and-recognition.md](references/kung-fu-crowd-space-and-recognition.md)。先画路线与空间标记，再安排观众何时看清变化、角色何时反应。

后续长片研习：当剧本反复使用同一公共房间，或涉及集体表演、仪式与事后离场，读取 [references/school-room-public-performance-and-aftermath.md](references/school-room-public-performance-and-aftermath.md)。用固定建筑坐标、家具状态、席位和反应呈现每一次变化。

后续长片研习：多人等待、集体任务和桌边关系变化可读取 [references/ensemble-depth-and-held-reactions.md](references/ensemble-depth-and-held-reactions.md)。用建筑留白、近中远三层和同框反应保持群像可读。

后续长片研习：当剧本涉及门外等待、窗内观察、几人一起布置房间或多桌公共场面，可读取 [references/threshold-waiting-and-shared-room.md](references/threshold-waiting-and-shared-room.md)。用重复空间坐标、遮挡范围和共同动作交代人物关系变化。

后续长片研习：当剧本涉及多人共乘、从狭窄载具转向开阔地，或既有照片在结尾重现，可读取 [references/travel-spacing-and-returning-image.md](references/travel-spacing-and-returning-image.md)。让座位、地标和物件状态承接两段画面。

后续长片研习：剧本若反复经过同一路线、出现相望等待、劳动修复或相同室内跨时段重现，读取 [references/returning-road-craft-and-memory.md](references/returning-road-craft-and-memory.md)。用地标、人物状态和物件痕迹交代差异。

后续长片研习：多视角重看同一事件、先误认后查清或公共场景不同人物取得不同信息时，读取 [references/revisited-event-and-partial-view.md](references/revisited-event-and-partial-view.md)。保留可辨空间坐标与共同事件，用视点变化交代新增信息。

后续长片研习：剧本若涉及会议中的负责人变更、从私下商议转入公开决定，或消息触发重新分工，可读取 [references/authority-change-in-shared-rooms.md](references/authority-change-in-shared-rooms.md)。保留会议室坐标，通过席位、视线与动作交接呈现变化。

后续长片研习：正式问询、第三方入场或公开和私下发言对照时，可读取 [references/interview-frame-and-public-speech.md](references/interview-frame-and-public-speech.md)。用固定框景和人物视线建立沟通边界。

后续长片研习：剧本有分层席位上的公开问答，或发言者引用文件后需要呈现同场反应时，可读取 [references/hearing-seats-and-document-attention.md](references/hearing-seats-and-document-attention.md)。

后续长片研习：剧本依赖人物取得图像资料、不同角色所见不一，或明明同场却无法靠近时，可读取 [references/image-access-and-shared-distance.md](references/image-access-and-shared-distance.md)。

后续长片研习：剧本中的雨雾改变辨认距离、迫使人物共用遮蔽，或使室内外分成不同视区时，可读取 [references/weather-depth-and-shared-shelter.md](references/weather-depth-and-shared-shelter.md)。

后续长片研习：剧本需要同一空间在不同状态重新出现、前景运动改变可见范围，或从群体空间回到个人时，可读取 [references/revisited-anchors-and-moving-occlusion.md](references/revisited-anchors-and-moving-occlusion.md)。

后续长片研习：剧本出现现场讲述进入故事画面，或让观众中的角色进入后台成为参与者时，可读取 [references/story-circle-and-backstage-access.md](references/story-circle-and-backstage-access.md)。

后续长片研习：人物在共同创作中轮流提出、记录、试演或修订，或在公开结果后需要转入私下评价时，可读取 [references/collaborative-work-and-spatial-turns.md](references/collaborative-work-and-spatial-turns.md)。

后续长片研习：剧本写久别重逢、关系中一方先认出另一方，或让迟来的见证改变此前的理解时，可读取 [references/asymmetric-recognition-and-return.md](references/asymmetric-recognition-and-return.md)。

后续长片研习：同一建筑同时承担工作与居住，或楼梯、门与可移动材料决定人物能去哪和看见什么时，可读取 [references/workshop-levels-and-usable-thresholds.md](references/workshop-levels-and-usable-thresholds.md)。

后续长片研习：剧本有公开仪式限制人的路线，或旧出入口因权限变化而有新含义时，可读取 [references/ceremonial-axis-and-changing-access.md](references/ceremonial-axis-and-changing-access.md)。

后续长片研习：成队的人与被载的人同时移动，或路径由开放地面进入较高的遮挡时，可读取 [references/moving-group-and-moving-viewpoint.md](references/moving-group-and-moving-viewpoint.md)。

后续长片研习：剧本需要从各自工作切到共同认可，或某人进入后改变群体的注意方向时，可读取 [references/collective-work-and-attention-turn.md](references/collective-work-and-attention-turn.md)。

后续长片研习：剧本需要展示许多人目睹同一事件、转入集体回应，或在事后留一个可辨认的人物轮廓时，可读取 [references/witness-layers-and-backlit-aftermath.md](references/witness-layers-and-backlit-aftermath.md)。

后续长片研习：私人请求经过读件、托人或付费才进入公共办理环节时，可读取 [references/paperwork-route-and-counter-space.md](references/paperwork-route-and-counter-space.md)。

后续长片研习：剧本要区分一个人如何使用借来的空间，以及另一个人在相似物件旁承担的工作时，可读取 [references/borrowed-space-and-parallel-routines.md](references/borrowed-space-and-parallel-routines.md)。

后续长片研习：人物在集体中被单独叫出，一项决定需要经过多个空间传到家人或同伴时，可读取 [references/public-decision-and-returned-route.md](references/public-decision-and-returned-route.md)。

后续长片研习：剧本把异地重逢与离家的记忆交织，或需要从远行队形收进亲人告别时，可读取 [references/departure-scale-and-domestic-memory.md](references/departure-scale-and-domestic-memory.md)。

后续长片研习：剧本用日常照料和共同劳动表现关系形成，或同一屋子的人与物逐渐换位时，可读取 [references/care-actions-and-shared-room.md](references/care-actions-and-shared-room.md)。

后续长片研习：剧本有跨地点的写信或留言，第三人得到许可阅读，或亲人在告别前重新调整距离时，可读取 [references/letter-between-places-and-farewell-spacing.md](references/letter-between-places-and-farewell-spacing.md)。

后续长片研习：人物的身份自述传到另一个场合遭到追问，或人群在看戏与围观之间转移时，可读取 [references/public-claims-and-local-audiences.md](references/public-claims-and-local-audiences.md)。

后续长片研习：人物回来后同一群人改变态度，或剧本需要并置角色想象中的身份和实际位置时，可读取 [references/returning-speaker-and-subjective-rank.md](references/returning-speaker-and-subjective-rank.md)。

后续长片研习：剧本需要对照人物想象中的地位与公开程序里的实际位置，或呈现人群见证的范围时，可读取 [references/room-hierarchy-and-public-witness-distance.md](references/room-hierarchy-and-public-witness-distance.md)。

后续长片研习：剧本有人学艺、反复试做，或用听声、辨方向及群体反馈呈现能力变化时，可读取 [references/skill-demonstration-and-listener-reactions.md](references/skill-demonstration-and-listener-reactions.md)。

后续长片研习：剧本有人当众把责任传给另一人，或需要证明新负责人已能独立带队时，可读取 [references/witnessed-handoff-and-first-duty.md](references/witnessed-handoff-and-first-duty.md)。

后续长片研习：剧本有两个公共注意中心、协作者突然无法继续，或结尾回到曾共同做过一件事的地点时，可读取 [references/competing-attention-and-place-of-return.md](references/competing-attention-and-place-of-return.md)。

# 从单场剧本到可执行摄影

新场景、资源分档、手势和导出见[轻量预演](lightweight-previs.md)。

## 导演判断由 Agent 完成

先按原剧本拆场，给每场留原文。通读前后场，区分谁知道、谁隐瞒、观众何时得知。把人物目的、阻碍、潜台词写成可被否定的解释。给每拍写出原文证据、谁动、谁看谁、要观众看见什么、为什么此刻切或留。依据检索到的参考核对适用条件，采用其中的空间关系或时间组织，保留新剧本原有的人物与地点。两种解释均合理时说明选择依据。不要把旁白、否定句和想象直接当作现场行动。

用 UTF-8 保存 scene.txt 和 brief.json，后者可由 Agent 编写。每个版本用独立目录。

    python agents/director.py scene.txt take01 --brief brief.json
    python agents/geometry_qa.py take01/storyboard.json
    python agents/run_storyboard.py take01/storyboard.json take01/render

运行前核对场景结构和真实材质参考。先按下文检查结构批次，再生成陈设。以技术检查结果和实际回看共同验收。工程细节见[标准分镜](storyboard-execution.md)。

例如原文为“甲停在入口。乙回头。”，设计推断为甲想得到回应。将反应延后，留给观众读出犹豫的时间。

```json
{
  "title":"入口",
  "layout":"hall",
  "cast":["甲","乙"],
  "objective":"甲想得到回应",
  "obstacle":"乙没有马上回应",
  "subtext":"乙可能在犹豫",
  "positions":{"甲":[-1,0,0],"乙":[1,0.4,0]},
  "beats":[
    {"source":"甲停在入口。","actor":"甲","action":"establish","framing":"wide","intent":"建立间距","reveal":"先让乙留在后景","cut":"甲停稳后再切"},
    {"source":"乙回头。","actor":"乙","target":"甲","action":"turn","framing":"close","delay":0.35,"seconds":1.6,"intent":"观察乙的反应","reveal":"由转头揭示注意力","cut":"回望落定后留半拍"}
  ]
}
```

- 可省略 brief 生成初稿。脚本只做中文线索、有限否定和姓名规则匹配，无外部模型调用。长剧本逐场处理，人物跨场一致性由 Agent 维护。多地点、代词、闪回、含蓄对白须人工核对。超过三人、精细接触、复杂走位和非标准场景请直接编写完整分镜。
- brief 可选 genre、style、fps（8–60）、positions 和 extras。cast 为一至三名角色，坐标为米，Z 向上。source 逐段原文、按序且不重叠。动作取 establish、notice、approach、turn、look、hold、hide。framing 取 wide、group、close。target 为角色名或世界坐标。focus 为在画内的角色名。delay、seconds 用秒。approach 可与其他动作叠加，destination 明确走位终点，include_point 要求镜头同时收入指定坐标。
- direction.json 记录原文起止字符位置（从 0 起，右端不含）、解释、检索候选、节拍分帧、焦距、主焦点、资产优先级。候选命中不代表采用。逐条核对 review。未覆盖原文的位置列在 uncovered，若非空或几何有告警，命令返回非零。缺少落点时须补设计，位置检查通过不能证明演员做出了相应表演。
- storyboard.json 是下游输入。geometry.json 为逐帧检查，包围盒、视线方向与骨架点仅为近似。看渲染确认遮挡、动作和叙事。默认 15 fps，命令行按资源选择清晰度和设备，已有分镜的参数保持原样。

## 可复用布景

layout 支持 platform 站台、cafe 咖啡馆、meeting 会议室和 hall 通用空间，亦支持 street、home、hospital、hotel、office、restaurant。形状、尺寸、中心和材质保存在 assets，每件物体独立，Blender 对象带 component 和 priority。A 表示关键构件，B 为辅助陈设，C 为基础结构，按剧本重新核对。程序不会自动排除全部碰撞。

先用 scene_assets.assemble(layout, batch=1) 生成结构检查稿，保留原版，检查窗墙、地面和人物比例。通过后按组件逐个制作陈设并渲染检查。完整稿默认 batch=2。需要同类构件时可在 brief 增加 `"extras":[{"type":"bench","at":[2,2.6,0],"priority":"A"}]`。原有组件为 frame、window、lamp、canopy、bench、rail、counter、shelf、bistro、screen、board、conference。根据机位和人物通道调整落点。未知空间的 hall 只是占位。

结构参考包括[站台支承和雨棚](https://historicengland.org.uk/listing/the-list/list-entry/1357652/)、[餐饮空间的窗、木作与吊灯](https://www.archdaily.com/931018/pizzeria-pomidoros-palyichuk-olga-design)、[办公空间分隔](https://www.archdaily.com/770030/zamness-nook-architects)。具体尺寸、灯光及摄影参数均为白模设计取值。

## 已有分镜换摄影

    python agents/director.py take01/storyboard.json ideas --mode suggest --style fanhua
    python agents/director.py take01/storyboard.json take02 --mode recompose --style fanhua --lock R01.lens --lock lights

- preserve 是已有分镜的默认行为，保留已写入的参数。只改分镜 style 字段会补缺省值。需要实际换摄影，明确选择 suggest 或 recompose。
- suggest 保留有效原稿，另写 suggestion.json 和 suggestion_geometry.json。recompose 输出新的 storyboard.json，保留动作、场景、切点和主体。两者在 direction.json 记录逐字段差异。已有求解器轨迹可被重构替换，须保留的运动提前锁定。
- --lock 可重复，或在 JSON 根和各镜头写 locks 数组。camera 或 motion 同时保留位置、朝向和运镜，lens 保留焦距，focus 保留光圈与焦点轨迹，lights 全局保留灯光和曝光。轨迹与变焦耦合时一并保留。完全冻结画面请同时锁 camera、lens、focus 和 lights。锁定后若构图失败，保留锁定并报告。
- 初次生成依次考虑明确指定、题材、剧本信号，未知时 neutral。七套摄影可用 fanhua、poetic、action、suspense、ensemble、dialogue、neutral。它们分别配置景别焦距、侧向角度、运动幅度、留白、光圈、灯位、色温倾向和光比。新稿按风格调整基础时长，已有稿换摄影维持原时长。可用同一分镜作同帧对照。

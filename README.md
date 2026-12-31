# 白模镜头导演 · DWcinematic-whitebox

默认交付无声白模，不生成配音和口型动画。台词供导演判断节奏与潜台词，自动生成的中英文提示词只写可见动作、机位和时序。人工提示词保留原文，交付前另行检查。

读取不同题材的剧本，默认按剧本类型选择摄影预设，结合动作驱动运镜，指导 AI 在 Blender 中制作可编辑的白模剧情预演。

## 同一剧本，两种拍法

檐下，林先认出了余。余迟了一拍才回头。两个人谁也没再靠近。

| 固定机位 | 三镜版 |
|---|---|
| ![固定机位](examples/under-eaves/control-26.png) | ![檐下停步](examples/under-eaves/skill-26.png) |
| ![双人同框](examples/under-eaves/control-56.png) | ![回望](examples/under-eaves/skill-56.png) |

[观看 5 秒并排视频](examples/under-eaves/comparison.mp4) · [查看两份分镜、工程和复现方法](examples/under-eaves/README.md) · [参考资料消融对照](examples/ablation/README.md)

两版共用布景、角色和时间轴。左侧使用普通固定双人机位，右侧按《繁花》参考安排框景、侧光、回望切点和留白。技术检查只报告可测条件是否通过。视觉意见独立保留，尚无真人盲评结果。

## 能做什么

已完成 110 项长电影拉片研习（含部分多分 P 条目），将摄影构图、人物调度、空间与视点、镜头衔接及情绪节拍提炼为可按剧本选择的规则。

- 通读剧本、拆分场景与叙事节拍，推导角色、场景和道具清单。
- 按剧情需要选用 15 位导演的代表镜头手法，说明适用条件、实现方式和失败条件。可单独指定《繁花》。
- 根据剧本语义选择风、重逢、告别、等待等意境手法，落实为角色、环境与相机的可播放变化；区分真实环境、比喻、否定和回忆。
- 设计景别、前景框景、留白、镜面、回头揭示、动作调度与剪辑切点。
- 本地镜头知识检索：按情绪、关系、空间、节奏、叙事信息检索索引，仅加载命中参考的正文。
- 逐帧运镜解算：推进、横移、升降、圆弧环绕、变焦、跟拍、复合运动、滑动变焦及独立焦点转移；自检投影倍率、主体点入框、声明的静态障碍包围盒。
- 协调相机、焦点和动作，设计选择性的慢动作、抽帧与声音提示。
- 按关键帧、切点、动作连续性和剧情覆盖进行渲染检查。
- 制作任务交付 `.blend`、英雄机位图、白模预演视频及分镜和 QA 记录。

这是供 AI 编程代理读取的技能指令（SKILL.md 格式），不是 Blender 插件或独立的一键生成程序。实际制作需要可执行 Blender 操作的环境；可搭配 Blender MCP。已在 DeepSeek Harness（DSH）中以 skill 形式验证可用，见下方安装说明。不同剧本的完成度仍须通过实际渲染验证。

## 白模执行与案例

[导演联动示例](examples/direction/street.txt) · [摄影方法对照、整场选镜、动作承接与 AI 素材包](references/shot-workflow.md) · [两场接戏测试剧本](examples/audition)

    python agents/director.py examples/audition/street.txt take --brief examples/audition/street.json
    python agents/audition.py take/storyboard.json selected --limit 3

只需几何筛选时加 --geometry-only。候选是技术建议，画面取舍需要复查。先读工作流文档再输出所需的参考包。

面向 AI 视频的[轻量预演](references/lightweight-previs.md)默认先保留动作轮廓和空间关系。新分镜按设备资源选择 draft 或 reference。可用 --stills-only 仅检查关键帧，conditioning 也能导出手势峰值和对应深度图。[六份短剧本](examples/lightweight)可直接用于复测。

### 从单场剧本生成分镜

在仓库根目录运行以下命令，先做站台场景，再保持演员与剪辑不动，切换为中性摄影。

    python agents/director.py examples/director/platform.txt takes/platform --brief examples/director/platform.brief.json
    python agents/director.py takes/platform/storyboard.json takes/neutral --mode recompose --style neutral
    python agents/run_storyboard.py takes/platform/storyboard.json renders/platform

[导演与摄影用法](references/director-execution.md) · [三份原创剧本和导演说明](examples/director)

支持一至三人的单场初稿、十种基础布局、31 种可组合构件和七套摄影预设。导演语义判断由 Agent 完成，省略 brief 时使用本地规则。已有分镜默认保留，换摄影可先看差异并锁定需要保留的参数。长剧本先拆场。

- 可移植 JSON 分镜、角色表演解算及 Blender 执行接口：[标准分镜执行及技术检查](references/storyboard-execution.md)。
- [人物表演与调度](references/performance-and-blocking.md) 介绍眼神、走位、接触和反应节拍。
- [五类原创白模案例](examples/README.md)：完整预演视频、可编辑工程、JSON 分镜、实际渲染与技术检查记录。agents/demo_cases.py 可生成五类初始测试场景。

## 固定回归与短剧导出

[五段固定 JSON](agents/fixtures) 覆盖对话、悬疑、多人调度、追逐和独处。复制任一分镜即可修改。默认按题材选预设，也可填 "style": "fanhua"。参数和导出格式见[执行说明](references/storyboard-execution.md)。

    python agents/shot_search.py --genre 悬疑 --query "两人在入口对峙" --limit 2
    python agents/regression.py --output ./qa
    python agents/regression.py --render --output ./qa-render
    blender -b --factory-startup --python-exit-code 1 --python agents/blender_execute.py -- agents/fixtures/04_action.json ./video-input --mode conditioning

快速回归逐帧检查穿模、出画、相机碰撞、视线与轴线。完整静帧回归需 Blender 和 Pillow，记录每次返工。导出模式在 conditioning 下按镜头保存首尾 RGB、16 位深度和 manifest.json。项目采用 [MIT 许可证](LICENSE)。

## 安装

### 一键安装（任选一种）

**Skills CLI**（Codex、Claude Code、Cursor 等，按需选择目标 Agent）

```bash
npx skills add https://github.com/Dogwind221/DWcinematic-whitebox/tree/main/skills/cinematic-whitebox
```

**GitHub CLI**（支持 `gh skill` 的版本）

```bash
gh skill install Dogwind221/DWcinematic-whitebox skills/cinematic-whitebox/SKILL.md --agent codex
```

**OpenSkills**（默认安装到当前项目的 `.claude/skills/`）

```bash
npx openskills install Dogwind221/DWcinematic-whitebox
```

**Skillfish**（在已配置目标 Agent 的项目中运行）

```bash
npx skillfish add Dogwind221/DWcinematic-whitebox --path skills/cinematic-whitebox --project
```

安装工具和版本说明：[Skills CLI](https://github.com/vercel-labs/skills) · [GitHub CLI](https://cli.github.com/manual/gh_skill_install) · [OpenSkills](https://github.com/numman-ali/openskills) · [Skillfish](https://github.com/knoxgraeme/skillfish)。

### 手动安装

把仓库克隆到个人技能目录，确保 `cinematic-whitebox/SKILL.md` 位于该目录下。已有同名目录时先备份或合并，不直接覆盖。

Windows PowerShell 示例：

```powershell
git clone https://github.com/Dogwind221/DWcinematic-whitebox.git "$env:USERPROFILE\.codex\skills\cinematic-whitebox"
```

### 在 DeepSeek Harness（DSH）中使用

这是一个 `SKILL.md` 形式的技能，DSH 从个人技能目录加载，用同样的方式克隆：

```powershell
git clone https://github.com/Dogwind221/DWcinematic-whitebox.git "$env:USERPROFILE\.agents\skills\cinematic-whitebox"
```

依赖：

- **`blender-mcp`**（或任何能执行 Blender Python 的能力）——实际建模、设机位、渲染都通过它完成。
- 可选 **`video-deconstruct`**——需要拉片分析参考视频时使用。

在 DSH 会话里用 `$cinematic-whitebox` 触发，或直接说明"使用 cinematic-whitebox 技能"。

## 使用

从仓库或技能根目录运行本地参考检索（Python 标准库）：

    python agents/shot_search.py --query "雨夜重逢" --emotion "克制" --rhythm "停留"

运镜接口与示例见 [运镜选择与轨迹设计](references/camera-movement-design.md)。

向支持此技能的代理提供剧本正文或可读取的文件，并输入：

> 使用 $cinematic-whitebox，完整读取这份剧本，按剧本类型选择摄影风格，自动拆场、推导资产和分镜，制作白模剧情预演并渲染验收。

也可以只要求分镜设计，或指定其他摄影风格。资产清单和参考视频为可选输入。建议提供画幅、目标片长和输出目录；未提供时技能会记录工作假设。

## 文件

- [SKILL.md](SKILL.md)：主要工作流程与验收要求。
- [长电影研习剧情路由](references/film-study-routing.md)：按当前剧本节拍、人物关系、信息和动作选择参考。
- [110 项研习来源与应用索引](references/film-study-source-index.md)：完整清单、研习覆盖及每项对应的技能参考。
- [意境到白模镜头](references/mood-routing.md)：剧情语义分支、风与重逢实现、分镜字段和路由自检。
- [情绪与美来源索引](references/mood-source-index.md)：124 条逐集抽帧研习记录，含时间码、观察、应用限制及重点连续时间补查。
- [电影美学合集应用](references/film-aesthetics-series.md)：14 集来源索引，补充转场、空镜、身体细节、光线维度、画幅与视点设计。
- [运镜选择与轨迹设计](references/camera-movement-design.md)：剧情触发、运动通道、起停、复合运镜与播放验收；含 `move` 显式字段规范与 `framing` 取景跟踪。
- [构图主次与空间层次](references/composition-hierarchy.md)：视觉平衡、框架、纵深、拉焦交接与灰阶分离。
- [摄影意图与验收](references/cinematography-intent.md)：机位、构图、运动的语境判断与替代方案比较。
- [导演手法选择](references/director-routing.md)：按叙事需要匹配导演手法，含相机、调度、剪辑与验收规则。
- [剧本到镜头](references/story-to-camera.md)：按叙事需要选择摄影方式。
- [《繁花》基础参考](references/fanhua-case.md)：构图、光影与参数使用边界。
- [《繁花》补充](references/fanhua-dongkente.md)：碎片切镜、回头、留白、镜面与音乐起落点。
- [动作驱动运镜](references/motivated-camera.md)：动作同步、焦点路径与切点衔接。
- [运镜解算器](agents/camera_motion.py)：把 `move` 声明解算成逐帧位置、朝向、焦距与可选焦点距离，并提供位移、放大倍率、构图漂移自检。可脱离 Blender 单独运行：`python agents/camera_motion.py`。

## 来源与验证范围

《繁花》预设来自对该剧摄影艺术的研习。构图、光影与运镜方法由本项目自行归纳并重新实现，不复制该剧素材，与该剧制作方无关。

各参考文档标注视频链接、时间段以及观察与工程推导的区别。110 项采用全时段抽样、重点补核及字幕或机器转写研习，具体缺失见各参考。仓库不分发原视频、音频、字幕或抽帧，不代表原作者背书。

技能格式已校验，并完成五类原创微场景的 Blender 端到端渲染与复查。案例是简化白模代理验证，具体限制见案例索引。

## 维护安装目录

仓库根目录是技能的维护源，供 DSH 和手动安装使用。参考文档调整后先运行 `python agents/shot_search.py --reindex`。修改技能文件后运行 `python scripts/sync_skill_layout.py` 更新 `skills/cinematic-whitebox/`；运行 `python scripts/sync_skill_layout.py --check` 检查两处内容一致。

每次修改后运行 `python -B -m unittest discover -s tests`。仓库工作流在推送和拉取请求时执行快速回归并保存 JSON 报告。

### 检索消融

以 5fddc88 的[十组查询和前五名顺序](tests/retrieval_baseline.json)为基线，包括五段剧本、雨夜重逢、群体对峙、否定表达、限时追逐和无匹配输入。移除入口逐片提示并改用索引后，10 组返回的文件及顺序均一致。进一步排除权重为 1 的正文辅助标签后，快递员追逐一组发生变化，因此保留辅助标签。此对比只衡量检索排序，无法证明不同代理的成片观感相同。

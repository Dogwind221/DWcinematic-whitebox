# 白模案例与技术检查

## 先看同一剧本的两种拍法

[《檐下重逢》完整对照、五秒视频、分镜和工程](under-eaves/README.md)

| 固定机位 · 40 mm | 摄影设计 · 72 mm |
|---|---|
| ![固定双人镜头](under-eaves/control-56.png) | ![隔肩回望](under-eaves/skill-56.png) |

## 真人盲评

尚未收集到真人意见。已有的 visual_review.json 只保存 AI 抽帧观察及问题，技术报告不包含审美分数。评委应先独立看离线包，避免预先看到此页及对照图。

    python scripts/blind_review.py examples/under-eaves/control.mp4 examples/under-eaves/preview.mp4 ./private-review --count 4

每人只拿一个 Rxx.zip，解压后打开 index.html，先写出地点、动作先后与最后的距离，再回答偏好问题。两版顺序随机且人数平衡。表单只在本机保存反馈文件。主持人保留 key.json，收齐后再揭盲。每题分别统计两版、相当和无法判断的票数，记录有效人数、弃答和不同意见。不要公开原始答卷或身份信息。

收回的答卷单独放在 private-review/responses 中，每个编号仅计一次。以下命令按题汇总票数和未回收数量，不输出自由文本。零份答卷时 votes 为空。请在收集完毕后运行，避免中途揭盲。

    python scripts/tally_reviews.py ./private-review/key.json ./private-review/responses

## 五段技术回归样例

下列早期案例使用统一的简化灰阶场景，保留用于排查执行问题。每段 2 镜、36 帧、12 fps、640 × 360。第一行是旧版，与上方重新设计的五秒案例分开。

| 场景 | 类型 | 技术检查 | 可复核资料 |
|---|---|---|---|
| 檐下重逢（旧版） | 双人 | [通过](01_reunion/technical.json) | [视频](01_reunion/preview.mp4) · [工程](01_reunion/scene.blend) · [分镜](01_reunion/storyboard.json) · [AI 抽帧意见](01_reunion/visual_review.json) |
| 隔门 | 悬疑 | [通过](02_suspense/technical.json) | [视频](02_suspense/preview.mp4) · [工程](02_suspense/scene.blend) · [分镜](02_suspense/storyboard.json) · [AI 抽帧意见](02_suspense/visual_review.json) |
| 第三份意见 | 群戏 | [通过](03_ensemble/technical.json) | [视频](03_ensemble/preview.mp4) · [工程](03_ensemble/scene.blend) · [分镜](03_ensemble/storyboard.json) · [AI 抽帧意见](03_ensemble/visual_review.json) |
| 最后一程 | 动作 | [通过](04_action/technical.json) | [视频](04_action/preview.mp4) · [工程](04_action/scene.blend) · [分镜](04_action/storyboard.json) · [AI 抽帧意见](04_action/visual_review.json) |
| 空位 | 文艺 | [通过](05_poetic/technical.json) | [视频](05_poetic/preview.mp4) · [工程](05_poetic/scene.blend) · [分镜](05_poetic/storyboard.json) · [AI 抽帧意见](05_poetic/visual_review.json) |

技术通过仅涵盖声明的动作、采样可见性、几何、运动和亮度阈值。旧版《檐下重逢》补渲了第 30 帧，《隔门》补渲了第 16、30 帧。参考影响另见[三组同帧实验](ablation/README.md)。

## 真实建筑参考

- [Melton Mowbray station canopy](https://commons.wikimedia.org/wiki/File:2018_at_Melton_Mowbray_station_-_platform_1_canopy.JPG)（雨棚、柱和站台关系）
- [Liverpool School of Architecture](https://www.ribaj.com/buildings/odonnell-and-tuomey-liverpool-school-of-architecture/)（混凝土框架和层次）
- [Found Object, Clerkenwell](https://architecturesocial.com/projects/found-object-william-tozer-associates)（混凝土与金属、木材的组合）

复现和字段见 [分镜执行文档](../references/storyboard-execution.md)，旧案例从各自的 storyboard.json 生成，新版《檐下重逢》使用独立复现脚本。

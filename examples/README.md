# 五类原创白模案例

五个原创微场景采用统一 JSON v1 及 Blender 5.2，默认参考《繁花》的框景、距离与动作停留。每场 2 镜、36 帧、12 fps、640×360，完整时长 3 秒。已复查起止帧、关键动作采样帧及剪辑附近画面，完成 MP4 全解码和 .blend 重开验证。

![案例镜头总览](contact-sheet.jpg)

| 场景 | 类型 | 初版客观代理分 | 最终客观代理分 | 客观与视觉融合分 | 文件 |
|---|---|---:|---:|---:|---|---|
| 檐下重逢 | 爱情 | 95.75 | 100.00 | 86.44 | [视频](01_reunion/preview.mp4) · [工程](01_reunion/scene.blend) · [分镜](01_reunion/storyboard.json) · [评分](01_reunion/score.json) |
| 隔门 | 悬疑 | 98.00 | 100.00 | 86.23 | [视频](02_suspense/preview.mp4) · [工程](02_suspense/scene.blend) · [分镜](02_suspense/storyboard.json) · [评分](02_suspense/score.json) |
| 第三份意见 | 群戏 | 97.41 | 100.00 | 88.12 | [视频](03_ensemble/preview.mp4) · [工程](03_ensemble/scene.blend) · [分镜](03_ensemble/storyboard.json) · [评分](03_ensemble/score.json) |
| 最后一程 | 动作 | 99.41 | 100.00 | 87.55 | [视频](04_action/preview.mp4) · [工程](04_action/scene.blend) · [分镜](04_action/storyboard.json) · [评分](04_action/score.json) |
| 空位 | 文艺 | 99.72 | 100.00 | 87.09 | [视频](05_poetic/preview.mp4) · [工程](05_poetic/scene.blend) · [分镜](05_poetic/storyboard.json) · [评分](05_poetic/score.json) |

## 验证范围

自动代理评分衡量可见性、几何、亮度和声明动作等有限条件，不能直接代表电影艺术质量。融合评分保留 AI 对真实抽帧画面、动作关键帧和剪辑时序的分项评价。此处视觉复查采用抽帧序列，未进行实际速度的主观播放判断。角色为简化灰阶代理，脚底锁定、真实脸部表情、手部绑定及复杂服装仍待项目级完善。场景采用模块化灰阶建筑资产与局部材质磨损。

## 真实建筑参考

- [Melton Mowbray station canopy](https://commons.wikimedia.org/wiki/File:2018_at_Melton_Mowbray_station_-_platform_1_canopy.JPG)（雨棚、柱和站台关系）
- [Liverpool School of Architecture](https://www.ribaj.com/buildings/odonnell-and-tuomey-liverpool-school-of-architecture/)（混凝土框架和层次）
- [Found Object, Clerkenwell](https://architecturesocial.com/projects/found-object-william-tozer-associates)（混凝土与金属、木材的组合）

复现和字段见 [分镜执行文档](../references/storyboard-execution.md)，使用每个案例的 storyboard.json 可重新生成工程和预演。

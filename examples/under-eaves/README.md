# 檐下重逢

> 檐下，林从一侧走近，先认出余。余迟了一拍回望。两人停在原处，谁也没有进一步靠近。

[看并排视频](comparison.mp4) · [单看固定机位](control.mp4) · [单看三镜版](preview.mp4) · [打开可编辑工程](scene.blend)

| 同一时刻 | 固定机位 | 按剧本设计的三镜版 |
|---|---|---|
| 第 26 帧 · 认出 | ![固定镜头建立](control-26.png) | ![柱间停步](skill-26.png) |
| 第 56 帧 · 回望 | ![固定镜头回望](control-56.png) | ![隔肩回望](skill-56.png) |
| 第 82 帧 · 停留 | ![固定镜头留距](control-82.png) | ![双人留距](skill-82.png) |

## 如何比较

两版共用 5 秒原剧本、演员轨迹、建筑和服装几何、18 fps、1152 × 486 画幅和采样数。场景和服装由本例专用脚本制作。只改 style 无法生成这座站台。

[对照分镜](control.json)用手工设定的 40 mm 固定双人镜头和中性布光，跳过参考检索和摄影设计，沿用同一个 Blender 执行器。它是可复现的基础拍法，不能代表另一个模型独立导演的水平。[三镜分镜](skill.json)同时改变机位、切点、焦距、景深、曝光和光位，可比较整套摄影处理，无法从这两版独立推算每项贡献。

| 帧段 | 观众应该看见什么 | 对应设计 |
|---|---|---|
| 1–32 | 林从柱边走出，认出仍看向别处的余 | 35 mm 低机位缓移，栏杆、檐柱、人物、窗格分出前后。暗色衣服贴亮窗，浅色衣服贴暗窗 |
| 33–63 | 余先没有反应，随后转过头 | 72 mm 隔肩看余，虚化林的肩，保留窗光和发梢轮廓。先等，再转头 |
| 64–90 | 两个人都停下了 | 62 mm 双人镜头留出中间的空处，摄影机缓慢靠近，演员的距离不变 |

摄影依据见[框景与侧光](../../references/fanhua-case.md)和[回头与停留](../../references/fanhua-dongkente.md)。建筑参考采用 Historic England 的 [Hale 站](https://historicengland.org.uk/listing/the-list/list-entry/1099945) 和 [Battersea Park 站](https://historicengland.org.uk/listing/the-list/list-entry/1357652/)记录，取其铁柱、支撑、檐板与候车空间的关系。材质保持白模灰阶，用暖窗光和冷轮廓光区分两侧。

## 复现

从仓库根目录用 Blender 5.2 执行。默认 CPU，有可用的 NVIDIA OptiX 时可加 --gpu。将 skill 换成 control 得到固定机位版。每个新版本使用独立目录。重开复核会把脚本创建的实体也加入边界检查。评分脚本沿用原文件名，输出技术报告。

    blender -b --factory-startup --python-exit-code 1 --python examples/under-eaves/rebuild.py -- ./takes --take skill --animation
    blender -b ./takes/skill/scene.blend --python-exit-code 1 --python examples/under-eaves/recheck.py -- skill
    python agents/shot_score.py ./takes/skill/resolved.json ./takes/skill
    ffmpeg -framerate 18 -i ./takes/skill/frames/%04d.png -c:v libx264 -pix_fmt yuv420p ./takes/skill.mp4

[三镜版技术报告](skill-technical.json) · [固定机位技术报告](control-technical.json) · [独立盲评方法](../README.md#真人盲评)

## 限制

本例用于检查视觉信息的先后顺序。眼睑和步态经过简化，脚底缺乏完整的落地锁定。机位改变后人物轮廓与窗格仍有局部相接。三镜版里回望更大，固定机位则持续交代两人的位置。技术检查不会代替观众作出偏好选择。

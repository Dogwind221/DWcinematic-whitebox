# 轻量 AI 视频参考

先确定模型需要的输入。动作、视线、剪影和遮挡决定是否重做。若只要姿势参考，检查关键帧后即可交付。需要动态参考时再输出视频。需要深度时只生成目标帧。保持用户画幅、帧率、参考方向和指定资产。高模、毛发、布料模拟、大贴图和精细做旧仅在明确需要时加入。

## 操作

在技能根目录运行，输入 UTF-8 单场剧本。每轮使用独立输出目录。已有分镜的参数保持原样。

    python agents/director.py scene.txt take --quality auto
    python agents/run_storyboard.py take/storyboard.json review --stills-only --revisions 0

查看 resources.json、direction.json、geometry.json 和 review/run.json，复核选中版本的手势、步态、遮挡与视线。下列示例假定选中 v01。按实际选中的目录替换。只做需要的步骤。

    blender -b --factory-startup --python-exit-code 1 --python agents/blender_execute.py -- review/v01/storyboard.json frames-only --mode conditioning
    python agents/run_storyboard.py review/v01/storyboard.json movie --revisions 0

conditioning/manifest.json 按镜头记录 first、last 和手势 peak_01 等条目，各有原帧号、RGB 和线性 16 位 PNG 深度图。深度近白远黑，范围由 depth_range 决定，默认 0.1–15 米。按目标模型的输入要求使用。仅需动作时可直接用 MP4。输出动画会保留 PNG 序列，验收前不要删除或覆盖。

## 画质和预算

| 档位 | 横版尺寸 | Cycles 采样 | 适用 |
|---|---|---|---|
| draft | 512×216 | 3 | 走位、低资源或快速试拍 |
| reference | 768×324 | 6 | 默认上限，辨认动作、服装轮廓和空间 |
| cinematic | 1152×486 | 12 | 用户明确需要更清楚的近景时指定 |

auto 在生成新分镜时探测目标盘余量、系统可用内存和 NVIDIA 显存。可用内存不足 3500 MiB、显存不足 3000 MiB、显式 CPU、预计空间不足或读数未知时选 draft。显存低于 2304 MiB 或未知时自动用 CPU。可用 --device CPU 或 OPTIX 手动选设备。多张 NVIDIA 卡取空闲量最小的卡作保守估计，Blender 实际启用的设备取决于 OptiX 支持。Windows、Linux 可读可用内存，其他环境可能回退。资源采样非运行时峰值监控。

资源档控制分辨率、反弹次数、采样、衣服细分、圆柱边数和倒角。构件按形状、尺寸、材质及细节等级复用网格，移动独立，改网格前按需转为单用户。摄影风格与画质独立。磁盘按宽×高×总帧数×4 字节加 512 MiB 余量估算。动画开工前再次检查目标盘，可用空间不足则中止动画，保留已有文件。该估算不覆盖所有版本、模拟缓存和高位深序列。

## 表演与构件

新稿人物使用 performance=natural，旧稿默认 legacy。行走按路程交替落脚，重心随支撑脚移动，肩部和手臂反向摆动。转身时胸肩稍后跟上。角色原有 hands 接触轨迹优先。普通步行以外的高速、坐姿、转身接触仍需核对。检查脚与地面、肘部与衣服、手掌和脸的重叠。手为简化轮廓，手指细节不在本档目标中。

在导演 brief 的单拍写入 `"gesture":"stop","hand":"L"`。raise 举手、stop 示意停下、offer 伸手、chest 捂胸。L/R 为角色自身左右。手势由起势、停留和收回组成，可在分镜 actors[].gestures 中手调时间。明确动作优先，禁止根据情绪添加无依据手势。自动匹配仅供初稿。手势峰值要求动作成立、指定手入画且相机射线可见。姿势是否自然须看图。

新增布局与可组合组件如下，单位为米。旧四种布局继续可用。

| 布局 | 主要组件 | 结构或材料参考 |
|---|---|---|
| street 街道 | shop、streetlamp、road、bench | [上海历史街区改造](https://www.archdaily.com/1039743/renovation-project-in-the-heart-of-shanghais-historic-area-dongqi-design) |
| home 住宅 | portal、curtains、sofa、lowtable、standing | [河内公寓](https://www.archdaily.com/806245/apartment-in-hanoi-kay-architecture-jsc) |
| hospital 医院 | ward、waiting、drip、strip | [Springfield 医院](https://www.archdaily.com/1018485/springfield-university-hospital-cf-moller) |
| hotel 酒店 | lobby、reception、chandelier | [酒店石材和接待台](https://www.archdaily.com/catalog/es/products/38226/marble-stonework-at-intercontinental-crete-stonetech) |
| office 办公室 | partition、desk、strip、screen | [共享办公空间](https://www.archdaily.com/940029/co-working-office-amd) |
| restaurant 餐厅 | booth、panel、bistro、lamp | [Piatti 餐厅](https://www.archdaily.com/1023894/piatti-restaurant-ivy-studio) |

场景只抽取易辨认的结构和材质关系，尺寸为预演设计值。每场先核对真实场地，再以 assemble(layout, batch=1) 做结构检查，逐个添加陈设。新场地不要套用无关细节。外部资产以本地数据为主，避免把大型文件复制进技能。

可选共享目录通过 --library 指定，brief 必须明确 layout。示例为在组件目录保存 hotel.json，内容为 `[{"type":"bench","at":[4.6,1.35,0],"priority":"B"}]`。组件展开到分镜，此后不依赖该目录。只读取白名单组件组合，不执行外部脚本，不导入未知模型。

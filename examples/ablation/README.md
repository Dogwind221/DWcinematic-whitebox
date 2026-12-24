# 固定剧本的参考对照

五个固定剧本的预设和前五篇检索候选去重后共 25 篇。三组实验实际干预了三篇主参考，另检验了一篇待归档资料。检索命中不能证明对画面有贡献。[逐例候选与像素差记录](results.json)

从仓库根目录执行以下命令，得到三组共九张 PNG 和对应 JSON。每组保留同一帧的人物动作、布景、灯光、画幅、采样和随机种子。

    blender -b --factory-startup --python-exit-code 1 --python scripts/compare_references.py -- ./experiment

每个剧本先检索预设与前五篇候选。plain 排除该剧本的主参考，采用统一的 39 mm 正面机位。directed 保留主参考，用事先写明的取景方案。detail 在 directed 基础上关闭构图元素独立条目。脚本把人工提炼的机位绑定到检索结果，只能检验这些具体决策和路由。无法从该实验推断模型读完任意参考就一定提高画面质量。

| 剧本与帧号 | 关闭主参考 | 启用主参考 | 观察 |
|---|---|---|---|
| 隔门 · 12 | ![正面](02_suspense-plain.png) | ![有限视点](02_suspense-directed.png) | [空间遮挡](../../references/parasite-space.md)把观察者移到画面前层，对方从肩边露出，后者躯干有遮挡 |
| 第三份意见 · 12 | ![正面](03_ensemble-plain.png) | ![纵深](03_ensemble-directed.png) | [群像纵深](../../references/ensemble-depth-and-held-reactions.md)让持物者与另两人产生距离，但后两人轮廓较近，若需同时读清三人反应，正面版更稳妥 |
| 空位 · 18 | ![正面](05_poetic-plain.png) | ![留白](05_poetic-directed.png) | [构图主次](../../references/composition-hierarchy.md)把人物放到左侧，空椅落在视线前方，代价是腿部取景更紧 |

关闭主参考后，三组逐像素 RGB 绝对差的均值分别为 41.559、32.204、41.276，取值范围为 0 至 255。该数值只描述变化量。

三组中构图元素条目都未进入原候选，关闭该页后候选列表不变，三对 RGB 像素差均为零。已将其画幅、重复结构与背景密度提示合入构图主文档，原始材料保留为[按需存档](../../references/composition-elements.md)。这项结果只支持精简常规入口，不能断言原文对竖屏改构图、群体异动等其他场景无用。其余文档未逐篇做渲染消融。

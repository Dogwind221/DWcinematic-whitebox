"""Deterministic planning defaults. Authored values are always authoritative."""
from copy import deepcopy
import re

# Lens (mm), world strength, key light size (m), reference, cues.
PRESETS = {
    'action': (32, .28, 2.8, 'motivated-camera', ('动作', '追逐', '追赶', '奔跑', '逃跑', 'action', 'chase')),
    'ensemble': (38, .32, 4, 'ensemble-depth-and-held-reactions', ('群戏', '群像', '三人', '多人', 'ensemble')),
    'suspense': (48, .10, 1.5, 'parasite-space', ('悬疑', '秘密', '偷听', '躲藏', 'suspense')),
    'fanhua': (58, .18, 2.2, 'fanhua-case', ('繁花', '爱情', '重逢', '暧昧', '言情', 'romance')),
    'poetic': (42, .23, 3.5, 'composition-hierarchy', ('文艺', '独处', '凝望', '空椅', 'poetic')),
    'dialogue': (45, .30, 3, 'three-person-address-and-empty-room-coda', ('对话', '对白', '谈话', 'dialogue')),
    'neutral': (40, .25, 3, 'story-to-camera', ()),
}


def choose(style='auto', genre='', script=''):
    if style != 'auto':
        name = 'fanhua' if style in ('繁花', '《繁花》') else style
        if name not in PRESETS:
            raise ValueError(f'Unknown style {style}')
        return name
    for text in (genre, script):
        text = re.sub(r'(?:没能|未能|没有|无法|未曾)重逢', '', text)
        for name, preset in PRESETS.items():
            if any(word in text.lower() for word in preset[4]):
                return name
    return 'neutral'


def resolve(plan):
    result = deepcopy(plan)
    name = choose(plan.get('style', 'auto'), plan.get('genre', ''), plan.get('script', ''))
    lens, ambient, size, _, _ = PRESETS[name]
    result['resolved_style'] = name
    result.setdefault('ambient', ambient)
    for shot in result['shots']:
        shot.setdefault('lens', lens)
    for light in result['lights']:
        light.setdefault('size', size)
    return result

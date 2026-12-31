"""Deterministic planning defaults. Authored values are always authoritative."""
from copy import deepcopy
import re

# Lens (mm), world strength, key light size (m), reference, cues.
PRESETS = {
    'action': (32, .28, 2.8, 'motivated-camera', ('动作', '追逐', '追赶', '奔跑', '逃跑', 'action', 'chase')),
    'ensemble': (38, .32, 4, 'ensemble-depth-and-held-reactions', ('群戏', '群像', '三人', '多人', 'ensemble')),
    'suspense': (48, .10, 1.5, 'parasite-space', ('悬疑', '秘密', '偷听', '隐瞒', '隐瞒了', '瞒着', '掩饰', '警觉', '窥视', '躲藏', 'suspense')),
    'fanhua': (58, .18, 2.2, 'fanhua-case', ('繁花', '爱情', '重逢', '暧昧', '言情', '多年未见', '久别', '相认', '旧识', 'romance')),
    'poetic': (42, .23, 3.5, 'composition-hierarchy', ('文艺', '独处', '凝望', '空椅', '等候', '等待', '原地等', '独自', 'poetic')),
    'dialogue': (45, .30, 3, 'three-person-address-and-empty-room-coda', ('对话', '对白', '谈话', 'dialogue')),
    'neutral': (40, .25, 3, 'story-to-camera', ()),
}


def affirmative(text):
    """Conservative local exclusions for literal action/style cues."""
    text = re.sub(r'放慢动作|慢动作|动作缓慢|小动作|动作迟缓', '', text.lower())
    return re.sub(r'(?:没有|没能|未能|未曾|无法|并未|并不|不再|不是|不要|没|未|不)(?:真的|继续|再|去)?'
                  r'(?:逃跑|重逢|奔跑|追逐|追赶|相认|偷听|躲藏|认出|隐瞒|回头|转身|走近|靠近|转头|看向|望向|凝望|离开)', '', text)


def cues(text):
    text = affirmative(text)
    hits = {name: [w for w in profile[4] if
                   (re.search(r'(?<![a-z])'+re.escape(w)+r'(?![a-z])', text)
                    if w.isascii() else w in text)]
            for name, profile in PRESETS.items()}
    return {k:v for k,v in hits.items() if v}


def choose(style='auto', genre='', script=''):
    if style != 'auto':
        name = 'fanhua' if style in ('繁花', '《繁花》') else style
        if name not in PRESETS:
            raise ValueError(f'Unknown style {style}')
        return name
    for text in (genre, script):
        matches = cues(text)
        for name in ('suspense','action','fanhua','poetic','ensemble','dialogue'):
            if name in matches:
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

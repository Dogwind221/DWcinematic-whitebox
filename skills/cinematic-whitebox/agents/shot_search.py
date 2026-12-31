# -*- coding: utf-8 -*-
"""Local, explainable shot-reference search. No network or model dependencies."""
import argparse
from styles import choose, PRESETS
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FACETS = {
    'emotion': {
        '克制': ('克制', '迟疑', '试探', '压抑', 'restrained', 'hesitation'),
        '亲密': ('亲密', '温暖', '暧昧', '亲近', 'intimacy'),
        '孤独': ('孤独', '疏离', '孤立', '失落', '寂静', 'loneliness'),
        '紧张': ('紧张', '不安', '危机', '悬念', '压迫', 'tension'),
        '悲伤': ('悲伤', '哀伤', '悲痛', '告别', 'grief'),
        '喜悦': ('喜悦', '欢快', '庆祝', '团聚', 'joy'),
    },
    'relationship': {
        '重逢': ('重逢', '久别', '相认', '再会', '故人', '多年未见', '旧人回归', '再次碰面', 'reunion'),
        '初遇': ('初遇', '初识', '陌生人', '初见', 'first encounter'),
        '对峙': ('对峙', '争执', '冲突', '交锋', '敌意', 'confrontation'),
        '群体权力': ('权力', '地位', '权限', '阵营', '席位', '群体压力', 'hierarchy'),
        '照料': ('照料', '照顾', '陪伴', '互助', '合作', 'care'),
        '离别': ('离别', '告别', '错过', '离场', 'farewell'),
        '辨认': ('辨认', '认出', '识别', '误认', 'recognition'),
    },
    'space': {
        '雨': ('雨夜', '雨中', '下雨', '雨天', '雨线', '避雨', '风雨', '雨雾', '雨棚', '雨雾', 'rain'),
        '夜': ('雨夜', '夜间', '夜景', '夜晚', '暗夜', '夜色', 'night'),
        '风': ('起风', '大风', '微风', '吹风', '风吹', '风掀', '受风', 'wind'),
        '门窗遮挡': ('门框', '窗框', '门窗', '门槛', '阈限', '遮挡', '隔断', 'doorway', 'occlusion'),
        '狭小空间': ('狭小', '狭窄', '密闭', '隔室', '封闭', '窄走廊', 'confined'),
        '人群': ('人群', '群像', '多人', '公共场景', '群众', 'crowd'),
        '纵深': ('纵深', '层次', '前景', '远景', '走廊', 'depth'),
        '路线': ('路线', '通道', '路径', '入口', '出口', 'route'),
    },
    'rhythm': {
        '停留': ('停留', '停顿', '等待', '迟疑', '缓慢', '克制', '慢节奏', 'hold'),
        '突变': ('突变', '骤变', '打断', '转折', '惊觉', 'sudden'),
        '加速': ('急促', '追逐', '限时', '奔跑', '快节奏', '加速', 'fast'),
        '重复': ('重复', '回环', '反复', '重访', 'repetition'),
        '连续调度': ('连续调度', '长镜头', '跟拍', '连续移动', 'long take'),
        '交叉剪辑': ('交叉剪辑', '多线', '平行', '并行', 'crosscut'),
    },
    'narrative': {
        '信息差': ('信息差', '知情', '秘密', '隐瞒', '偷听', '有限视点', '证据', '求证', 'secret'),
        '记忆': ('记忆', '回忆', '故地', '往事', '时间跳跃', 'memory'),
        '发现': ('发现', '揭示', '回眸', '看见', '察觉', 'reveal'),
        '交接': ('交接', '递交', '递送', '物件', '经手', 'handoff'),
        '任务': ('任务', '工作', '劳动', '行动', '搜索', 'task'),
    },
}
BASELINE = ('fanhua-case.md', 'fanhua-dongkente.md')
# The full source note remains addressable through composition-hierarchy.
ARCHIVED = {'composition-elements.md'}
METADATA = ARCHIVED | {'shot-workflow.md', 'lightweight-previs.md', 'director-execution.md', 'film-study-routing.md', 'film-study-source-index.md', 'mood-source-index.md', 'performance-and-blocking.md', 'storyboard-execution.md'}
GENERAL = {'mood-routing.md', 'director-routing.md', 'camera-movement-design.md',
           'story-to-camera.md', 'cinematography-intent.md', 'composition-elements.md',
           'composition-hierarchy.md', 'motivated-camera.md', 'film-aesthetics-series.md'}
# The source wording is retained in returned excerpts. These patterns filter
# boilerplate/source limitations from relevance scoring, not from the documents.
LINK = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
TITLE = re.compile(r'^#\s+(.+)', re.M)
TIMECODE = re.compile(r'(?:\b\d{1,2}:)?\d{1,2}:\d{2}(?:\s*[–—-]\s*(?:\d{1,2}:)?\d{1,2}:\d{2})?|\b\d+(?:\.\d+)?s\b')


def clean(text):
    text = LINK.sub(lambda m: m[1], text)
    return re.sub(r'《繁花》(?:仍为默认|为默认摄影方向|为默认|默认摄影方向|主摄影方向)?', '', text).strip()


def aliases_in(text, aliases):
    text = text.casefold()
    return [word for word in aliases if word.casefold() in text]


def detect(text, dimension, explicit=False):
    hits = []
    for term, aliases in FACETS[dimension].items():
        words = aliases_in(text, aliases)
        if explicit and term in re.split(r"[、，,；;\s]+", text.strip()) and term not in words:
            words.append(term)
        # Clear, common literal exclusions. Context-sensitive interpretation
        # still belongs to the script reader, especially metaphor/time layers.
        if term == '重逢' and '重逢' in words and re.search(r'(没能|未能|没有|无法|未曾)重逢', text):
            words.remove('重逢')
        if term == '雨' and re.search(r'心里(?:像|在|仿佛)?下雨', text) and '下雨' in words:
            words.remove('下雨')
        if words:
            hits.append(term)
    return hits


def tokens(text):
    ascii_words = re.findall(r'[a-zA-Z]{3,}', text.casefold())
    chinese = re.findall(r'[\u4e00-\u9fff]+', text)
    return set(ascii_words + [s[i:i+2] for s in chinese for i in range(len(s)-1)])


def paragraphs(body):
    lines = (line.strip() for line in body.splitlines() if line.strip() and not line.startswith('#'))
    return [s for s in lines if not re.match(r'^(时间码|来源|证据边界|抽样范围|覆盖)', s)]


def build_index(root=ROOT):
    # Only maintenance commands scan the corpus. Query time uses the bundled catalogue.
    refs = root / 'references'
    routing = (refs / 'film-study-routing.md').read_text(encoding='utf-8-sig')
    routes = {}
    for line in routing.splitlines():
        if not line.startswith('|'):
            continue
        fields = [field.strip() for field in line.strip('|').split('|')]
        if len(fields) < 3:
            continue
        match = re.search(r'\]\(([^/)]+\.md)\)', fields[1])
        if match:
            routes.setdefault(match[1], []).append((fields[0], fields[2]))
    records = []
    for file in sorted(refs.glob('*.md')):
        body = file.read_text(encoding='utf-8-sig')
        title = TITLE.search(body)
        actionable = paragraphs(body)
        route = routes.get(file.name, [])
        heading = clean(title.group(1) if title else file.stem)
        priority = clean(' '.join([heading] +
                                  [x[0] for x in route] + actionable[:2]))
        secondary = clean(' '.join([x[1] for x in route] + actionable[2:]))
        tags = {}
        for dimension, concepts in FACETS.items():
            for term, aliases in concepts.items():
                primary_hits = aliases_in(priority, aliases)
                if aliases_in(heading, aliases):
                    tags[(dimension, term)] = 6 + min(len(primary_hits)-1, 2)*0.5
                elif primary_hits:
                    tags[(dimension, term)] = 3 + min(len(primary_hits)-1, 2)*0.5
                elif aliases_in(secondary, aliases):
                    tags[(dimension, term)] = 1
        records.append({'reference': file.name, 'title': title.group(1) if title else file.stem,
                        'routes': route, 'terms': sorted(tokens(priority)),
                        'tags': [[dim, term, value] for (dim, term), value in tags.items()], 'metadata': file.name in METADATA})
    return records


def load_index(root=ROOT):
    records = json.loads((root/'agents/shot_index.json').read_text(encoding='utf8'))
    for doc in records:
        doc['tags'] = {(dim, term): weight for dim, term, weight in doc['tags']}
    return records


def search(query='', emotion='', relationship='', space='', rhythm='', narrative='',
           limit=5, root=ROOT, genre='', style='auto'):
    if not 1 <= limit <= 20:
        raise ValueError('limit must be between 1 and 20')
    fields = dict(emotion=emotion, relationship=relationship, space=space, rhythm=rhythm, narrative=narrative)
    requested = {(dim, term) for dim in FACETS for term in detect(fields[dim] or query, dim, bool(fields[dim]))}
    lexical_query = re.sub(r'(没能|未能|没有|无法|未曾)重逢|心里(?:像|在|仿佛)?下雨', '', query)
    words = tokens(' '.join([lexical_query] + list(fields.values())))
    selected = choose(style, genre, ' '.join([query] + list(fields.values())))
    records = load_index(root)
    candidates = []
    for doc in records:
        if doc['metadata'] or doc['reference'] in BASELINE:
            continue
        matched = requested.intersection(doc['tags'])
        lexical = len(words.intersection(doc['terms']))
        # Weak, incidental full-text hits are only supporting evidence.
        primary = {key for key in matched if doc['tags'][key] >= 3}
        if (requested and not primary) or (not requested and lexical < 2):
            continue
        score = sum(doc['tags'][key] for key in matched) + min(lexical, 12)*0.35
        if doc['reference'] in GENERAL:
            score *= 0.7
        candidates.append((score, primary, matched, doc))
    chosen, covered = [], set()
    while candidates and len(chosen) < limit:
        # Prefer complementary main matches to repeated incidental mentions.
        best = max(candidates, key=lambda c: (c[0]+4*len(c[1]-covered),
                                              len(c[1]-covered), c[0], c[3]['reference']))
        candidates.remove(best)
        score, primary, matched, doc = best
        covered.update(primary)
        evidence = []
        all_aliases = [alias for dim, term in matched for alias in FACETS[dim][term]]
        def relevance(line):
            return sum(1 for alias in all_aliases if alias.casefold() in line.casefold())*3 + len(words & tokens(line))
        # Keep the matching route or excerpt and its actual timecodes.
        for demand, method in doc['routes']:
            if relevance(demand):
                evidence.append((relevance(demand), '剧情路由', f'{demand}：{method}'))
        for paragraph in paragraphs((root/'references'/doc['reference']).read_text(encoding='utf-8-sig')):
            weight = relevance(paragraph)
            if weight:
                evidence.append((weight, '参考正文', paragraph))
        evidence.sort(key=lambda row: -(row[0] + (3 if TIMECODE.search(row[2]) else 0)))
        chosen.append({
            'reference': f"references/{doc['reference']}", 'title': doc['title'],
            'score': round(score, 2),
            'matched': [f'{dim}:{term}' for dim, term in sorted(matched)],
            'primary_matches': [f'{dim}:{term}' for dim, term in sorted(primary)],
            'evidence': [{'kind': kind, 'excerpt': line, 'timecodes': TIMECODE.findall(line)}
                         for _, kind, line in evidence[:2]],
        })
    return {'indexed_count': len(records), 'searchable_count': sum(not d['metadata'] for d in records),
            'style': selected,
            'default_style': [f'references/{file}' for file in BASELINE] if selected == 'fanhua'
                             else ['references/' + PRESETS[selected][3] + '.md'],
            'detected_facets': {dim: sorted(term for d, term in requested if d == dim) for dim in FACETS},
            'results': chosen,
            'uncovered_facets': [f'{dim}:{term}' for dim, term in sorted(requested-covered)],
            'status': 'matched' if chosen else 'no_match'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--query', default='')
    for dim in FACETS:
        parser.add_argument(f'--{dim}', default='')
    parser.add_argument('--limit', type=int, default=5)
    parser.add_argument('--input', type=Path, help='UTF-8 JSON object with query and optional facet fields')
    parser.add_argument('--style', default='auto')
    parser.add_argument('--genre', default='')
    parser.add_argument('--reindex', action='store_true')
    args = vars(parser.parse_args())
    if args.pop('reindex'):
        records = build_index()
        (ROOT/'agents/shot_index.json').write_text(
            json.dumps(records, ensure_ascii=False, separators=(',', ':'))+'\n', encoding='utf8')
        print(f'Indexed {len(records)} documents')
        return
    input_file = args.pop('input')
    if input_file:
        args.update(json.loads(input_file.read_text(encoding='utf-8-sig')))
    print(json.dumps(search(**args), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

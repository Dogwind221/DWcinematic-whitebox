"""Decode a completed offline A/B review. Never publish raw free text."""
import argparse
import json
from pathlib import Path

QUESTIONS = ('地点辨识', '谁先认出谁', '人物与背景分离', '停顿感染力', '总体偏好')
CHOICES = ('A', 'B', '相当', '无法判断')


def summarize(key_file, responses):
    key = json.loads(key_file.read_text(encoding='utf-8-sig'))
    if not isinstance(key, dict) or not key or any(v not in ('A','B') for v in key.values()):
        raise ValueError('Invalid answer key')
    if not responses.is_dir():
        raise ValueError('Use a separate response folder')
    counts = {q:dict.fromkeys(('固定机位','三镜版','相当','无法判断'),0) for q in QUESTIONS}
    seen = set()
    for file in sorted(responses.glob('*.json')):
        data = json.loads(file.read_text(encoding='utf-8-sig'))
        code, answers = data.get('id'), data.get('answers')
        if code not in key or code in seen:
            raise ValueError(f'{file.name}: unknown or repeated packet')
        if not isinstance(answers,dict) or any(not isinstance(answers.get(k),str) or
                not answers[k].strip() for k in ('story','why')):
            raise ValueError(f'{file.name}: incomplete observation')
        for i,q in enumerate(QUESTIONS):
            choice = answers.get(f'q{i}')
            if choice not in CHOICES:
                raise ValueError(f'{file.name}: missing or invalid q{i}')
            if choice in ('A','B'):
                choice = '三镜版' if key[code]==choice else '固定机位'
            counts[q][choice] += 1
        seen.add(code)
    return dict(packets=len(key), received=len(seen), pending=len(key)-len(seen),
                votes=counts if seen else None)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('key_file',type=Path)
    parser.add_argument('responses',type=Path)
    args=parser.parse_args()
    print(json.dumps(summarize(args.key_file,args.responses),ensure_ascii=False,indent=2))

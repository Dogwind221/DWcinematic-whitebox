"""Cross-agent execution and scoring loop. Run from ordinary Python.

Keeps all revisions in separate directories. No Blender installation or
external publishing is attempted by the command.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from storyboard import load
from shot_score import evaluate, revise

ROOT=Path(__file__).resolve().parent

def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')

def average(report):
    return sum(s['weighted_score']*s['weight_coverage']/100 for s in report['shots'])/len(report['shots'])

def run(plan_path,out,blender,ffmpeg,max_revisions,engine,threads):
    plan=load(plan_path)
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('Choose an empty output directory to preserve revisions')
    history=[]
    best=None
    for iteration in range(max_revisions+1):
        folder=out/f'v{iteration+1:02d}'
        folder.mkdir()
        source=folder/'storyboard.json';write(source,plan)
        subprocess.run([blender,'-b','--factory-startup','-t',str(threads),'--python-exit-code','1',
                        '--python',str(ROOT/'blender_execute.py'),'--',str(source),str(folder),
                        '--engine',engine,'--mode','stills'],check=True)
        evidence=json.loads((folder/'evidence.json').read_text(encoding='utf-8'))
        report=evaluate(plan,evidence,folder)
        write(folder/'score.json',report)
        score=average(report)
        history.append({'revision':folder.name,'automatic_score':round(score,2),
                        'requires_visual_review':True})
        if best is None or score>best[0]:
            best=(score,folder,plan)
        else:
            break
        updated=revise(plan,report)
        if updated==plan: break
        plan=updated
    _,folder,chosen=best
    subprocess.run([blender,'-b','--factory-startup','-t',str(threads),'--python-exit-code','1',
                    '--python',str(ROOT/'blender_execute.py'),'--',str(folder/'storyboard.json'),str(folder),
                    '--engine',engine,'--mode','animation'],check=True)
    subprocess.run([ffmpeg,'-y','-v','error','-framerate',str(chosen['fps']),
                    '-i',str(folder/'frames'/'%04d.png'),'-c:v','libx264','-pix_fmt','yuv420p',
                    str(folder/'preview.mp4')],check=True)
    write(out/'run.json',{'selected':folder.name,'history':history,'requires_visual_review':True})
    print(folder)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('storyboard',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--blender',default='blender')
    parser.add_argument('--ffmpeg',default='ffmpeg')
    parser.add_argument('--revisions',type=int,default=2)
    parser.add_argument('--threads',type=int,default=8)
    parser.add_argument('--engine',default='CYCLES',choices=['CYCLES','BLENDER_EEVEE'])
    args=parser.parse_args()
    if not 0<=args.revisions<=8: parser.error('revisions must be 0–8')
    run(args.storyboard.resolve(),args.output.resolve(),args.blender,args.ffmpeg,args.revisions,args.engine,args.threads)

if __name__=='__main__':
    main()

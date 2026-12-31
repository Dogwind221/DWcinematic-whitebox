"""Best-effort, offline probes. Units are MiB, not promises of peak usage."""
import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys

MIB=1024**2
# width, height, samples, radial segments, bounces, bevel segments
TIERS={'draft':(512,216,3,12,2,1),'reference':(768,324,6,16,3,2),
       'cinematic':(1152,486,12,24,4,3)}


def probe(path):
    result=dict(ram_free=None,ram_total=None,vram_free=None,vram_total=None,disk_free=None)
    try:
        p=Path(path).resolve()
        while not p.exists() and p.parent!=p: p=p.parent
        result['disk_free']=shutil.disk_usage(p).free//MIB
    except OSError: pass
    try:
        if sys.platform=='win32':
            class Memory(ctypes.Structure):
                _fields_=[('size',ctypes.c_uint32),('load',ctypes.c_uint32),
                          ('total',ctypes.c_uint64),('free',ctypes.c_uint64),('rest',ctypes.c_uint64*5)]
            mem=Memory()
            mem.size=ctypes.sizeof(mem)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
                result.update(ram_free=mem.free//MIB,ram_total=mem.total//MIB)
        elif sys.platform.startswith('linux'):
            values={k:int(v.split()[0])//1024 for k,v in
                    (line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())
                    if k in ('MemAvailable','MemTotal')}
            result.update(ram_free=values.get('MemAvailable'),ram_total=values.get('MemTotal'))
        else:
            result['ram_total']=os.sysconf('SC_PHYS_PAGES')*os.sysconf('SC_PAGE_SIZE')//MIB
    except (ValueError,AttributeError,OSError): pass
    try:
        rows=subprocess.check_output(['nvidia-smi','--query-gpu=memory.free,memory.total',
                '--format=csv,noheader,nounits'],timeout=3,stderr=subprocess.DEVNULL,
                text=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        free,total=min(tuple(map(int,line.split(','))) for line in rows.splitlines())
        result.update(vram_free=free,vram_total=total)
    except (ValueError,OSError,subprocess.SubprocessError): pass
    return result


def estimate(resolution,frames):
    # Budget RGB sequence plus overhead, a working copy and 512 MiB reserve.
    return 512+int(resolution[0]*resolution[1]*frames*4.0/MIB)+1


def choose_budget(stats,frames,requested='auto',device='auto'):
    if requested not in ('auto',*TIERS) or device not in ('auto','OPTIX','CPU'):
        raise ValueError('Unknown resource policy')
    ram,gpu,disk=(stats[k] for k in ('ram_free','vram_free','disk_free'))
    reasons=[]
    level='reference' if requested=='auto' else requested
    if requested=='auto':
        if ram is None or ram<3500: reasons.append('ram_low_or_unknown')
        if device=='CPU' or not gpu or gpu<3000: reasons.append('cpu_or_limited_vram')
        if disk is None or disk<estimate(TIERS[level],frames): reasons.append('disk_low_or_unknown')
        if reasons: level='draft'
    width,height,samples,segments,bounces,bevel=TIERS[level]
    if device=='auto': device='OPTIX' if gpu and gpu>=2304 else 'CPU'
    budget=estimate([width,height],frames)
    return dict(requested=requested,level=level,device=device,reasons=reasons,
                resolution=[width,height],render_samples=samples,segments=segments,bounces=bounces,
                bevel=bevel,sequence_budget_mib=budget,available_mib=stats,
                disk_warning=disk is not None and disk<budget)


def apply_budget(plan,stats,requested='auto',device='auto'):
    report=choose_budget(stats,plan['shots'][-1]['end'],requested,device)
    for k in ('device','resolution','render_samples'): plan[k]=report[k]
    plan['quality']=report['level']
    return report


def disk_guard(plan,out):
    needed=estimate(plan['resolution'],plan['shots'][-1]['end'])
    if shutil.disk_usage(out).free//MIB<needed:
        raise OSError(f'Animation requires an estimated {needed} MiB including reserve. Use stills or a larger drive.')

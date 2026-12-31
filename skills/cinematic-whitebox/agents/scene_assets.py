"""Composable static sets in world metres. Every component enters normal QA."""
from math import isfinite
from set_pieces import STRUCTURE, DRESSING, SetPieces

# Components are independent of scripts, cast names, camera and style.
LAYOUTS = {
    'platform': [('canopy',0,1),('bench',0,2.9),('rail',-3.95,-2.1),('rail',3.95,-2.1)],
    'cafe': [('counter',-2.55,2.48),('shelf',-2.65,3.77),
             ('bistro',2.14,1.95),('bistro',-3.75,-.2),('screen',-3.12,-1.18)],
    'meeting': [('conference',0,-.97),('board',0,3.84),('screen',3.8,1.2)],
    'hall': [('bench',-2.75,2.7),('screen',3.6,1.3)],
}


LAYOUTS.update(DRESSING)


class Builder(SetPieces):
    def __init__(self):
        self.items=[]

    def add(self, label, x,y,z, w,d,h, mat='wood', shape='box', collision=True):
        x0,y0,z0=self.origin
        self.items.append(dict(id=f'{self.group}.{label}.{len(self.items):03d}',
                               group=self.group, position=[round(x0+x,4), round(y0+y,4), round(z0+z,4)],
                               size=[w,d,h], material=mat, shape=shape, collision=collision,
                               priority=self.priority, bevel=min(.024,min(w,d,h)*.16)))

    def frame(self):
        a=self.add
        a('foundation',0,0,-.155,24,22,.2,'concrete')
        for i in range(-6,7):
            a('tile',i*1.51,0,-.029,1.504,17,.058,'slate')
        a('rear',0,4.5,2.15,23,.25,4.4,'concrete')
        if self.layout=='street': return
        for x in [-6.6,6.6]:
            a('side',x,1,1.88,.19,7,3.76,'plaster')
        a('header',0,4.07,3.42,17,.37,.39,'plaster')

    def window(self):
        a=self.add
        a('pane',0,0,1.92,2.71,.11,2.2,'milkglass')
        a('pier',-1.48,0,1.72,.24,.38,3.44,'concrete')
        for i in range(-3,4):
            a('mullion',i*.45,-.09,1.92,.045,.08,2.23,'iron')
        for z in [.82,2.4,2.98]:
            a('transom',0,-.085,z,2.79,.1,.07,'iron')
        a('sill',0,-.1,.74,2.88,.42,.105,'wood')

    def lamp(self):
        a=self.add
        a('cord',0,0,3.05,.023,.023,.74,'iron','cylinder')
        a('shade',0,0,2.71,.55,.55,.16,'brass','shade')
        a('bulb',0,0,2.59,.225,.225,.24,'opal','sphere')

    def canopy(self):
        a=self.add
        a('roof',0,.35,3.56,17,6.06,.22,'iron')
        a('trim',0,-2.65,3.36,17,.18,.23,'brass')
        for i in [-6,-3,0,3,6]:
            a('rafter',i,.35,3.33,.18,5.94,.22,'wood')
            if not i: continue
            a('column',i,-2.2,1.63,.2,.2,3.26,'iron','cylinder')
            for z,r,h in [(.19,.35,.38),(.43,.3,.08),(2.88,.28,.12),(3.12,.42,.21)]:
                a('collar',i,-2.2,z,r,r,h,'brass','cylinder')
        for i in range(12):
            a('curb',i*1.3-7.15,-2.58,.037,1.287,.27,.074,'concrete')

    def bench(self):
        for i in range(4):
            self.add('slat',0,i*.13,.47,2.36,.117,.075)
            self.add('back',0,.5,.63+i*.113,2.36,.065,.093)
        for x in [-.89,.89]:
            self.add('support',x,.22,.219,.098,.49,.438,'iron')
            self.add('post',x,.52,.73,.07,.07,.59,'iron')

    def rail(self):
        for x in [-1,0,1]:
            self.add('bar',x,0,.47,.042,.042,.94,'iron','cylinder')
        for z in [.15,.94]:
            self.add('rail',0,0,z,2.36,.061,.064,'iron')

    def counter(self):
        self.add('base',0,0,.52,4.46,.82,1.04,'wood')
        self.add('slab',0,0,1.085,4.65,.94,.09,'slate')
        for i in range(-10,11):
            self.add('flute',i*.21,-.42,.49,.062,.052,.95,'brass')
        for x in [-1.45,.68,1.1]:
            self.add('cup',x,0,1.201,.102,.102,.142,'paper','cylinder')

    def shelf(self):
        for z in [1.3,1.94,2.58]:
            self.add('shelf',0,0,z,4.29,.5,.069)
            for k in range(-5,6):
                self.add('jar',k*.34,0,z+.145,.147,.147,.224,'brass','cylinder')

    def bistro(self):
        self.add('top',0,0,.766,1.18,1.18,.072,'wood','cylinder')
        self.add('leg',0,0,.36,.112,.112,.72,'iron','cylinder')
        self.add('foot',0,0,.04,.68,.68,.08,'iron','cylinder')
        for x in [-.82,.82]:
            self.add('seat',x,0,.465,.48,.5,.08,'wood','cylinder')
            self.add('base',x,0,.214,.104,.104,.428,'iron','cylinder')
            edge=x+(.205 if x>0 else -.205)
            for y in (-.142,.142):
                self.add('spindle',edge,y,.69,.034,.034,.48,'brass','cylinder')
            self.add('chairback',edge,0,.89,.056,.45,.205,'wood')

    def screen(self):
        for i in range(-3,4):
            self.add('louvre',i*.176,0,1.61,.09,.103,3.22,'wood')
        for z in [.09,3.18]:
            self.add('frame',0,0,z,1.22,.145,.12,'iron')

    def board(self):
        self.add('trim',0,0,1.92,4.54,.11,2.2,'iron')
        self.add('board',0,-.09,1.92,4.41,.09,2.06,'plaster')
        self.add('tray',0,-.17,.91,2.49,.27,.04,'metal')

    def conference(self):
        self.add('worktop',0,0,.754,4.72,1.09,.083,'wood')
        for x in [-1.9,1.9]:
            self.add('leg',x,0,.36,.095,.89,.72,'iron')
        for x in [-1.54,0,1.54]:
            self.add('seat',x,-.79,.454,.62,.55,.11,'metal')
            self.add('back',x,-1.04,.76,.61,.095,.69,'iron')
            self.add('stem',x,-.79,.2,.097,.097,.4,'iron','cylinder')


COMPONENTS = ('frame','window','lamp','canopy','bench','rail','counter','shelf',
              'bistro','screen','board','conference')


COMPONENTS+=tuple(k for k in vars(SetPieces) if not k.startswith('_'))


def assemble(layout, extras=(), batch=2):
    if layout not in LAYOUTS or batch not in (1,2):
        raise ValueError('Unknown layout or asset batch')
    groups=[('frame',0,0)]+[('window',3*x,4.19) for x in range(-2,3)]
    if layout in STRUCTURE:
        groups=[('frame',0,0)]+STRUCTURE[layout]
        if batch==2: groups+=DRESSING[layout]
    elif batch==2:
        groups+=LAYOUTS[layout]+[('lamp',x,1.66) for x in (-3.8,-1.95,0,1.95,3.8)]
    entries=[dict(type=k,at=[x,y,0]) for k,x,y in groups]+list(extras)
    b=Builder()
    b.layout=layout
    for i,item in enumerate(entries):
        kind=item['type']
        if kind not in COMPONENTS: raise ValueError(f'Unknown asset component {kind}')
        b.origin=item['at']
        if len(b.origin)!=3 or not all(isfinite(v) for v in b.origin):
            raise ValueError('Expected a finite xyz component origin')
        b.group=f'{kind}-{i:02d}'
        b.priority=item.get('priority','A' if kind in ('canopy','counter','conference','screen','shop','ward','sofa','reception','desk','booth') else
                            'C' if kind in ('frame','window') else 'B')
        if b.priority not in ('A','B','C'): raise ValueError('Invalid asset priority')
        getattr(b,kind)()
    return b.items

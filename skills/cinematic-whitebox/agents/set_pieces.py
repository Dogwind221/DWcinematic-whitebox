"""Procedural set pieces, in metres. No external meshes or textures."""
CUES={
    'street':('街道','街头','街边','街口','巷口','马路','沿街'),
    'home':('住宅','客厅','家里','公寓','起居室'),
    'hospital':('医院','病房','急诊','诊室','护士站'),
    'hotel':('酒店','宾馆','旅馆','大堂'),
    'office':('办公室','办公区','工位','写字楼'),
    'restaurant':('餐厅','饭店','餐馆','饭馆','餐桌'),
}
STRUCTURE={
    'street':[('shop',x,4) for x in (-10,-5,0,5,10)],
    'home':[('window',-3.2,4.18),('curtains',-3.2,3.93),('portal',2.9,4.15)],
    'hospital':[('ward',x,4.11) for x in (-4.5,0,4.5)],
    'hotel':[('lobby',0,4.1),('portal',4.6,4.13)],
    'office':[('partition',0,4.12)],
    'restaurant':[('window',x,4.19) for x in (-4.5,-1.5,1.5,4.5)]+[('panel',0,3.8)],
}
DRESSING={
    'street':[('streetlamp',-3.7,-1.8),('streetlamp',4.6,1.7),('bench',-2.68,2.42),('road',0,-2.5)],
    'home':[('sofa',-.76,2.66),('lowtable',-2.52,1.47),('standing',1.46,2.54),('lowtable',4.9,2.97)],
    'hospital':[('waiting',-2.26,2.88),('waiting',2.26,2.88),('drip',-3.47,1.57),('strip',0,1)],
    'hotel':[('reception',-.95,2.53),('standing',3.32,2.3),('chandelier',-.8,1.44),('rail',-3.9,-1.7)],
    'office':[('desk',x,2.73) for x in (-3.82,-1.29,1.29,3.82)]+[('strip',0,1.27),('screen',3.35,-.41)],
    'restaurant':[('booth',x,2.7) for x in (-3.8,0,3.8)]+[('lamp',x,2.2) for x in (-3.8,0,3.8)]+[('bistro',-3.29,-1.4),('bistro',3.29,-1.4)],
}


class SetPieces:
    def portal(self):
        a=self.add
        a('door',0,0,1.21,1.52,.13,2.42,'wood')
        for s in (-1,1):
            a('jamb',s*.81,0,1.26,.1,.25,2.52,'iron')
        a('lintel',0,0,2.47,1.55,.25,.1,'iron')
        a('pull',.56,-.13,1.12,.04,.05,.43,'brass','cylinder')

    def shop(self):
        a=self.add
        a('facade',0,.31,3.7,4.99,.38,7.4,'plaster')
        for x in (-2.28,2.28):
            a('plinth',x,-.21,.34,.34,.39,.68,'concrete')
            for i in range(3):
                a('chip',x+.075*(i-1),-.407,.43-.035*i,.083,.009,.032,'slate')
        a('entry',0,-.195,1.16,1.15,.1,2.32,'glass')
        a('handle',.36,-.284,1.14,.045,.055,.48,'brass','cylinder')
        a('storefront',0,0,1.21,4.7,.12,2.42,'milkglass')
        for x in (-2.39,-1.2,0,1.2,2.39):
            a('metal',x,-.1,1.26,.092,.12,2.52,'iron')
        a('shopfront',0,-.12,2.89,4.98,.33,.6,'wood')
        a('awning',0,-.61,2.54,4.94,1.44,.12,'iron')
        a('lip',0,-1.3,2.41,4.94,.06,.17,'wood')
        for x in (-1.3,1.3):
            a('upper',x,0,4.74,1.38,.18,2.14,'glass')
            a('sill',x,-.11,3.65,1.61,.35,.11,'concrete')

    def road(self):
        for x in range(-8,9,2):
            self.add('curb',x,0,.052,1.99,.22,.104,'concrete')
            self.add('stripe',x,-1.8,.003,1.18,.135,.005,'paper')

    def streetlamp(self):
        a=self.add
        a('pole',0,0,1.46,.094,.094,2.92,'iron','cylinder')
        a('base',0,0,.23,.24,.24,.46,'iron','cylinder')
        a('globe',0,0,3.08,.44,.44,.49,'opal','sphere')
        a('cap',0,0,3.32,.5,.5,.11,'iron','shade')

    def curtains(self):
        for s in (-1,1):
            for i in range(5):
                self.add('fold',s*(1.07+i*.143),.05*(i%2),1.63,.17,.19,3.14,'fabric','cylinder')

    def sofa(self):
        a=self.add
        a('plinth',0,0,.22,3.24,1.02,.32,'wood')
        for x in (-.93,0,.93):
            a('cushion',x,-.07,.43,.91,.84,.21,'fabric')
            a('back',x,.39,.7,.92,.28,.83,'fabric')
        for x in (-1.52,1.52): a('armrest',x,0,.51,.24,1.04,.61,'fabric')

    def lowtable(self):
        self.add('coffee',0,0,.45,1.34,.72,.07,'wood')
        for x in (-.52,.52): self.add('side',x,0,.21,.06,.6,.42,'iron')

    def standing(self):
        a=self.add
        a('foot',0,0,.03,.51,.51,.06,'iron','cylinder')
        a('stem',0,0,.83,.043,.043,1.62,'brass','cylinder')
        a('shade',0,0,1.63,.65,.65,.49,'milkglass','shade')
        a('bulb',0,0,1.39,.15,.15,.14,'opal','sphere')

    def ward(self):
        self.portal()
        a=self.add
        a('pane',0,-.092,1.66,.39,.052,.57,'milkglass')
        a('sign',0,-.15,2.78,.66,.08,.45,'iron')
        for w,h in ((.08,.32),(.32,.08)): a('cross',0,-.21,2.78,w,.055,h,'opal')
        for s in (-1,1):
            a('guard',1.55*s,-.02,.53,1.33,.24,1.06,'metal')
            a('handrail',1.55*s,-.16,1.08,1.36,.09,.09,'wood')

    def waiting(self):
        a=self.add
        a('track',0,0,.36,1.93,.12,.11,'iron')
        for x in (-.67,0,.67):
            a('seat',x,0,.46,.59,.49,.09,'metal')
            a('back',x,.22,.76,.59,.08,.59,'metal')
        for x in (-.75,.75): a('post',x,0,.18,.09,.47,.36,'iron')

    def drip(self):
        a=self.add
        a('pole',0,0,1,.034,.034,2,'metal','cylinder')
        a('hook',0,0,1.97,.58,.04,.04,'metal')
        a('bag',.18,0,1.78,.18,.07,.36,'milkglass')
        for w,d in ((.52,.055),(.055,.52)): a('foot',0,0,.046,w,d,.09,'iron')

    def strip(self):
        for x in (-3,0,3):
            self.add('box',x,0,3.13,2.32,.48,.1,'metal')
            self.add('diffuser',x,0,3.07,2.21,.41,.04,'opal')

    def lobby(self):
        for i in range(-3,4):
            self.add('stone',i*1.04,0,1.75,1.01,.18,3.5,'marble')
            self.add('inlay',i*1.04+.52,-.08,1.75,.025,.03,3.5,'brass')
        for x in (-3.8,3.8):
            self.add('column',x,-.79,1.84,.56,.56,3.68,'marble','cylinder')

    def reception(self):
        a=self.add
        a('body',0,0,.55,4.12,.89,1.1,'marble')
        a('top',0,0,1.14,4.29,.99,.08,'slate')
        a('trim',0,-.46,.99,4.12,.04,.064,'brass')
        for x in (-1.35,1.35):
            a('lamp',x,0,1.35,.06,.06,.34,'brass','cylinder')
            a('globe',x,0,1.65,.33,.33,.33,'opal','sphere')
        a('bell',.37,-.21,1.24,.16,.16,.12,'brass','sphere')

    def chandelier(self):
        for i in range(-4,5):
            h=.4+.14*(4-abs(i))
            self.add('cord',i*.39,0,3.5-h*.5,.03,.03,h,'brass','cylinder')
            self.add('orb',i*.39,0,3.5-h,.26,.26,.26,'opal','sphere')

    def partition(self):
        for x in range(-6,7,2):
            self.add('pane',x,0,1.58,1.94,.09,3.16,'milkglass')
            self.add('frame',x-.98,-.05,1.58,.061,.13,3.16,'iron')
            self.add('privacy',x,-.06,1.35,1.93,.04,.29,'glass')

    def desk(self):
        a=self.add
        a('desk',0,0,.77,2.41,.99,.07,'wood')
        for x in (-1,1): a('leg',x,0,.37,.075,.83,.74,'metal')
        a('monitor',0,.15,1.29,1.03,.085,.6,'iron')
        a('display',0,.098,1.29,.96,.025,.54,'glass')
        a('stand',0,.15,.91,.085,.15,.23,'iron')
        a('keys',0,-.23,.825,.63,.19,.04,'metal')
        a('seat',.43,-.82,.46,.57,.57,.08,'fabric')
        a('back',.43,-1.08,.85,.57,.1,.79,'fabric')
        a('support',.43,-.82,.23,.12,.12,.46,'metal','cylinder')

    def panel(self):
        self.add('panel',0,0,.64,13.1,.21,1.28,'wood')
        self.add('trim',0,-.12,1.29,13.1,.12,.06,'brass')

    def booth(self):
        a=self.add
        a('banquette',0,.48,.52,3.31,.71,1.04,'fabric')
        a('pad',0,.048,.42,3.28,.52,.19,'fabric')
        a('top',0,-.61,.79,2.29,.94,.085,'wood')
        for x in (-.78,.78):
            a('leg',x,-.61,.373,.09,.65,.746,'iron')
            a('plate',x,-.61,.849,.32,.32,.033,'paper','cylinder')
            a('glass',x+.19,-.53,.932,.09,.09,.19,'glass','cylinder')

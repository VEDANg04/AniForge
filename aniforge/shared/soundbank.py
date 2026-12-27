"""Original mono one-shots for the desktop audition and Blender mix, in 48 kHz PCM."""
import math

import numpy as np

RATE = 48000


def noise(rng, count, low, high, tilt=0.0):
    """Noise between two frequencies, with soft edges and a loudness of 1. A negative tilt makes it darker."""
    f = np.fft.rfftfreq(count, 1 / RATE)
    shape = 1 / np.sqrt((1 + (low / np.maximum(f, 1e-3)) ** 6) * (1 + (f / high) ** 6)) * np.maximum(f / 1000, .02) ** tilt
    sound = np.fft.irfft(np.fft.rfft(rng.standard_normal(count)) * shape, count)
    return sound / max(1e-10, np.sqrt((sound ** 2).mean()))


def pitch(hz):
    return np.sin(np.cumsum(hz) * (math.tau / RATE))


def effect(name, rng):
    """Excite a surface, air column or resonant body. Each cue has a distinct envelope and level."""
    rate = rng.uniform(.93, 1.08)
    out = np.zeros(RATE*2)
    end = 0

    def layer(offset, samples, gain=1):
        nonlocal end
        start = round(offset*RATE)
        n = min(len(out)-start,len(samples))
        if n > 0:
            out[start:start+n] += gain*samples[:n]
            end = max(end,start+n)

    def clock(duration):
        return np.arange(max(2,round(duration*RATE)))/RATE

    def hiss(at, gain, lo, hi, decay, rise=.001):
        t = clock(rise+decay*5)
        env = np.minimum(1,t/rise)**1.6*np.exp(-np.maximum(0,t-rise)/decay)
        layer(at,noise(rng,len(t),lo*rate,hi*rate)*env,gain)

    def bend(at, gain, start, stop, decay, glide=.026, vibrato=0, attack=.0007):
        t = clock(attack+decay*6)
        hz = stop+(start-stop)*np.exp(-t/glide)
        hz += vibrato*np.sin(math.tau*16*t)*np.exp(-t/.19)
        layer(at,pitch(rate*hz)*np.minimum(1,t/attack)*np.exp(-np.maximum(0,t-attack)/decay),gain)

    def ring(at, gain, root, decay, ratios=(1,1.49,2.61,3.03,4.28), flutter=0):
        for i, ratio in enumerate(ratios):
            hz = root*ratio*rng.uniform(.992,1.008)
            bend(at,gain/(1+.65*i),hz*1.016,hz,decay/(1+.36*i),.012,flutter*ratio)

    def grit(at,gain,count,span,base=1700):
        for when in sorted(rng.random(count)):
            hz = base*rng.uniform(.45,1.8)
            hiss(at+when*span,gain*(1-.75*when),hz,hz*2.3,rng.uniform(.001,.009))

    def air(at, gain, duration, low, high, reverse=False):
        # Successive bands change the apparent speed and distance of the pass.
        for i in range(4):
            frac = (3-i if reverse else i)/3
            hz = low*(high/low)**frac
            t = clock(duration)
            arc = np.exp(-((t/duration-.38-.11*i)/(.24-.027*i))**2)
            layer(at,arc*noise(rng,len(t),hz*.52,hz*1.52)*np.sin(math.pi*t/duration),gain*(1-.13*i))

    peak = .42
    if name in ("step","wood","gravel","grass","sand","snow","metal","wet_step","land","tumble"):
        heavy = name in ("land","tumble")
        peak = .58 if heavy else .31
        bend(0,1,168 if heavy else 266,54 if heavy else 97,.104 if heavy else .048)
        hiss(0,.62,220,1250,.022)
        toe = rng.uniform(.038,.076)
        hiss(toe,.28,950,5200,.026)
        bend(toe,.31,285,134,.032)
        if name == "wood":
            ring(.004,.64,353,.058,(1,1.65,2.71))
        elif name == "metal":
            ring(.002,.45,681,.14)
        elif name == "gravel":
            grit(.006,.43,26,.19)
        elif name in ("grass","sand","snow"):
            out *= .42
            lo, hi, count = {"grass":(1200,5700,34), "sand":(680,3400,51), "snow":(340,1680,24)}[name]
            grit(.008,.37,count,.19,lo)
            hiss(.005,.43,lo,hi,.068,.02)
            if name=="snow":
                bend(.032,.34,320,910,.043,.051,54,.04)
            peak = .24
        elif name == "wet_step":
            hiss(.014,.38,900,7000,.073,.018)
            grit(.025,.36,27,.16,3200)
        elif heavy:
            hiss(.03,.28,65,475,.13)
            grit(.025,.23,29,.35,950)
            if name == "tumble":
                bend(.183,.65,161,65,.109)
                air(.14,.17,.36,240,1370,True)
    elif name in ("cloth","paper","dust","skid","peel","splash","fire"):
        low,high,span,peak = {
            "cloth":(440,2400,.19,.11),"paper":(1530,8200,.23,.28),"dust":(310,5400,.56,.24),
            "skid":(540,3250,.32,.39),"peel":(800,4080,.14,.32),"splash":(700,6900,.42,.41),
            "fire":(100,810,.99,.36)}[name]
        air(0,.56,span,low,high,True)
        if name == "cloth":
            grit(.018,.26,17,.133,1770)
            hiss(.067,.26,910,2480,.033,.021)
        elif name == "skid":
            bend(0,.84,1700,650,.087,.064,115,.019)
            hiss(.018,.8,130,590,.086)
        elif name == "peel":
            for i in range(7):
                bend(.016+i**2*.0028,.48,240+i*64,521+i*97,.009,.007,20)
            bend(.112,.94,293,810,.031,.018,24)
            hiss(.087,.65,660,5300,.01)
        elif name == "splash":
            hiss(0,.74,360,2600,.1,.012)
            for _ in range(24):
                hz = rng.uniform(410,3500)
                bend(rng.uniform(.04,.45),.32,hz,hz*1.86,.015,.019)
        else:
            grit(0,.61,24,span,2300)
            if name == "paper":
                hiss(.013,.86,2500,8250,.009)
                hiss(.12,.54,1200,4300,.016)
    elif name in ("rush","dash","leap","zoom","transition","vanish","slash","draw"):
        span,low,high,peak = {
            "rush":(.24,280,3100,.28),"dash":(.31,110,1900,.45),"leap":(.36,290,2700,.31),
            "zoom":(.29,145,1290,.38),"transition":(.42,350,3500,.32),"vanish":(.48,210,4700,.35),
            "slash":(.19,700,7200,.55),"draw":(.33,1350,5800,.45)}[name]
        air(0,.7,span,low,high,name in ("zoom","transition","vanish"))
        if name in ("slash","draw"):
            ring(span*.47,.59,1780 if name=="slash" else 1260,.21,(1,1.37,2.65),29)
            bend(.02,.61,3900,860,.087,.069,70,.042)
        elif name == "leap":
            bend(.029,.64,195,780,.085,.12,13,.045)
        elif name == "dash":
            bend(.081,1.12,280,51,.105,.053)
            air(.074,.21,.28,460,3100,True)
        elif name != "rush":
            bend(.035,.76,925 if name=="vanish" else 531,73,.12,.088,8,.069)
    elif name in ("clash","ricochet","shatter","chime","glass","rattle"):
        root,tail,peak = {"clash":(910,.35,.68),"ricochet":(1840,.22,.49),"shatter":(1440,.11,.58),
                          "chime":(1174,.43,.26),"glass":(1520,.22,.32),"rattle":(1275,.055,.20)}[name]
        ring(0,.78,root,tail,(1,1.013,1.87,2.49,3.85),36 if name in ("clash","ricochet") else 1)
        hiss(0,.46,2200,9600,.017)
        if name == "clash":
            bend(.003,.96,285,87,.079)
            hiss(.04,.21,820,3800,.07)
        if name == "ricochet":
            bend(.024,.87,3100,660,.152,.113,165)
        if name in ("shatter","rattle"):
            if name == "shatter":
                hiss(0,.73,520,8600,.079)
            for when in rng.random(21 if name=="shatter" else 5):
                ring(.018+when**2*(.69 if name=="shatter" else .18),.53*(1-.7*when),
                     rng.uniform(920,4110),rng.uniform(.025,.099),(1,1.72))
    elif name in ("punch","kick","finisher","guard","smack","clap","stamp","door","ball","grip","snap","click","lock","tick","bite"):
        root,tail,peak = {
            "punch":(86,.084,.66),"kick":(66,.13,.78),"finisher":(47,.21,.87),"guard":(140,.062,.54),
            "smack":(217,.041,.54),"clap":(440,.029,.37),"stamp":(107,.108,.73),"door":(72,.14,.59),
            "ball":(135,.071,.48),"grip":(197,.036,.34),"snap":(674,.023,.38),"click":(1220,.012,.25),
            "lock":(413,.04,.32),"tick":(860,.018,.125),"bite":(510,.028,.27)}[name]
        if name=="tick":
            ring(0,.81,root,.019,(1,1.74,2.01))
        else:
            bend(0,1,root*2.45,root,tail,.019)
        hiss(0,.55,1400,7800,.009)
        hiss(.005,.42,root*1.45,root*6,.032)
        if name in ("punch","kick","finisher","guard"):
            bend(.014,.73,495,113,.08,.016)
            hiss(.017,.42,380,1900,tail*.43)
            grit(.021,.2,12,.12,2200)
            if name=="finisher":
                bend(.067,.89,116,34,.244,.065)
                air(.018,.26,.51,73,830,True)
                grit(.083,.18,32,.57)
            if name=="guard":
                ring(.011,.38,639,.076)
        elif name in ("door","stamp"):
            ring(.005,.72,233,.089,(1,1.71,3.34,5.12))
            hiss(.023,.51,270,2400,.023)
            ring(.053,.4,382,.044)
            bend(.012,.79,153,49,.117)
            if name=="stamp":
                hiss(.002,.98,190,2310,.032)
                ring(.021,.41,773,.038,(1,1.49,2.73))
            else:
                # The latch trails the panel impact. A low hollow resonance carries through the frame.
                hiss(.071,.73,921,4310,.013)
                ring(.076,.65,719,.031,(1,1.62,3.19))
                hiss(.113,.49,1470,4850,.014)
                ring(.024,.91,94,.24,(1,1.41,2.39))
        elif name in ("grip","bite","lock"):
            grit(.003,.46,12,.114,2450)
            ring(.077,.39,741,.034)
        elif name in ("clap","smack","snap"):
            hiss(.006,.62,740,4800,.022)
            hiss(.027,.31,810,6100,.014)
    elif name in ("inhale","sigh","swallow","stir"):
        peak = .21
        if name in ("inhale","sigh"):
            inhale = name=="inhale"
            peak = .151 if inhale else .169
            hiss(0,.19,330,1060,.064 if inhale else .184,.074 if inhale else .149)
            hiss(.053,.33,530,940,.096 if inhale else .231,.042 if inhale else .11)
            hiss(.066,.065,1710,2890,.055 if inhale else .189,.039)
            bend(.043,.31,162 if inhale else 189,241 if inhale else 129,.063 if inhale else .112,.068,4,.051)
            hiss(.05,.17,1370,1620,.13,.033)
        else:
            for i in range(3 if name=="swallow" else 13):
                hz=rng.uniform(220,550)
                bend(i*.065,.56,hz,hz*1.72,.03,.024)
            if name=="stir":
                ring(.36,.72,1460,.125)
                air(.03,.35,.72,510,2300)
    elif name=="sweat_drop":
        peak=.24
        bend(0,.83,1650,416,.084,.06,35)
        bend(.147,.92,520,1250,.036,.026)
        hiss(.147,.24,750,1630,.024)
    elif name=="gunshot":
        peak=.82
        hiss(0,1.22,1200,11400,.009,.0003)
        bend(.002,1.15,360,61,.096,.013)
        hiss(.008,.87,180,1900,.062)
        for time in (.077,.195,.34):
            hiss(time,.34*(1-2*time),190,1200,.072)
    elif name=="siren":
        peak=.34
        t=clock(1.86)
        hz = rate*(710+205*np.sin(math.tau*1.3*t))
        layer(0,(pitch(hz)+.28*pitch(hz*2.02))*np.sin(math.pi*t/1.86)**2)
    elif name in ("heartbeat","alarm","resolve","gloom","rumble","shockwave","thunder","burst","reveal","title"):
        peak=.37 if name in ("alarm","resolve","gloom","heartbeat") else .66
        if name=="heartbeat":
            for at,gain in ((0,1),(.142,.63)):
                bend(at,gain,102,52,.057,.018)
                hiss(at,.16,90,244,.043)
        elif name in ("alarm","resolve","gloom"):
            root = {"alarm":850,"resolve":488,"gloom":245}[name]
            bend(0,.8,root,root*(.38 if name!="resolve" else 1.47),.203,.14,33)
            bend(.012,.57,root*1.28,root*.51,.18,.17,14)
            bend(0,1,132,49,.214)
            air(0,.32,.52,260,3300,True)
        else:
            length = .43 if name in ("thunder","rumble") else .23
            bend(0,1.4,141,37,length,.053)
            hiss(.013,.62,35,162,length)
            hiss(.005,.24,210,1470,length*.52)
            if name != "rumble":
                hiss(0,.83,1060,7420,.029)
                grit(.03,.36,27,.38)
            if name in ("thunder","burst"):
                for i in range(5):
                    hiss(.05+i*.123,.6/(1+i*.36),44,491,.18)
            if name in ("reveal","title"):
                ring(.021,.81,389 if name=="title" else 667,.34,(1,1.98,2.77))
                air(.06,.27,.54,360,3710)
    elif name in ("charge","flash","beam","electric"):
        peak=.54
        if name=="charge":
            for i in range(4):
                bend(0,.34,65+29*i,328+i*141,.152,.59,13,1.01)
            air(.11,.26,1.32,235,2400)
        elif name=="flash":
            bend(.002,.78,2730,710,.036,.011,53)
            ring(.003,.41,1560,.059,(1,1.007,1.84,2.24))
            hiss(0,.41,1680,8200,.048)
        else:
            for i in range(22):
                at = rng.uniform(.002,.51)
                hz = rng.uniform(250,2400)
                bend(at,.29,hz,hz*.17,.018,.009,98)
                hiss(at,.39,800,8600,.008)
            if name=="beam":
                bend(.001,1,1880,85,.139,.05,92)
                hiss(0,.29,240,3400,.16)
    elif name in ("surprise","doubt","blush","sparkle","tear","boing","pop","awkward","notification","confirm","error"):
        high,low,tail,glide,wobble = {
            "surprise":(450,1420,.103,.037,15),"doubt":(730,365,.16,.095,36),
            "blush":(580,1140,.11,.088,55),"sparkle":(1800,1440,.23,.025,7),
            "tear":(1070,380,.16,.073,65),"boing":(530,146,.23,.079,130),
            "pop":(340,1000,.045,.021,0),"awkward":(930,153,.182,.091,64),
            "notification":(1200,990,.146,.005,0),"confirm":(683,1355,.098,.018,0),"error":(205,115,.115,.061,9)}[name]
        peak=.33 if name not in ("blush","sparkle","tear") else .23
        bend(0,1,high,low,tail,glide,wobble,.006)
        bend(.003,.29,high*1.99,low*2.01,tail*.76,glide,wobble*2,.01)
        if name in ("sparkle","blush"):
            for at in rng.uniform(.01,.28,7):
                ring(at,.29,rng.uniform(1700,4080),.119,(1,1.024),4)
        elif name=="surprise":
            ring(0,.46,1765,.112,(1,1.041,1.64))
            hiss(0,.54,1150,7300,.024)
        elif name=="error":
            bend(.01,.53,223,130,.17,.09,9)
    elif name in ("wind","traffic","birds","insects","waves","crowd","rain","engine","train"):
        peak=.27
        t=clock(1.86)
        if name=="birds":
            for at in (.12,.32,.65):
                hz=rng.uniform(2000,3200)
                bend(at,.59,hz,hz*1.45,.049,.059,153,.035)
        elif name=="insects":
            layer(0,noise(rng,len(t),4600,5420)*(.55+.42*np.sin(t*154))*np.sin(9*t)**8)
        elif name=="crowd":
            for _ in range(16):
                hz=rng.uniform(115,310)
                at=rng.uniform(0,1.26)
                hiss(at,.28,hz*2,hz*4,.086,.085)
                hiss(at,.12,hz*6,hz*9,.15,.08)
        elif name=="engine":
            hz=rate*(39+44*np.sin(t*1.5)**4)
            layer(0,(pitch(hz)+.6*pitch(hz*2)+.3*pitch(hz*3))*np.sin(math.pi*t/1.86))
            hiss(.034,.33,70,490,.54,.46)
        elif name in ("traffic","train"):
            for ratio in (1,1.52,2.02,3.07,4.53):
                hz=72*rate*ratio*(1+.18*np.tanh((.89-t)*6))
                layer(0,pitch(hz)*np.sin(math.pi*t/1.86)**3,.56/ratio)
            air(.04,.38,1.67,103,1220,True)
            if name=="train":
                for at in (.28,.36,.77,.85,1.26,1.34):
                    ring(at,.58,263,.067)
        else:
            air(0,.81,1.83,98,880,True)
            if name=="waves":
                hiss(.17,.53,800,4100,.43,.36)
            elif name=="rain":
                layer(0, noise(rng,len(t),440,7700,-.42)*np.sin(math.pi*t/1.86)**.46)
                grit(.06,.95,95,1.6,2870)
    else:
        raise ValueError(f"Unknown sound effect {name!r}.")
    samples = out[:end]
    samples[-min(end,960):] *= np.linspace(1,0,min(end,960))
    # Mild saturation keeps the initial crack audible on small speakers.
    samples = np.tanh(samples*.86)
    return samples*(peak/max(1e-8,np.max(np.abs(samples))))

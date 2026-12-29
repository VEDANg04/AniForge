"""Place effects on the same local clock as the renderer. No Blender dependency."""
import math
from collections import Counter
from dataclasses import dataclass

import numpy as np

import vocal
from formats import speech_frames
from motion import drawn
from moves import FPS, Part, entry_of, fight, in_order, slowed
from sfx import CUES, check_sfx
from soundbank import RATE, effect, noise

# A deliberate pause can carry more meaning than an accent on every cut.
ACCENTS = {"shock":"surprise", "smile":"sparkle", "resolve":"resolve", "tears":"tear", "doubt":"doubt"}
ACTING = {
    "clap":"clap", "crawl":"cloth", "look":"cloth", "nod":"cloth", "shake_head":"cloth", "shrug":"cloth",
    "wipe_tears":"cloth", "shout":"rush",
    "think":"doubt", "facepalm":"smack", "heart":"heartbeat", "listen":"cloth",
    "shade_eyes":"cloth", "cross_arms":"cloth", "hands_on_hips":"smack",
    "stretch":"cloth", "point":"rush", "wave":"cloth", "beckon":"cloth",
    "pray":"grip", "bow":"cloth", "salute":"snap", "fist_pump":"rush", "celebrate":"sparkle",
    "dance":"cloth", "spin":"rush", "reach":"cloth", "hug":"cloth", "pat":"smack", "hold_hands":"grip",
    "help_up":"grip", "give":"cloth", "take":"grip", "pick_up":"grip", "put_down":"wood",
    "show":"sparkle", "admire":"blush", "throw":"rush", "catch":"smack", "jump_catch":"smack", "eat":"bite",
    "drink":"swallow", "play":"rattle", "work":"click", "hammer":"stamp", "stir":"stir",
    "kick_ball":"ball", "overhead_kick":"ball", "bat":"ball", "turn":"cloth", "crouch":"cloth",
    "kneel":"step", "sink_down":"cloth", "sit":"wood", "lie_down":"cloth", "curl_up":"cloth",
    "rise":"cloth", "guard":"cloth", "cartwheel":"rush", "roll":"tumble",
    "slide":"skid", "aim":"click", "duck":"rush", "dodge":"dash", "block":"cloth",
    "parry":"draw", "stumble":"skid", "hit_light":"cloth", "hit_heavy":"cloth", "swept":"rush",
    "thrown_back":"rush", "knockdown":"cloth", "trip":"skid", "collapse":"cloth",
    "get_up":"cloth", "power_up":"charge", "wonder":"sparkle", "offer":"cloth", "sway":"cloth",
}
# What somebody does with the voice, in seconds after the start of the action. The mouth in the picture sets the beat of a laugh and of a pant.
VOICED = {
    "laugh":("laugh",0), "cry":("cry",.25), "gasp":("gasp",.05), "lose":("gasp",.3), "recoil":("gasp",.1),
    "sigh":("sigh",0), "relax":("sigh",0), "stretch":("sigh",.1), "shout":("shout",0), "power_up":("shout",0),
    "pant":("pant",0), "shiver":("shiver",.2), "celebrate":("cheer",.3), "fist_pump":("cheer",.3),
    "facepalm":("groan",.4), "collapse":("groan",.1), "trip":("ouch",.15), "wipe_tears":("sniffle",.75), "sniff":("sniffle",.5),
}
HURT = {"hit_light":.7, "stumble":.8, "hit_heavy":1., "swept":1.05, "knockdown":1.15, "thrown_back":1.15}
GRAPHIC = {"sweat_drop","doubt","tear","sparkle","blush","boing","pop","alarm","surprise","gloom",
           "awkward","zoom","transition","reveal","title","heartbeat","resolve"}
SWEEP = {"dash","rush","slash","draw","transition","zoom","vanish","beam","traffic","train"}
BLADE = {"slash","chop","rising_cut","thrust","spin_slash"}


@dataclass(frozen=True)
class Cue:
    frame: int
    sound: str
    level: float
    pan: float
    source: str
    who: str | None = None  # whose voice it is, for how many seconds and in which manner
    seconds: float | None = None
    how: str | None = None


def lines(shots, first=0):
    """[(who speaks, first frame, frame after the last word)], counted from this frame of the film."""
    return [(shot.get("speaker") or shot["focus"][0], shot["first_frame"]+round(shot["line_start"]*FPS)-first,
             shot["first_frame"]+speech_frames(shot,shot["audio"]["seconds"])-first) for shot in shots if shot.get("audio")]


def breath(shot):
    """Whether everybody holds the breath in this picture: the eyes or the hand right before the big moment of the film."""
    return shot.get("tension") == "peak" and "take" in shot and not shot["take"]["first"] and shot.get("view", {}).get("size") == "detail"


def shown_before(shots):
    """For each shot, how many of its first frames show once more what a shot before it has shown. Their sounds have been heard already."""
    out, seed, until = [], None, 0
    for shot in shots:
        take = shot.get("take") or {"first": 0}
        same = "take" in shot and shot["seed"] == seed  # all pictures of one action have one seed
        out.append(max(0, until - take["first"]) if same else 0)
        until = max(until if same else 0, take["first"] + shot["frames"])
        seed = shot["seed"]
    return out


def cues(shot, reactions, setting=None, spoken=None):
    """Frame offsets are relative to the shot, including continuation and replay shots. spoken: the `lines` of the film, counted from this shot."""
    length = shot["frames"]
    spoken = lines([shot],shot.get("first_frame",0)) if spoken is None else spoken
    settings = shot.get("sfx", {})
    check_sfx(settings,length)
    mode = settings.get("mode","anime")
    if mode == "off" or not settings.get("level",1):
        return []
    focus = shot.get("focus_on") or next(iter(shot.get("focus",[])),None)
    result = [Cue(c["frame"],c["sound"],c.get("level",1),c.get("pan",0),"manual",focus)
              for c in settings.get("cues",[]) if c.get("level",1)]
    if mode == "manual":
        return result
    notes = shot.get("direction_notes",{})
    fx = set(shot["effects"])
    wet = bool(fx & {"rain","rain_slow"})
    world = notes.get("world",{})
    surface = (world.get("set") or setting or {}).get("surface")
    if surface=="water":
        wet = True
    floor = "wet_step" if wet else surface if surface in ("metal","wood","grass","sand","snow") else "step"
    marks = shot.get("marks",{})
    seen = set()

    def add(frame, sound, gain=1., who=None, source="acting", pan=None):
        frame = round(frame)
        if not 0 <= frame < length or (mode=="natural" and (sound in GRAPHIC or source=="picture" and sound!="dust")):
            return
        if sound in vocal.SOUNDS:
            return voice(frame,length,sound,gain,who,source=source)
        if sound == "inhale" and shot.get("audio") and who == shot.get("speaker",focus):
            return
        if pan is None:
            pan = max(-.72,min(.72,marks.get(who,{}).get("x",0)*.54))
        key = frame,sound,who
        if key not in seen:
            seen.add(key)
            result.append(Cue(frame,sound,gain,pan,source))

    def voice(start, until, sound, gain=1., who=None, how=None, source="acting"):
        """Somebody laughs or cries between two frames. Nobody does that and speaks at once, so the own line cuts it short or in two."""
        lasting, usual = sound in vocal.LASTING, vocal.SOUNDS[sound][1]*FPS
        parts = []
        for first,last in sorted((first-2,last+2) for name,first,last in spoken if name==who):
            if first < until and last > start:
                parts.append((start,first))
                start = last
        parts.append((start,until))
        for first,last in parts if lasting else parts[:1]:
            seconds = (last-first if lasting else min(last-first,usual))/FPS
            if 0 <= first < length and seconds >= (.6 if lasting else .45*usual/FPS) and (first,sound,who) not in seen:
                seen.add((first,sound,who))
                result.append(Cue(first,sound,gain,max(-.72,min(.72,marks.get(who,{}).get("x",0)*.54)),source,who,seconds,how))

    if shot.get("exchange"):
        for role, moment in (("giver",.42),("receiver",.55)):
            add(length*moment,"paper",.78,shot["exchange"][role],"prop")
    press = notes.get("press")
    if press:
        a, b, e = press["actor"],press["interrupted"],press["events"]
        if b:
            add(e["reach"]*.53,"heartbeat",.72,b)
            add(e["reach"],"cloth",.83,b)
            add(e["block"]-6,"rush",1.03,a)
            add(e["block"],"smack",.94,a,"contact",0)
            add(e["block"]+1,"rattle",.67,a)
            add(e["withdraw"]-6,"cloth",.86,b)
        add(e["grasp"]-10,"cloth",.8,a)
        add(e["grasp"],"grip",1,a,"contact",0)
        add(e["grasp"]+3,"peel",.57,a,"prop",0)
        add(e["lift"]-4,"resolve",.76,a)
        add(e["strike"]-5,"rush",1.14,a)
        add(e["strike"],"stamp",1.07,a,"contact",.09)
        add(e["strike"]+1,"paper",.84,a,"prop",.13)
        add(e["clear"]-5,"peel",.72,a,"prop",.08)
        add(min(length-4,e["clear"]+15),"wood",.61,a,"prop",0)
    shocks = 0
    for cut in notes.get("inserts",[]):
        who, mood, frame = cut["subject"],cut["reaction"],cut["start"]
        if mood == "shock":
            add(frame,("surprise","boing","pop","alarm")[shocks%4],.95,who,"reaction")
            voice(frame+1,frame+15,"gasp",1. if not shocks else .7,who)
            shocks += 1
        elif mood in ACCENTS:
            add(frame+round((cut["end"]-frame)*.32),ACCENTS[mood],.92,who,"reaction")
            if mood == "tears":  # heard a little before it is seen
                voice(max(0,frame-20),max(length,frame+16),"cry",.9,who)
    rescue = notes.get("rescue",{})
    phase = rescue.get("phase")
    helper, target = rescue.get("actor"),rescue.get("target")
    if phase=="slip":
        add(.08*length,"skid",1.12,target)
        add(.09*length,"splash" if wet else "gravel",1,target)
        add(.42*length,"heartbeat",.87,helper)
        add(.59*length,"inhale",.96,helper)
    elif phase=="reach":
        add(.12*length,"dash",.79,helper)
        for i, at in enumerate((.16,.45,.65,.81)):
            add(at*length,floor,1+i*.075,helper,"step",-.48+.16*i)
        add(.74*length,"cloth",1,helper)
    elif phase=="grip" or notes.get("timing"):
        sheet = notes["timing"]
        add(sheet["hands"]["reach"],"rush",.96,helper)
        add(sheet["hands"]["touch"],"smack",.89,helper,"contact",0)
        add(sheet["hands"]["close"],"grip",1.14,helper)
        add(sheet["fabric"]["compress"],"cloth",1.23,target)
        add(sheet["body"]["load"],"heartbeat",1.05,helper)
        add(sheet["hands"]["release"],"cloth",.58,helper)
    elif phase=="recovery":
        add(.16*length,"sigh",1.08,target)
        add(.5*length,"cloth",.69,helper)
    elif notes.get("performance") in ("catch","pin"):
        add(.27*length,"cloth",.8,focus)
        if notes["performance"]=="pin":
            add(.56*length,"click",1.13,focus)
            add(.58*length,"chime",.79,focus)
        else:
            add(.47*length,"smack",.71,focus)
            add(.53*length,"grip",.96,focus)
    elif notes.get("performance") in ("turn","cross"):
        add(.12*length,"cloth",.84,focus)
    if notes.get("prop")=="lantern":
        add(.32*length,"paper",.63,focus)
        add(.51*length,"rattle",.59,focus)
    if shot.get("camera")=="snap_zoom":
        add(0,"zoom",.78,focus,"camera")
    if "title_card" in fx:
        line = shot.get("audio")
        start = min(round(shot["line_start"]*FPS)+round(line["seconds"]*FPS)+14,length*2//3) if line else 0
        add(start,"title",.73,source="title")

    if breath(shot):
        for beat in range(2,length-6,12):
            add(beat,"heartbeat",.92,focus,"reaction",0)
    blows, falls = fight(shot,reactions)
    late = shot.get("take",{}).get("first",0)
    stops = [(b["moment"],entry_of(b["action"])["stop"]) for b in blows if b["hit"]]
    slow = slowed(in_order(shot["actions"]),blows)

    def screen(moment):
        frame = math.ceil(round(moment*FPS,4)) + sum(n for at,n in stops if at<moment)
        return (round(drawn(frame/FPS,slow)*FPS) if slow else frame)-late

    hits = [round(b["time"]*FPS) for b in blows if b["hit"] and 0 <= b["time"]*FPS < length]
    actions = sorted(in_order(shot["actions"]),key=lambda a:a["start"])
    def footstep(frame, actor, move, step):
        gain = {"sneak":.37,"run":1.17}.get(move,.84)
        # A pack of runners shouldn't produce a single overdriven footfall.
        if move == "run":
            gain /= max(1, sum(action["move"] == "run" for action in actions)) ** .5
        add(frame,floor,gain*(1 if step%2==0 else .85),actor,"motion")
        if step%2==0:
            add(frame+1,"cloth",gain*.46,actor,"motion")

    for frame, actor, move, step in shot.get("footsteps", []):
        footstep(frame,actor,move,step)
    whole = shot.get("take",{}).get("frames",length)/FPS
    for i,action in enumerate(actions):
        move, actor = action["move"],action["who"]
        entry = entry_of(action)
        start = action["start"]
        until = next((a["start"] for a in actions[i+1:] if a["who"]==actor),whole)
        until = min(until,whole)
        how = action.get("how") or {}
        if "seconds" in how:
            until = min(until,start+how["seconds"])
        if until<=start:
            continue
        def at(offset, name, level=1.):
            if start+offset < until:
                add(screen(start+offset),name,level,actor,"motion")
        if move in VOICED:
            sound, late_by = VOICED[move]
            ends = until if entry.get("stay") or entry.get("loop") else min(until,start+entry["seconds"])
            if how.get("moving"):  # it goes on from the shot before
                late_by = 0
            if start+late_by < ends:
                voice(screen(start+late_by),screen(ends),sound,1.,actor,how.get("manner"),"motion")
            if sound == "cheer" and entry.get("mouth") == "laugh":  # after the cheer the mouth in the picture goes on laughing, seven beats later
                voice(screen(start+7/vocal.FLUTTER),screen(ends),"laugh",.85,actor,how.get("manner"),"motion")
        if "gait" in entry and "footsteps" not in shot:
            # Sample the rig's gait phase so a slower stride also moves the heel sound.
            gait = Part("stand",1,until)
            gait.add(move,start,action.get("how"),metres=how.get("metres"),seconds=how.get("seconds"))
            for t,step in gait.footfalls(0):
                if start + t < until:
                    footstep(screen(start+t),actor,move,step)
        flights = entry.get("flights",[])
        if entry.get("flight"):
            flights = [(0,*entry["flight"])]
        for _,off,down,*_ in flights:
            at(max(0,off-.095),"leap",.92)
            at(down,"land",.89)
            if wet:
                at(down,"splash",.68)
        if entry.get("contact") and not entry.get("touch"):
            if not action.get("target"):
                at(max(0,entry["contact"]-.15),"slash" if move in BLADE else "rush")
            continue
        if move in ("hit_light","hit_heavy") and not any(abs(start-b["moment"])<.4 for b in blows):
            at(0,"punch",.67 if move=="hit_light" else 1)
        if move in ACTING:
            name = ACTING[move]
            moment = next((entry[k] for k in ("contact","release","takes") if k in entry),entry["seconds"]*.28)
            if move=="power_up":
                moment = 0.
            times = entry.get("snaps") or [moment]
            repeats = math.ceil((until-start)/entry["seconds"]) if entry.get("loop") else 1
            for repeat in range(repeats):
                for t in times:
                    at(repeat*entry["seconds"]+t,name,.6 if name in ("cloth","smack","stamp") else .84)
            if move=="power_up":
                at(0,"electric",.56)
    for blow in blows:
        victim = blow["action"].get("target")
        hurt = blow["reaction"] or next((a["move"] for a in actions if a["who"]==victim and abs(a["start"]-blow["moment"])<.4 and a["move"] in HURT),None)
        if blow["hit"] and blow["answer"]!="block" and hurt in HURT:
            frame = round(blow["time"]*FPS)+1
            voice(frame,frame+14,"ouch",HURT[hurt],victim,source="contact")
    # Tie picture effects to actual hits. A dodge gets air but never a false impact.
    line = round(shot.get("line_start",0)*FPS)
    for anchor in hits or ([] if blows else [0]):
        if "shock_ring" in fx:
            add(anchor,"shockwave",.65,source="picture")
        if hits and "impact_frame" in fx:
            add(anchor,"flash",.52,source="picture")
        if "shake_strong" in fx or "shake_light" in fx:
            add(anchor if hits else line,"rumble",.53 if "shake_strong" in fx else .21,source="picture")
        if "speed_lines" in fx:
            add(max(0,anchor-6),"dash",.65,source="picture")
    if "dust" in fx:
        landings = [round(t*FPS) for t in falls] or [c.frame for c in result if c.sound=="land"]
        for frame in landings or hits or [0]:
            add(frame,"dust",.91,source="picture")
    if "ground_break" in fx:
        for time in falls:
            frame = math.ceil(round(time*FPS, 4))
            add(frame, "rumble", .85, source="contact")
            add(frame, "gravel", 1.25, source="contact")
            add(frame+5, "gravel", .72, source="contact")
            add(frame+13, "gravel", .47, source="contact")
    if "energy_glow" in fx and not any(a["move"]=="power_up" for a in actions):
        add(line if shot.get("line") else 0,"charge",.83,source="picture")
    if not actions and not (press or rescue or notes.get("inserts") or notes.get("establish")):
        mood = shot.get("expressions",{}).get(focus) or shot.get("direction")
        accent = {"fear":"heartbeat","sad":"sigh","happy":"sparkle","confused":"doubt",
                  "angry":"gloom","shout":"alarm"}.get(mood)
        if accent:
            add(line + 2 if shot.get("audio") else length*.28, accent, .32 if shot.get("audio") else .65, focus)
    return sorted(result,key=lambda c:c.frame)


def ambience(track, shot, rng, setting):
    """Quiet beds and discrete detail leave room for foreground effects."""
    world = shot.get("direction_notes",{}).get("world",{})
    location = world.get("set") or setting
    if not location:
        return
    kind = world.get("kind","")
    place = location.get("name","").lower()
    n = len(track)
    t = np.arange(n)/RATE
    if "office" in place:
        detail, level, period = "tick",.26,1
    elif kind=="clock":
        detail, level, period = "tick",.43,1
    elif (kind=="street" or "city" in place) and not any(word in place for word in ("station","market")):
        detail, level, period = "traffic",.27,3.4
    elif "station" in place:
        detail, level, period = "train",.37,4
    elif "market" in place:
        detail, level, period = "crowd",.38,1.4
    elif kind=="canal" or "river" in place:
        detail, level, period = "waves",.25,1.6
    elif kind=="woods" or "forest" in place:
        detail, level, period = ("insects" if location.get("sun",0)<0 else "birds"),.24,2.4
    elif kind=="stage":
        detail, level, period = "crowd",.22,2.1
    else:
        detail, level, period = "wind",.18,1.6
    for channel in range(2):
        track[:,channel] += (.008+.002*np.sin(t*2.7+channel))*noise(rng,n,82,790,-.33)
    if "office" in place:
        track += (.009*np.sin(math.tau*99.6*t)*(.78+.22*np.sin(19*t)))[:,None]
    # A passing car or train should not restart with each camera cut.
    start = .17 if detail=="tick" else rng.uniform(.05,period)
    if shot.get("direction_notes",{}).get("establish"):
        start = .12
    for when in np.arange(start,n/RATE,period):
        wave = effect(detail,rng)
        first = int(when*RATE)
        size = min(n-first,len(wave))
        pan = rng.uniform(-.56,.56)
        track[first:first+size] += level*wave[:size,None]*np.array([1-pan,1+pan])
    fade = min(n//2,RATE//10)
    track[:fade] *= np.linspace(0,1,fade)[:,None]
    track[-fade:] *= np.linspace(1,0,fade)[:,None]


def stereo(job,reactions,count):
    track = np.zeros((count,2))
    voices = job.get("voices",{})
    for shot, again in zip(job["shots"], shown_before(job["shots"])):
        # What belongs to the new picture and not to the action is heard again.
        plan = [c for c in cues(shot,reactions,job.get("setting"),shot.get("spoken",lines(job["shots"],shot["first_frame"]))) if c.frame >= again or c.source in ("manual","camera","title")]
        settings = shot.get("sfx",{})
        mode, gain = settings.get("mode","anime"),settings.get("level",1)
        if mode=="off" or not gain:
            continue
        first = shot["first_frame"]*RATE//FPS
        samples = shot["frames"]*RATE//FPS
        bed = np.zeros((samples,2))
        automatic = gain*.72 if mode=="natural" else gain
        if mode!="manual":
            ambience(bed,shot,np.random.default_rng([shot["seed"],271]),job.get("setting"))
            if breath(shot):  # the world falls silent
                bed *= .35
        same = Counter()
        for cue in plan:
            key = cue.frame,cue.sound
            # A one-frame accent should not become a barrage when a crowd moves together.
            if same[key] >= 4 and cue.source!="manual":
                continue
            same[key] += 1
            rng = np.random.default_rng([shot["seed"],cue.frame,CUES.index(cue.sound),same[key]])
            wave = vocal.perform(cue.sound,rng,voices.get(cue.who,vocal.Voice()),cue.seconds,cue.how) if cue.sound in vocal.SOUNDS else effect(cue.sound,rng)
            at = cue.frame*RATE//FPS
            if cue.sound in ("stamp","smack","heartbeat","shockwave","surprise"):
                edge = max(0,at-4800)
                bed[edge:at] *= np.linspace(1,.22,at-edge)[:,None]
                size = min(samples-at,10560)
                bed[at:at+size] *= np.linspace(.22,1,size)[:,None]
            pan = cue.pan
            if cue.sound in SWEEP and cue.source!="manual":
                pan = np.linspace(-.52 if pan>=0 else .52,.52 if pan>=0 else -.52,len(wave))
            level = cue.level*(gain if cue.source=="manual" else automatic/math.sqrt(same[key]))
            for side,direction in enumerate((-1,1)):
                panned = wave*np.sqrt((1+direction*pan)*.5)*level
                for delay,scale in ((0,1),(.042+.017*side,.109),(.094-.013*side,.061),(.158+.027*side,.034)):
                    start = first+at+round(delay*RATE)
                    size = min(len(wave),count-start)
                    if size>0:
                        track[start:start+size,side] += scale*panned[:size]
        track[first:first+samples] += bed*automatic
    return track

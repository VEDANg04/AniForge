"""Frame schedules shared by the local director and Blender. Positions are zero-based."""

from math import floor

APPROACHES = {
    "drawn": "Hand-drawn",
    "stylized": "Stylized 3D",
    "hybrid": "Cinematic hybrid",
}


def staging_sources(notes):
    """Earlier solves needed for this shot, in stable order even with a shared landing."""
    sources = tuple(notes.get("rubble_from", ()))
    marks = notes.get("positions_from")
    return sources + (marks,) if marks and marks not in sources else sources


def render_batches(job):
    """Partition long HD director renders at shot boundaries, in story order.

    The timeline and all of its dependencies stay in the original job. Each
    process only limits which of the requested shots it draws.
    """
    wanted = set(job["render"])
    shots = [s for s in job["shots"] if s["id"] in wanted]
    if (job["mode"] == "still" or job["resolution"][0] < 1920
            or not all("direction_notes" in s for s in shots)):
        return [wanted]
    batches, count = [set()], 0
    for shot in sorted(shots, key=lambda s: s.get("story_time", 0)):
        # Release EEVEE and baked drawing data about every ten seconds.
        if count and count + shot["frames"] > 240:
            batches.append(set())
            count = 0
        batches[-1].add(shot["id"])
        count += shot["frames"]
    return batches

# These are elapsed seconds relative to contact, measured at normal action speed.
WRIST_BEATS = {
    "gaze": (("find", -.57), ("soften", .67)),
    "body": (("anticipate", -.45), ("extend", -.28), ("load", .10), ("recover", .51)),
    "mouth": (("inhale", -.40), ("exhale", .63)),
    "hands": (("reach", -.33), ("touch", 0), ("close", .13), ("settle", .28), ("release", .73)),
    "hair": (("lag", .14), ("rest", .62)),
    "fabric": (("compress", .14), ("relax", .62)),
    "effects": (("accent", 0), ("fade", .15)),
    "camera": (("follow", -.28), ("hold", 0), ("ease", .49)),
}


def wrist_sheet(frames):
    """Place a short action inside the available duration, leaving the ends readable."""
    last = frames - 1
    contact = min(23, last // 2)
    scale = min(24., contact / .58, (last - contact) / .74)
    return {
        track: {event: min(last, max(0, contact + round(offset * scale))) for event, offset in beats}
        for track, beats in WRIST_BEATS.items()
    }


def check_sheet(sheet, frames):
    if not isinstance(sheet, dict) or set(sheet) != set(WRIST_BEATS):
        raise ValueError("The wrist timing sheet needs all eight tracks.")
    for track, beats in WRIST_BEATS.items():
        events = sheet[track]
        if not isinstance(events, dict) or set(events) != {event for event, _ in beats}:
            raise ValueError(f"Check the events in the {track} timing track.")
        values = [events[event] for event, _ in beats]
        if any(type(n) is not int or not 0 <= n < frames for n in values) or values != sorted(values):
            raise ValueError(f"Use ordered frame offsets from 0 to {frames-1} in {track}.")
    hand = sheet["hands"]
    if not hand["reach"] < hand["touch"] < hand["close"] < hand["release"]:
        raise ValueError("Leave time for the approach, closure and release.")
    if not sheet["gaze"]["find"] <= sheet["body"]["anticipate"] <= hand["reach"]:
        raise ValueError("Gaze and anticipation must precede the reach.")
    if not hand["touch"] <= sheet["body"]["load"] < sheet["body"]["recover"]:
        raise ValueError("Load and recovery must follow contact.")


def retime_sheet(sheet, old, new):
    return {track: {event: round(n * (new - 1) / (old - 1)) for event, n in events.items()}
            for track, events in sheet.items()}


def ramp(n, start, end):
    if end <= start:
        return float(n >= end)
    t = min(1., max(0., (n - start) / (end - start)))
    return t * t * (3 - 2 * t)


def panel_frames(shot):
    count = shot["frames"]
    return (1, count // 2 + 1, count)


def rendered_frames(shot):
    return panel_frames(shot) if shot.get("board") and not shot.get("motion") else range(1, shot["frames"] + 1)


def exposure(number, approach, sheet):
    if approach != "drawn":
        return number
    if sheet:
        hands = sheet["hands"]
        if hands["reach"] <= number <= hands["settle"]:
            return number
    # Shoot held poses on twos, with independently animated features at full rate.
    return floor(number / 2) * 2


def retime_tracks(shot, old, new):
    """Retime poses by their first and last frames, cuts by their half-open boundaries."""
    if old == new:
        return
    if "timing" in shot:
        shot["timing"] = retime_sheet(shot["timing"], old, new)
    if "press" in shot:
        events = shot["press"]["events"]
        for key, n in events.items():
            events[key] = round(n * (new - 1) / (old - 1))
    for cue in shot.get("sfx", {}).get("cues", []):
        cue["frame"] = round(cue["frame"] * (new - 1) / (old - 1))
    for cut in shot.get("inserts", []):
        for key in ("start", "end"):
            cut[key] = round(cut[key] * new / old)


def check_inserts(shot):
    cuts = shot.get("inserts", [])
    if not isinstance(cuts, list):
        raise ValueError("Use a list of camera inserts.")
    previous = 0
    for cut in cuts:
        if (not isinstance(cut, dict) or set(cut) != {"start", "end", "subject", "reaction"}
                or cut["subject"] not in shot["visible"]
                or cut["reaction"] not in ("hold", "shock", "doubt", "smile", "tears", "resolve")
                or any(type(cut[k]) is not int for k in ("start", "end"))
                or not previous <= cut["start"] < cut["end"] <= shot["frames"]):
            raise ValueError("Use ordered, non-overlapping inserts with visible subjects and valid reactions.")
        previous = cut["end"]

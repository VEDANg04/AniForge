"""One render receipt for Blender, the screenplay and storyboard review."""
import hashlib
import json

try:
    from .timing import rendered_frames
except ImportError:  # Blender imports shared files as top-level modules
    from timing import rendered_frames


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_record(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
    temporary.replace(path)


def verified_frames(place, shot, moves):
    """Check the full render key and each image, even after interrupted assembly."""
    try:
        index = json.loads((place / "frames.json").read_text(encoding="utf-8"))
        if index["key"] != shot["key"] or index["moves"] != moves:
            return {}
        hashes = index["images"]
        valid = {}
        for number in rendered_frames(shot):
            file = place / f"{number:04d}.png"
            if file.name in hashes and file.is_file() and fingerprint(file) == hashes[file.name]:
                valid[file.name] = hashes[file.name]
        return valid
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {}


def receipt(place, shot, moves):
    """Metadata, editable take and geometry must be from this exact set of drawings."""
    try:
        data = json.loads((place / "done.json").read_text(encoding="utf-8"))
        seal = data.pop("digest")
        if (data["key"] != shot["key"] or data["moves"] != moves or data["frames"] != shot["frames"]
                or hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest() != seal
                or fingerprint(place / "frames.json") != data["index"]
                or not isinstance(data["footsteps"], (dict, list))):
            return None
        if "direction_notes" in shot:
            for name in ("take.blend", "checks.json"):
                if fingerprint(place / name) != data[name]:
                    return None
        return data
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def completed(place, shot, moves):
    data = receipt(place, shot, moves)
    if data and len(verified_frames(place, shot, moves)) == len(rendered_frames(shot)):
        return data
    return None


def finish_shot(place, shot, moves, *, footsteps, debris, positions):
    data = dict(frames=shot["frames"], moves=moves, key=shot["key"], index=fingerprint(place / "frames.json"),
                footsteps=footsteps, debris=debris, positions=positions)
    if "direction_notes" in shot:
        for name in ("take.blend", "checks.json"):
            data[name] = fingerprint(place / name)
    data["digest"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    write_record(place / "done.json", data)

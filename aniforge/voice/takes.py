"""One new version of one spoken line: voice, word check and mouth."""

import uuid

from ..config import write_json
from ..sarvam.director import cast_voice
from ..shared.cues import LOCAL, parse, reading
from ..shared.formats import FPS
from ..shared.job import digest
from ..shared.vocal import voice_of
from .effects import PEOPLE, add_effect
from .mouth import SHAPES, mouth_track
from .words import compare

MAX_TAKES = 3


def voice_for(sarvam, character):
    """The character's own voice for the current voice model. The first one that fits the language and the body is the default."""
    choices = sarvam.voice.voices.get(character["language"], [])
    if "id" in character:
        saved = available_cast(character, sarvam.voice)
        if saved:
            return saved["speaker"]
    else:
        # Legacy unassigned role previews have no actor identity.
        chosen = character.get("voices", {}).get(sarvam.voice.name)
        if chosen in choices:
            return chosen
    if not choices:
        raise ValueError(f"There is no voice for {character['name']}'s language yet.")
    source = character.get("source") or {}
    body = source.get("parts", {}).get("body") or {"woman": "female", "girl": "female", "man": "male", "boy": "male"}.get(source.get("design", {}).get("body"))
    return next((voice for voice in choices if body and sarvam.voice.bodies.get(voice) == body), choices[0])


def casting_key(character, model):
    return digest([character.get("id"), character["language"], model])


def saved_voice(character, model):
    key = casting_key(character, model)
    if key in character.get("casts", {}):
        return character["casts"][key]
    cast = character.get("cast", {})
    old_key = digest([model, character["language"], character.get("description", ""), character.get("voice_brief", "")])
    if cast.get("key") in (key, old_key):
        return {**cast, "key": key}
    speaker = character.get("voices", {}).get(model)
    if speaker and not character.get("casts"):
        return dict(key=key, speaker=speaker, pitch=0, pace=1)
    return None


def available_cast(character, model):
    saved = saved_voice(character, model.name)
    options = model.voices.get(character["language"], [])
    if saved and saved["speaker"] in options:
        return saved
    previous = character.get("cast") or next(iter(character.get("casts", {}).values()), None)
    if (not saved and previous and previous.get("model") == model.name and previous["speaker"] in options
            and previous["speaker"] not in character.get("rejected_voices", {}).get(casting_key(character, model.name), [])):
        return dict(previous, key=casting_key(character, model.name), language=character["language"])
    if saved or previous:
        raise ValueError(f"{character['name']} needs an approved replacement sample on Characters for this language and model.")
    return None


SAMPLES = {"en-IN": "I will meet you at the station.", "hi-IN": "हम स्टेशन पर मिलेंगे।", "mr-IN": "आपण स्टेशनवर भेटू.",
           "ta-IN": "நாம் நிலையத்தில் சந்திப்போம்.", "te-IN": "మనం స్టేషన్‌లో కలుద్దాం.", "bn-IN": "আমরা স্টেশনে দেখা করব।",
           "gu-IN": "આપણે સ્ટેશન પર મળીશું.", "kn-IN": "ನಾವು ನಿಲ್ದಾಣದಲ್ಲಿ ಭೇಟಿಯಾಗೋಣ.", "ml-IN": "നമുക്ക് സ്റ്റേഷനിൽ കാണാം.",
           "od-IN": "ଆମେ ଷ୍ଟେସନରେ ଭେଟିବା।", "pa-IN": "ਅਸੀਂ ਸਟੇਸ਼ਨ ਉੱਤੇ ਮਿਲਾਂਗੇ।"}


def audition(sarvam, folder, actor):
    model, language = sarvam.voice.name, actor["language"]
    key = casting_key(actor, model)
    skip = list(actor.get("rejected_voices", {}).get(key, []))
    saved = saved_voice(actor, model)
    original = saved or actor.get("cast")
    if original and original.get("model", model) == model:
        skip.append(original["speaker"])
    if not set(sarvam.voice.voices.get(language, [])) - set(skip):
        raise ValueError("No unreviewed replacement voice is available for this language.")
    cast = cast_voice(sarvam, actor, skip)
    name = f"audio/sample_{uuid.uuid4().hex}.wav"
    path = folder / name
    path.parent.mkdir(exist_ok=True)
    sarvam.speak(SAMPLES[language], language, cast["speaker"], "neutral", None, .6, path, "app", performance=cast)
    return dict(file=name, cast=dict(cast, model=model, language=language, key=key), brief=actor.get("voice_brief", ""))


def resolve_sample(actor, sample, accept, model):
    cast = sample["cast"]
    key = casting_key(actor, model.name)
    if (actor.get("audition") != sample or cast["key"] != key or sample["brief"] != actor.get("voice_brief", "")
            or cast["speaker"] not in model.voices.get(actor["language"], [])):
        raise ValueError("The voice or language changed. Request a new sample.")
    updated = dict(actor)
    updated.pop("audition")
    if accept:
        updated.update(cast=cast, casts={**actor.get("casts", {}), key: cast})
    else:
        rejected = actor.get("rejected_voices", {})
        updated["rejected_voices"] = {**rejected, key: [*rejected.get(key, []), cast["speaker"]]}
    return updated


def _speak(sarvam, path, project, line, delivery, strength, casts):
    character = next(c for c in project["characters"] if c["id"] == line["who"])
    purpose = "film" if project.get("main_film") else "app"
    model = sarvam.voice.name
    casts = {} if casts is None else casts
    key = casting_key(character, model)
    cast = available_cast(character, sarvam.voice) or casts.get(key)
    if not cast:
        taken = [c["cast"]["speaker"] for c in project["characters"] if c.get("cast") and c != character]
        cast = cast_voice(sarvam, character, taken + [c["speaker"] for c in casts.values()])
    cast = dict(cast, key=key, language=character["language"], model=model)
    casts[key] = cast
    used = sarvam.speak(delivery.words, character["language"], cast["speaker"], line["direction"],
                        None if delivery.effect else line["sound"], strength, path, purpose,
                        **({"performance": cast} if cast["pitch"] or cast["pace"] != 1 else {}))
    used["cast"] = {**cast, "key": key}
    used["voice_brief"] = character.get("voice_brief", "")
    # The voice is already paid for, so it is kept even if the word check cannot run.
    try:
        heard, _ = sarvam.listen(path, character["language"], purpose=purpose)
        check = {"heard": heard, **compare(delivery.words, heard)}
    except RuntimeError as error:
        check = {"heard": None, "ok": None, "problem": str(error)}
    return used, check


def make_take(sarvam, folder, project, line_id, casts=None):
    line = next(l for l in project["lines"] if l["id"] == line_id)
    strength = next((shot.get("strength", 0.6) for shot in project["shots"] if shot.get("line") == line_id), 0.6)
    take_id = uuid.uuid4().hex[:8]
    name = f"audio/{line_id}_{take_id}.wav"
    path = folder / name
    delivery = reading(line)
    if not delivery.words and not delivery.effect:
        raise ValueError(f"{line_id}: enter dialogue or a sound such as [growl].")
    if delivery.effect and parse(delivery.words).effect:
        raise ValueError(f"{line_id}: place one vocal effect per line so the cue isn't read aloud.")
    if delivery.words:
        used, check = _speak(sarvam, path, project, line, delivery, strength, casts)
        track = mouth_track(path, delivery.words)
    else:
        used, check = dict(model="Local effect", speaker=""), dict(ok=None, heard=None)
        track = dict(fps=FPS, shapes={s: [] for s in SHAPES})
    if delivery.effect:
        used["effect"] = delivery.effect
    elif line["sound"] and line["sound"] not in LOCAL and line["sound"] not in sarvam.voice.sounds:
        delivery = delivery._replace(effect=line["sound"])  # this voice model cannot laugh or cough
    if delivery.effect:
        seed = int(digest([project["seed"], line["who"], line_id])[:8], 16)
        person = next(c for c in project["characters"] if c["id"] == line["who"])
        used["seconds"] = add_effect(path, delivery, strength, seed, track, voice_of(person.get("source")))
    mouth = f"mouth/{line_id}_{take_id}.json"
    write_json(folder / mouth, track)
    return {"id": take_id, "file": name, "mouth": mouth, **used, "check": check, "said": said(line),
            "audio_digest": digest(path.read_bytes()), "mouth_digest": digest((folder / mouth).read_bytes())}


def said(line):
    """What a take was made from. A take whose value differs belongs to older words or another direction."""
    fields = [line["text"], line["direction"], line["sound"], line["who"]]
    if effect := reading(line).effect:
        fields.append("local-effect-v2" if effect in PEOPLE else "local-effect-v1")
    return digest(fields)[:12]

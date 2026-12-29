"""How a voice direction becomes a request, for the public Flash model and for the private preview model."""

import json
from typing import get_args

from sarvamai.types.text_to_speech_speaker import TextToSpeechSpeaker

from .. import config
from ..shared.cues import LOCAL
from ..shared.formats import CATALOGUE, LANGUAGES, is_number

FLASH_MODEL = "bulbul:v4-flash"
FLASH_CREDITS = 2.0  # per 1,000 characters

# Flash has no documented emotion tags, so it gets none. (pace, pitch, loudness, temperature) at full strength.
# These are starting values chosen by reasoning, to be tuned by ear after the pilot.
FLASH = {
    "neutral": (1.00, 0.00, 1.0, 0.6), "whisper": (0.85, -0.10, 0.4, 0.5), "angry": (1.12, -0.12, 1.7, 0.9), "shout": (1.10, 0.20, 2.3, 1.0),
    "sad": (0.80, -0.15, 0.8, 0.8), "fear": (1.20, 0.20, 0.9, 1.0), "confused": (0.92, 0.12, 1.0, 0.8), "happy": (1.08, 0.15, 1.2, 0.9),
}
# Sarvam names no Flash voice for Malayalam and Odia, and no clear woman's voice for Punjabi and Tamil.
FLASH_VOICES = {
    "hi-IN": ["ishita_hi_social", "simran_hi_social_excited", "sanchita_hi_social", "shubh_hi_stories_dramatic", "advait_hi_character", "mukul_hi_suspense"],
    "mr-IN": ["mukul_mr_stories", "soham_mr_narration", "nilesh_mr_conversation", "rupali_mr_stories", "ishita_mr_conversational", "neha_mr_narration"],
    "en-IN": ["ishita_en_social", "simran_en_conversation", "sanchita_en_social", "shubh_en_narration", "varun_en_suspense", "rustom_en_suspense"],
    "bn-IN": ["roopa_bn_conversational", "bimal_bn_suspense"],
    "gu-IN": ["pooja_gu_conversational", "pooja_gu_customer", "bhavik_gu_conversation"],
    "kn-IN": ["chaitra_kn_conversation", "suchitra_kn_narration", "chetan_kn_conversation"],
    "pa-IN": ["harpreet_pa_narration", "jaspal_pa_banking"],
    "ta-IN": ["vijay_ta_narration", "gokul_ta_narration", "aravind_ta_ads"],
    "te-IN": ["kavitha_te_conversation", "pooja_te_conversation", "tarun_te_narration"],
}
AUDITION_VOICES = {voice for voices in FLASH_VOICES.values() for voice in voices}
# The original audition order above stays stable. Discover new personas in the installed SDK.
for group in get_args(TextToSpeechSpeaker):
    for speaker in get_args(group):
        fields = speaker.split("_")
        if len(fields) < 3:
            continue
        code = {"or": "od", "enhi": "hi"}.get(fields[1], fields[1]) + "-IN"
        if code in LANGUAGES and speaker not in FLASH_VOICES.setdefault(code, []):
            FLASH_VOICES[code].append(speaker)

# By the measured pitch of real clips.
FLASH_WOMEN = {"ishita_hi_social", "simran_hi_social_excited", "sanchita_hi_social", "rupali_mr_stories", "ishita_mr_conversational", "neha_mr_narration",
               "ishita_en_social", "simran_en_conversation", "sanchita_en_social", "roopa_bn_conversational", "pooja_gu_conversational", "pooja_gu_customer",
               "chaitra_kn_conversation", "suchitra_kn_narration", "kavitha_te_conversation", "pooja_te_conversation"}


class VoiceModel:
    bodies = {}  # voice: the body from the parts list that it fits. Empty when that is not known.
    sounds = {}  # what the model can perform by itself, such as a laugh. The app makes the others
    extra_parameters = {}
    private_strings = ()

    def __init__(self, name, model, credits, voices):
        self.name, self.model, self.credits, self.voices = name, model, credits, voices

    def describe(self, speaker):
        return speaker.replace("_", " ")


    def label(self, voice):
        """For people: sanchita_hi_social becomes "Sanchita (woman, social)"."""
        name, _, rest = voice.partition("_")
        if voice in getattr(self, "_real", {}):
            return f"Voice {rest}"
        style = rest.partition("_")[2].replace("_", " ")
        about = [{"female": "woman", "male": "man"}.get(self.bodies.get(voice), ""), style]
        return f"{name.capitalize()} ({', '.join(filter(None, about))})"

    def cost(self, text):
        return None if self.credits is None else len(text) * self.credits / 1000


class Flash(VoiceModel):
    bodies = {voice: "female" if voice in FLASH_WOMEN else "male" for voice in AUDITION_VOICES}

    def __init__(self):
        super().__init__("Bulbul v4 Flash", FLASH_MODEL, FLASH_CREDITS, FLASH_VOICES)

    def request(self, text, language, speaker, direction, sound, strength):
        """Strength moves each value from normal (0) to the full direction (1)."""
        settings = {}
        for key, normal, full in zip(("pace", "pitch", "loudness", "temperature"), FLASH["neutral"], FLASH[direction]):
            settings[key] = round(normal + (full - normal) * strength, 3)
        return {"text": text, "language_code": language, "speaker": speaker, "model": self.model, **settings}


# The preview model acts from its tags, but plays a whisper as loud as a shout: 2.4 dB apart, measured in 64 clips. At full strength.
PREVIEW_LOUDNESS = {"whisper": .45, "sad": .75, "fear": .9, "happy": 1.15, "angry": 1.4, "shout": 1.8}
PREVIEW_LIMIT = 1024 * 1024


def read_preview(path=None):
    path = path or config.PREVIEW_FILE
    if not path.exists():
        raise ValueError(f"Use Settings → Preview voices to create or import preview.local.json.\nExpected file: {path}")
    with path.open("rb") as source:
        raw = source.read(PREVIEW_LIMIT + 1)
    if len(raw) > PREVIEW_LIMIT:
        raise ValueError("Choose a preview JSON file up to 1 MiB.")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
        json.dumps(data, allow_nan=False, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise ValueError("Invalid preview file. Choose a valid UTF-8 JSON file.") from None
    if not isinstance(data, dict):
        raise ValueError("The preview file must contain a JSON object.")
    return data


def validate_preview(data):
    """Validate imported files and manual edits before they can replace a working setup."""
    def identifier(value):
        return isinstance(value, str) and bool(value.strip()) and value == value.strip()

    if not identifier(data.get("model")):
        raise ValueError("Enter the preview model ID from Sarvam.")
    voices = data.get("voices")
    if not isinstance(voices, dict) or not voices:
        raise ValueError("Enter at least one speaker ID for a supported language.")
    for code, speakers in voices.items():
        if code not in LANGUAGES or not isinstance(speakers, list) or not speakers or not all(map(identifier, speakers)):
            raise ValueError("Each language needs a supported code and a list of speaker IDs.")
    for field, tags in (("directions", CATALOGUE["directions"]), ("sounds", set(CATALOGUE["sounds"]) - LOCAL)):
        values = data.get(field)
        if not isinstance(values, dict) or any(not isinstance(values.get(k), str) or "{text}" not in values[k] for k in tags):
            raise ValueError(f"Preview {field} need a {{text}} template for each of {', '.join(sorted(tags))}.")
    for field in ("descriptions", "bodies"):
        values = data.get(field, {})
        if not isinstance(values, dict) or not all(isinstance(v, str) for v in values.values()):
            raise ValueError(f"Invalid preview {field}. Use text values for each speaker.")
    secrets = data.get("secret_strings", [])
    if not isinstance(secrets, list) or not all(isinstance(v, str) for v in secrets):
        raise ValueError("Preview secret_strings must be a list of strings.")
    if not isinstance(data.get("extra_parameters", {}), dict) or not identifier(data.get("display_name", "Preview")):
        raise ValueError("Check the preview display name and extra parameters.")
    for values in (data, data.get("extra_parameters", {})):
        fields = {k.lower().replace("-", "_") for k in values}
        if fields & {"api_key", "sarvam_api_key", "api_subscription_key", "authorization"}:
            raise ValueError("Remove credentials from the preview file. Save your API key separately in Settings.")
    rate = data.get("credits_per_1000_characters")
    if rate is None and data.get("account_billing") is True:
        return
    if not is_number(rate) or not 0 < rate < 1e9:
        raise ValueError("Enter a positive preview price in credits per 1,000 characters.")


def basic_preview(model, voices, rate):
    """Start with plain speech. Only an imported guide can supply model-specific tags."""
    return dict(model=model, voices=voices, credits_per_1000_characters=rate, account_billing=rate is None,
                directions={k: "{text}" for k in CATALOGUE["directions"]},
                sounds={k: "{text}" for k in CATALOGUE["sounds"] if k not in LOCAL})


class Preview(VoiceModel):
    """Everything private comes from preview.local.json, so the code can be public."""

    def __init__(self, path=None):
        data = read_preview(path)
        validate_preview(data)
        rate = data.get("credits_per_1000_characters")
        # Projects and reports only ever see voice_1, voice_2 and so on. The real names stay in this file.
        self._real = {f"voice_{n}": name for n, name in enumerate(dict.fromkeys(v for names in data["voices"].values() for v in names), 1)}
        public = {name: alias for alias, name in self._real.items()}
        voices = {language: [public[v] for v in names] for language, names in data["voices"].items()}
        super().__init__("Sarvam's latest TTS model", data["model"], rate, voices)
        self.display_name = data.get("display_name", self.name)
        self.directions, self.sounds = data["directions"], data["sounds"]
        self.extra_parameters = data.get("extra_parameters", {})
        self.labels = data.get("descriptions", {})
        self.bodies = {public[name]: body for name, body in data.get("bodies", {}).items() if name in public}
        self.private_strings = [data["model"], *self._real.values(), *data.get("secret_strings", [])]

    def describe(self, speaker):
        return self.labels.get(self._real[speaker], speaker)

    def request(self, text, language, speaker, direction, sound, strength):
        """Tags carry the direction. The strength acts on the loudness, and on face, body and camera."""
        if sound and sound not in LOCAL:
            text = self.sounds[sound].replace("{text}", text)
        text = self.directions[direction].replace("{text}", text)
        if len(text) > 500:
            raise ValueError("Shorten this line. The preview limit is 500 characters including performance tags.")
        loudness = round(1 + (PREVIEW_LOUDNESS.get(direction, 1) - 1) * strength, 3)
        return {"text": text, "language_code": language, "speaker": self._real[speaker], "model": self.model, "loudness": loudness}


def load_voice_model(name):
    return Preview() if name == "preview" else Flash()

# Mayura dialogue translation

**Settings → Dialogue translation** controls new online screenplays and **Characters → Translate lines**. Choose Mayura v1 for short colloquial lines or Sarvam 105B for translation with story context. Direct locally stays offline. Choosing a translator does not change saved lines or create voice takes.

## Translation contract

- Use [POST /translate](https://docs.sarvam.ai/api-reference/text/translate-text) with model `mayura:v1`, English source, modern colloquial phrasing and spoken native script. Target the actor's language. Respect the 1,000-character request limit and the editor's 300-character final line limit.
- Preserve native quotations supplied to the screenplay writer. When re-dubbing, translate the saved English meaning. English and standalone vocal cues stay local. Restore a leading or trailing cue after translation. Keep acting directions, story knowledge, recordings and identifiers out of the Mayura payload.
- Reuse a translation for exact repeats within the same speaker's pass. Keep requests sequential to avoid bursts, duplicate charges and crossed replies. Charge through the existing ledger at the [pay-as-you-go rate](https://docs.sarvam.ai/api/getting-started/pricing) of ₹2 per 1,000 input characters. Check the account dashboard for actual billing.
- Reject missing, wrong-script, overlong or cue-bearing results before applying edits. An interrupted batch may include paid calls. Never automatically retry or silently switch providers. Undo a successful translation in the editor. For a provider outage, choose **Settings → Dialogue translation → Sarvam 105B** and explicitly run a new translation if desired.

## Verification

Run the following tests with the project development environment. They intercept SDK calls before they reach the network.

    python -m pytest tests/test_mayura.py tests/test_sarvam.py tests/test_series.py tests/test_vocal_effects.py -m "not blender"

Check the speaker, language, phrasing and cues in **Shots** before recording. The script check cannot distinguish languages that share a writing system, such as Hindi and Marathi.

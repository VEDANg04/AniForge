"""Settings: the Sarvam key, the voice model, where Blender is, and what has been spent."""

import json
from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QLineEdit, QVBoxLayout

from .. import config
from ..sarvam.budget import Ledger
from ..sarvam.client import MAYURA, TRANSLATORS, TRANSLATE_PER_1000
from ..sarvam.voices import load_voice_model
from .ui import Page, Panel, button, choose, combo, form, label, row


class SettingsPage(Page):
    def __init__(self, app):
        super().__init__(app, "Settings")
        area, column = self.scrolling()
        self.outer.addWidget(area)

        sarvam = Panel("Sarvam")
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setAccessibleName("Sarvam API key")
        self.key_state = label("", "soft")
        try:
            preview = json.loads(config.PREVIEW_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            preview = {}
        title = preview.get("display_name", "Sarvam's latest TTS model (needs preview access)") if isinstance(preview, dict) else ""
        self.voice = combo([("flash", "Bulbul v4 Flash"), ("preview", title)], self.pick_voice)
        self.billing = label("", "warning")
        fields = form()
        fields.addRow("API key", row(self.key, button("Save key", self.save_key), stretch=self.key))
        self.studio = QCheckBox("Use Token Factory for art, shots and optional tools")
        self.studio.clicked.connect(self.choose_studio)
        fields.addRow("Director", self.studio)
        fields.addRow("", label("Sarvam 105B writes and casts. GLM-5.3 Flash designs sets and characters. "
                                "DeepSeek V4.1 Flash plans and edits shots. Turn off to use 105B alone for planning. "
                                "Optional interviews, checks, searches and video reviews use credits only when sent.", "soft"))
        self.translator = combo(TRANSLATORS.items(), self.pick_translator)
        self.translator.setAccessibleName("Dialogue translation")
        fields.addRow("Dialogue translation", self.translator)
        fields.addRow("", label(f"Mayura translates spoken English into colloquial native script at ₹{TRANSLATE_PER_1000:g} per 1,000 characters. "
                                "Choose Sarvam 105B for translation with story context. Applies to new scripts and Translate lines.", "soft"))
        fields.addRow("Voice model", self.voice)
        self.rate = QLineEdit()
        self.rate.setPlaceholderText("Credits per 1,000 characters")
        self.rate.setAccessibleName("Preview credits per 1,000 characters")
        fields.addRow("", self.billing)
        fields.addRow("Preview price", row(self.rate, button("Save and use preview", self.save_price), stretch=self.rate))
        sarvam.box.addLayout(fields)
        sarvam.add(self.key_state)
        sarvam.add(label("What is sent to Sarvam: your recordings, your ideas and scripts, character descriptions, and the made voices when their words are checked. "
                         "Review still sends confirmed images to your chosen reviewer. The workshop sends references and generated views to GLM. "
                         "Online interviews, checks and searches send the text shown, which may include private memories. "
                         "Only the confirmed Kimi review sends an entire selected MP4, including audio and metadata. 3D files stay local.", "soft"))

        blender = Panel("Blender")
        self.path = QLineEdit()
        self.path.editingFinished.connect(self.save_path)
        self.path_state = label("", "soft")
        blender.add(row(self.path, button("Choose", self.browse), stretch=self.path), self.path_state)

        money = Panel("Credits")
        self.money = label()
        money.add(self.money, label("Counted by this app from Sarvam's price list. Compare it with the Sarvam dashboard.", "soft"))
        self.path.setAccessibleName("Blender executable")
        setup = QHBoxLayout()
        setup.setSpacing(16)
        resources = QVBoxLayout()
        resources.addWidget(blender)
        resources.addWidget(money)
        resources.addStretch()
        setup.addLayout(resources, 2)
        setup.addWidget(sarvam, 3)
        column.addLayout(setup)
        column.addStretch(1)

    def pick_translator(self):
        config.save_settings(translator=self.translator.currentData())
        self.app.forget_sarvam()
        self.app.refresh()

    def choose_studio(self):
        config.save_settings(studio_models=self.studio.isChecked())
        self.app.forget_sarvam()
        self.app.refresh()

    def save_key(self):
        try:
            if self.key.text().strip():
                config.save_api_key(self.key.text())
        except (ValueError, OSError) as error:
            return self.app.fail(error)
        self.key.clear()
        self.app.forget_sarvam()
        self.app.refresh()

    def save_price(self):
        try:
            data = json.loads(config.PREVIEW_FILE.read_text(encoding="utf-8"))
            rate = float(self.rate.text())
            if not 0 < rate < 1e9:
                raise ValueError("Enter a positive preview price.")
            config.write_json(config.PREVIEW_FILE, {**data, "credits_per_1000_characters": rate})
        except (ValueError, OSError) as error:
            return self.app.fail(error)
        choose(self.voice, "preview")
        self.pick_voice()

    def pick_voice(self):
        try:
            load_voice_model(self.voice.currentData())
        except (ValueError, KeyError, OSError) as error:
            self.refresh()
            return self.app.fail(error)
        config.save_settings(voice_model=self.voice.currentData())
        self.app.forget_sarvam()
        self.app.refresh()

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Where is Blender?")
        if path:
            inside = Path(path) / "Contents/MacOS/Blender"  # on a Mac the user picks Blender.app
            self.path.setText(str(inside if inside.is_file() else path))
            self.save_path()

    def save_path(self):
        if self.path.text().strip() != config.settings()["blender"]:
            config.save_settings(blender=self.path.text().strip())
        self.refresh()

    def refresh(self):
        settings, spent = config.settings(), Ledger().summary()
        self.key_state.setText("\u2713 A key is saved in the .env file on this computer." if config.api_key() else "No key yet. Paste yours above and press Save key. Samples open without one.")
        self.studio.setChecked(settings.get("studio_models", True))
        self.studio.setEnabled(not self.app.worker.busy)
        self.voice.setEnabled(not self.app.worker.busy)
        self.translator.setEnabled(not self.app.worker.busy)
        choose(self.translator, settings.get("translator", MAYURA))
        choose(self.voice, settings["voice_model"])
        if not self.rate.hasFocus():
            try:
                price = json.loads(config.PREVIEW_FILE.read_text(encoding="utf-8")).get("credits_per_1000_characters")
            except (OSError, ValueError, AttributeError):
                price = None
            self.rate.setText(str(price) if price else "")
        if not self.path.hasFocus():
            self.path.setText(settings["blender"])
        self.path_state.setText("Found." if Path(settings["blender"]).is_file() else f"Blender is not there. Install version {config.BLENDER_VERSION} from blender.org, or choose the program.")
        self.path_state.setStyleSheet("color: #8fe0a8" if Path(settings["blender"]).is_file() else "color: #ffab70")
        unpriced = spent["unpriced_characters"]
        self.billing.setText("Uses your Sarvam account credits. Until you enter the price, the local spending limit "
                             "cannot include preview speech. Check the Sarvam dashboard." if self.app.voice.credits is None else "")
        self.money.setText(f"Priced usage {spent['spent']:.2f} credits. Limit {spent['limit']:g}. "
                           f"{spent['film_reserve']:.0f} reserved for the main film."
                           + (f" Plus {unpriced} preview characters at an unknown rate." if unpriced else ""))

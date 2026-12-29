"""Settings: the Sarvam key, the voice model, where Blender is, and what has been spent."""

import json
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile, QUrl
from PySide6.QtGui import QDesktopServices, QTextOption
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLineEdit,
                               QMessageBox, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget)

from .. import config
from ..sarvam.budget import Ledger
from ..sarvam.client import MAYURA, TRANSLATORS, TRANSLATE_PER_1000
from ..sarvam.voices import FLASH_MODEL, PREVIEW_LIMIT, basic_preview, load_voice_model, read_preview, validate_preview
from ..shared.formats import LANGUAGES
from .ui import Page, Panel, button, choose, combo, form, label, row


def price(text):
    try:
        rate = float(text)
    except ValueError:
        rate = 0
    if not 0 < rate < 1e9:
        raise ValueError("Enter a positive price in credits per 1,000 characters.")
    return rate


class PreviewSetup(QDialog):
    """Create a private, plain-speech configuration without requiring a JSON editor."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Create preview.local.json")
        self.resize(560, 580)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Set up preview voices", "heading"))
        layout.addWidget(label("Use the exact model and speaker IDs from your Sarvam preview guide. "
                               "Save your API key separately in Settings. For custom acting tags, import a complete file instead.", "soft"))
        fields = form()
        self.model_id = QLineEdit()
        self.rate = QLineEdit()
        self.rate.setPlaceholderText("Credits per 1,000 characters")
        fields.addRow("Model ID", self.model_id)
        fields.addRow("Preview price", self.rate)
        layout.addLayout(fields)
        self.unpriced = QCheckBox("My rate is unknown. Exclude preview speech from the local limit.")
        self.unpriced.toggled.connect(self.rate.setDisabled)
        layout.addWidget(self.unpriced)
        layout.addWidget(label("Sarvam charges your account for speech. Creating this file uses no credits.", "soft"))
        layout.addWidget(label("Speaker IDs", "strong"))
        layout.addWidget(label("Fill at least one language. Separate multiple IDs with commas.", "soft"))
        area = QScrollArea()
        area.setWidgetResizable(True)
        content = QWidget()
        voices = form()
        self.speakers = {}
        for code, language in sorted(LANGUAGES.items(), key=lambda pair: pair[1]):
            field = self.speakers[code] = QLineEdit()
            field.setAccessibleName(f"{language} speaker IDs")
            voices.addRow(language, field)
        content.setLayout(voices)
        area.setWidget(content)
        layout.addWidget(area, 1)
        self.problem = label("", "warning")
        layout.addWidget(self.problem)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.addButton("Save file", QDialogButtonBox.ButtonRole.AcceptRole).setProperty("role", "main")
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def save(self):
        voices = {code: [v.strip() for v in field.text().split(",")]
                  for code, field in self.speakers.items() if field.text().strip()}
        try:
            rate = None if self.unpriced.isChecked() else price(self.rate.text())
            if self.parent().install_preview(basic_preview(self.model_id.text().strip(), voices, rate)):
                self.accept()
        except (ValueError, OSError) as error:
            self.problem.setText(str(error))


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
        self.voice = combo([("flash", "Bulbul v4 Flash"), ("preview", "Sarvam preview")], self.pick_voice)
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
        self.save_rate = button("Save and use preview", self.save_price)
        fields.addRow("Preview price", row(self.rate, self.save_rate, stretch=self.rate))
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
        preview = Panel("Preview voices")
        self.preview_state = label()
        self.preview_path = QPlainTextEdit(str(config.PREVIEW_FILE))
        self.preview_path.setReadOnly(True)
        self.preview_path.setWordWrapMode(QTextOption.WrapMode.WrapAnywhere)
        self.preview_path.setFixedHeight(self.preview_path.fontMetrics().lineSpacing() * 2 + 26)
        self.preview_path.setTabChangesFocus(True)
        self.preview_path.setAccessibleName("Preview file location")
        self.preview_path.setToolTip(str(config.PREVIEW_FILE))
        preview.add(self.preview_state,
                    row(button("Create file…", self.create_preview), button("Import file…", self.import_preview)),
                    label("Private file location", "soft"), self.preview_path,
                    row(button("Open folder", self.open_preview_folder), button("Check again", self.reload_preview)))
        setup = QHBoxLayout()
        setup.setSpacing(16)
        resources = QVBoxLayout()
        resources.addWidget(blender)
        resources.addWidget(preview)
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

    def open_preview_folder(self):
        folder = config.PREVIEW_FILE.parent
        try:
            folder.mkdir(parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder.resolve()))):
                self.app.fail(f"Open this folder manually:\n{folder}")
        except OSError as error:
            self.app.fail(error)

    def reload_preview(self):
        self.app.forget_sarvam()
        self.app.refresh()

    def create_preview(self):
        PreviewSetup(self).exec()

    def import_preview(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import preview voices", "", "JSON files (*.json)")
        if path:
            try:
                self.install_preview(read_preview(Path(path)))
            except (ValueError, OSError) as error:
                self.app.fail(error)

    def install_preview(self, data):
        validate_preview(data)
        if data["model"] == FLASH_MODEL:
            raise ValueError("This is the public Flash model. Use the preview model and speaker IDs from Sarvam.")
        key = config.api_key()
        if key and (key == data["model"] or any(key in ids for ids in data["voices"].values())):
            raise ValueError("Use the model and speaker IDs from Sarvam. Keep your API key in Settings.")
        target = config.PREVIEW_FILE
        if target.exists() and QMessageBox.question(
                self, "Replace preview voices?", "Replace the current preview.local.json? This can change the voices assigned to existing characters.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return False
        self.write_preview(data)
        self.reload_preview()
        return True

    @staticmethod
    def write_preview(data):
        target = config.PREVIEW_FILE
        body = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
        if len(body) > PREVIEW_LIMIT:
            raise ValueError("The formatted preview file exceeds 1 MiB.")
        target.parent.mkdir(parents=True, exist_ok=True)
        output = QSaveFile(str(target))
        if not output.open(QIODevice.OpenModeFlag.WriteOnly) or output.write(body) != len(body) or not output.commit():
            raise OSError(f"Could not save {target}. {output.errorString()}")

    def save_price(self):
        try:
            data = read_preview()
            data["credits_per_1000_characters"] = price(self.rate.text())
            validate_preview(data)
            self.write_preview(data)
        except (ValueError, OSError) as error:
            return self.app.fail(error)
        choose(self.voice, "preview")
        self.pick_voice()

    def pick_voice(self):
        try:
            load_voice_model(self.voice.currentData())
            config.save_settings(voice_model=self.voice.currentData())
        except (ValueError, KeyError, OSError) as error:
            self.refresh()
            return self.app.fail(error)
        self.reload_preview()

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
        self.refresh_preview(settings["voice_model"])
        if not self.path.hasFocus():
            self.path.setText(settings["blender"])
        self.path_state.setText("Found." if Path(settings["blender"]).is_file() else f"Blender is not there. Install version {config.BLENDER_VERSION} from blender.org, or choose the program.")
        self.path_state.setStyleSheet("color: #8fe0a8" if Path(settings["blender"]).is_file() else "color: #ffab70")
        unpriced = spent["unpriced_characters"]
        self.money.setText(f"Priced usage {spent['spent']:.2f} credits. Limit {spent['limit']:g}. "
                           f"{spent['film_reserve']:.0f} reserved for the main film."
                           + (f" Plus {unpriced} preview characters at an unknown rate." if unpriced else ""))

    def refresh_preview(self, selected):
        data, ready = None, False
        title = "Sarvam preview (setup required)"
        try:
            data = read_preview()
            validate_preview(data)
            ready = True
            title = data.get("display_name", "Sarvam’s latest TTS model")
            status = "Preview selected." if selected == "preview" else "File ready. Select the preview under Voice model."
            if not config.api_key():
                status += " Save your Sarvam API key to generate speech."
        except (OSError, ValueError) as error:
            status = (f"Check preview.local.json. {error}" if config.PREVIEW_FILE.exists() else
                      "Have Sarvam preview access? Create a file with your model and speaker IDs, or import preview.local.json.")
        self.preview_state.setText(status)
        index = self.voice.findData("preview")
        self.voice.setItemText(index, title)
        self.voice.model().item(index).setEnabled(ready)
        choose(self.voice, selected)
        self.rate.setEnabled(data is not None)
        self.save_rate.setEnabled(data is not None)
        if not self.rate.hasFocus():
            rate = data.get("credits_per_1000_characters") if data else None
            self.rate.setText(str(rate) if type(rate) in (int, float) else "")
        if not ready:
            self.billing.setText("Set up Preview voices to enable the preview model.")
        elif data.get("credits_per_1000_characters") is None:
            self.billing.setText("Uses your Sarvam account credits. Until you enter the price, the local spending limit "
                                 "cannot include preview speech. Check the Sarvam dashboard.")
        else:
            self.billing.clear()

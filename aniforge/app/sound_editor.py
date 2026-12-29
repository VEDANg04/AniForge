"""Per-shot sound direction and local auditions. Changes stay staged until accepted."""
import numpy as np
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QListWidget,
                               QMessageBox, QSpinBox, QVBoxLayout)

from ..shared.sfx import GROUPS, MODES, check_sfx
from ..shared.soundbank import RATE, effect
from .ui import button, choose, combo, label, row


def number(start, end, value, suffix=""):
    field = QSpinBox()
    field.setRange(start,end)
    field.setSuffix(suffix)
    field.setValue(value)
    return field


class SoundEditor(QDialog):
    def __init__(self, parent, frames, settings):
        super().__init__(parent)
        check_sfx(settings, frames)
        self.setWindowTitle("Sound effects")
        self.frames = frames
        self.cues = list(settings.get("cues",[]))
        self.output = None
        self.buffer = QBuffer(self)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Shot mix", "heading"))
        self.mode = combo(list(MODES.items()))
        choose(self.mode, settings.get("mode","anime"))
        self.level = number(0,200,round(settings.get("level",1)*100),"%")
        fields = QFormLayout()
        fields.addRow("Direction", self.mode)
        fields.addRow("Effects level", self.level)
        layout.addLayout(fields)
        layout.addWidget(label("Anime adds graphic reactions. Natural keeps voices and physical sounds. "
                               "Manual plays only your cues. Dialogue stays on in every mode.", "soft"))
        workspace = QHBoxLayout()
        layout.addLayout(workspace, 1)
        cues = QVBoxLayout()
        workspace.addLayout(cues, 1)
        cues.addWidget(label("Additional cues", "heading"))
        self.list = QListWidget()
        self.list.setAccessibleName("Sound cues")
        cues.addWidget(self.list)
        tools = QVBoxLayout()
        workspace.addLayout(tools, 2)
        self.sound = combo([(name,group+"  /  "+name.replace("_"," ").title())
                            for group,names in GROUPS.items() for name in names.split()])
        self.frame = number(0,frames-1,0)
        self.gain = number(0,200,100,"%")
        self.pan = number(-100,100,0)
        fields = QFormLayout()
        fields.addRow("Sound",self.sound)
        fields.addRow(f"Frame (0–{frames-1})",self.frame)
        fields.addRow("Cue level",self.gain)
        fields.addRow("Left −100  /  Right +100",self.pan)
        tools.addLayout(fields)
        tools.addWidget(row(button("Audition",self.listen),button("Add",self.add),
                             button("Replace",self.replace),button("Remove",self.remove)))
        layout.addWidget(label("Use Add or Replace to keep a cue. Audition plays the selected sound alone.", "soft"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.finished.connect(self.stop)
        self.list.currentRowChanged.connect(self.select)
        self.refresh()
        self.original = settings
        self.initial = self._mix()
        self.resize(748,480)

    def _mix(self):
        return dict(mode=self.mode.currentData(), level=self.level.value()/100, cues=list(self.cues))

    def value(self):
        # Opening and accepting the editor alone must not invalidate an approved cut.
        mix = self._mix()
        return self.original if mix == self.initial else mix

    def cue(self):
        return dict(sound=self.sound.currentData(),frame=self.frame.value(),
                    level=self.gain.value()/100, pan=self.pan.value()/100)

    def refresh(self):
        self.list.clear()
        for cue in self.cues:
            name = cue["sound"].replace("_"," ").title()
            self.list.addItem(f"{cue['frame']:04d}    {name}    {cue.get('level',1):.0%}    pan {cue.get('pan',0):+.2f}")

    def select(self, index):
        if index < 0:
            return
        cue = self.cues[index]
        choose(self.sound,cue["sound"])
        self.frame.setValue(cue["frame"])
        self.gain.setValue(round(100*cue.get("level",1)))
        self.pan.setValue(round(100*cue.get("pan",0)))

    def add(self):
        if len(self.cues)>=64:
            QMessageBox.warning(self,"Sound effects","Use up to 64 cues per shot.")
            return
        self.cues.append(self.cue())
        self.refresh()
        self.list.setCurrentRow(len(self.cues)-1)

    def replace(self):
        index = self.list.currentRow()
        if index >= 0:
            self.cues[index] = self.cue()
            self.refresh()
            self.list.setCurrentRow(index)

    def remove(self):
        index = self.list.currentRow()
        if index >= 0:
            self.cues.pop(index)
            self.refresh()

    def stop(self):
        if self.output:
            self.output.stop()
            self.output.deleteLater()
            self.output = None
        self.buffer.close()

    def listen(self):
        self.stop()
        fmt = QAudioFormat()
        fmt.setSampleRate(RATE)
        fmt.setChannelCount(2)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        device = QMediaDevices.defaultAudioOutput()
        if device.isNull() or not device.isFormatSupported(fmt):
            QMessageBox.warning(self,"Sound effects","A stereo 48 kHz audio output is required for audition.")
            return
        cue = self.cue()
        sound = effect(cue["sound"],np.random.default_rng(11))
        pan = cue["pan"]
        stereo = sound[:,None]*np.sqrt(np.array([1-pan,1+pan])*.5)*cue["level"]
        self.buffer.setData((np.clip(stereo,-.89,.89)*32767).astype("<i2").tobytes())
        self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.output = QAudioSink(device,fmt,self)
        self.output.start(self.buffer)

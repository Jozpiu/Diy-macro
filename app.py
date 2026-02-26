import json
import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import pygame
import serial
import tkinter as tk
from tkinter import messagebox


@dataclass
class Pad:
    pad_id: int
    label: str
    audio: str
    momentary: bool = True


class SerialBridge:
    def __init__(self, port: str, baud: int, on_event):
        self.port = port
        self.baud = baud
        self.on_event = on_event
        self._ser: Optional[serial.Serial] = None
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._ser and self._ser.is_open:
            self._ser.close()
        if self._thread:
            self._thread.join(timeout=1.0)

    def send(self, msg: str):
        if self._ser and self._ser.is_open:
            self._ser.write((msg.strip() + "\n").encode("utf-8"))

    def _run(self):
        while not self._stop.is_set():
            try:
                if not self._ser or not self._ser.is_open:
                    self._ser = serial.Serial(self.port, self.baud, timeout=0.2)
                    time.sleep(1.0)
                    self.on_event(("status", f"Conectado em {self.port}"))

                line = self._ser.readline().decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                self.on_event(("serial", line))

            except Exception as exc:
                self.on_event(("status", f"Serial offline: {exc}"))
                time.sleep(1.5)


class MemeMacroApp:
    def __init__(self, config_path: Path):
        self.config = self._load_config(config_path)
        self.root = tk.Tk()
        self.root.title(self.config["ui"].get("title", "Meme Macro"))
        self.root.geometry("640x420")

        pygame.mixer.init()

        self.event_queue = queue.Queue()
        self.pad_buttons: Dict[int, tk.Button] = {}
        self.pads: Dict[int, Pad] = {}
        self.channels: Dict[int, pygame.mixer.Channel] = {}

        self.status_var = tk.StringVar(value="Inicializando...")
        self._build_ui()

        self.bridge = SerialBridge(
            self.config["serial_port"],
            int(self.config.get("baud_rate", 115200)),
            self.event_queue.put,
        )
        self.bridge.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(50, self._poll_events)

    def _load_config(self, path: Path):
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def _build_ui(self):
        wrapper = tk.Frame(self.root, padx=12, pady=12)
        wrapper.pack(fill="both", expand=True)

        title = tk.Label(wrapper, text="Meme Macro", font=("Segoe UI", 16, "bold"))
        title.pack(anchor="w")

        subtitle = tk.Label(wrapper, text="Clique no pad ou aperte no ESP32", fg="#555")
        subtitle.pack(anchor="w", pady=(0, 8))

        grid = tk.Frame(wrapper)
        grid.pack(fill="both", expand=True)

        columns = max(1, int(self.config["ui"].get("columns", 3)))
        for idx, raw in enumerate(self.config["pads"]):
            pad = Pad(
                pad_id=int(raw["id"]),
                label=raw["label"],
                audio=raw["audio"],
                momentary=bool(raw.get("momentary", True)),
            )
            self.pads[pad.pad_id] = pad

            btn = tk.Button(
                grid,
                text=f"{pad.pad_id}. {pad.label}",
                height=3,
                command=lambda pid=pad.pad_id: self.trigger_pad(pid, source="ui"),
            )
            r = idx // columns
            c = idx % columns
            btn.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)
            self.pad_buttons[pad.pad_id] = btn

        rows = (len(self.pads) + columns - 1) // columns
        for c in range(columns):
            grid.columnconfigure(c, weight=1)
        for r in range(rows):
            grid.rowconfigure(r, weight=1)

        status = tk.Label(wrapper, textvariable=self.status_var, anchor="w")
        status.pack(fill="x", pady=(8, 0))

    def set_pad_active(self, pad_id: int, active: bool):
        btn = self.pad_buttons.get(pad_id)
        if not btn:
            return
        btn.configure(bg="#0ea5e9" if active else "SystemButtonFace", fg="white" if active else "black")

    def trigger_pad(self, pad_id: int, source: str):
        pad = self.pads.get(pad_id)
        if not pad:
            return

        audio_path = Path(pad.audio)
        if not audio_path.exists():
            self.status_var.set(f"Arquivo nao encontrado: {audio_path}")
            return

        try:
            sound = pygame.mixer.Sound(str(audio_path))
            ch = self.channels.get(pad_id)
            if ch is None:
                ch = pygame.mixer.find_channel(True)
                self.channels[pad_id] = ch
            ch.play(sound)
            self.status_var.set(f"Tocando: {pad.label} ({source})")
            self.set_pad_active(pad_id, True)
            self.root.after(220, lambda: self.set_pad_active(pad_id, False))
            self.bridge.send(f"LED {pad_id} 1")
            self.root.after(220, lambda: self.bridge.send(f"LED {pad_id} 0"))
        except Exception as exc:
            self.status_var.set(f"Falha ao tocar {pad.label}: {exc}")

    def _handle_serial_line(self, line: str):
        parts = line.split()
        if len(parts) < 2:
            return

        event = parts[0].upper()
        try:
            pad_id = int(parts[1])
        except ValueError:
            return

        if event == "PRESS":
            self.trigger_pad(pad_id, source="esp32")
        elif event == "RELEASE":
            self.set_pad_active(pad_id, False)

    def _poll_events(self):
        try:
            while True:
                kind, payload = self.event_queue.get_nowait()
                if kind == "status":
                    self.status_var.set(payload)
                elif kind == "serial":
                    self._handle_serial_line(payload)
        except queue.Empty:
            pass

        self.root.after(50, self._poll_events)

    def _on_close(self):
        try:
            self.bridge.stop()
        finally:
            self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    cfg = Path("config.json")
    if not cfg.exists():
        messagebox.showerror("Erro", "config.json nao encontrado.")
        return
    app = MemeMacroApp(cfg)
    app.run()


if __name__ == "__main__":
    main()

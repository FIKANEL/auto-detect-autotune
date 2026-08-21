#!/usr/bin/env python3
"""
autotune_gui.py — FL Studio Newtone Studio GUI v4.0.

Fitur Studio:
  - Tampilan Visual Piano Roll Pitch Canvas (FL Studio Newtone Edition)
  - Tampilan Multitrack DAW (Track 1: Vokal Asli, Track 2: Hasil Autotune)
  - Pitch Transpose Control (-12 hingga +12 Semitone & Fine Tuning -100 hingga +100 Cents)
  - Retune Speed Super-Agresif (0% hingga 200% Hyper-Snap T-Pain)
  - Volume Gain (0% hingga 200% / Boost +6dB)
  - Animasi Live Playhead (Garis Merah Real-Time pada Canvas Waveform & Piano Roll)
  - Proteksi Konsonan & Desis untuk Vokal Jernih (Crystal Clear)
"""

import os
import time
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import numpy as np
import soundfile as sf

try:
    import winsound
except ImportError:
    winsound = None

from autotune_core import (
    NOTE_NAMES,
    detect_key,
    get_pitch_classes_for_key,
    autotune_vocal,
    load_audio_universal,
    _ffmpeg_available,
)


def extract_piano_roll_notes(f0, voiced_flag, sr=44100, hop_length=256):
    """Mengekstrak blok-blok nada MIDI untuk tampilan Visual Piano Roll (Newtone)."""
    if f0 is None or len(f0) == 0:
        return []

    n_frames = len(f0)
    frame_times = librosa.frames_to_time(np.arange(n_frames), sr=sr, hop_length=hop_length)

    blocks = []
    in_block = False
    block_start_f = 0

    for i in range(n_frames):
        if voiced_flag[i] and f0[i] > 30 and not np.isnan(f0[i]):
            if not in_block:
                in_block = True
                block_start_f = i
            else:
                curr_midi = 69 + 12 * np.log2(f0[i] / 440.0)
                prev_midi = 69 + 12 * np.log2(f0[i - 1] / 440.0)
                if abs(curr_midi - prev_midi) > 1.5:
                    t0 = frame_times[block_start_f]
                    t1 = frame_times[i]
                    seg_f0 = f0[block_start_f:i]
                    med_f0 = float(np.median(seg_f0))
                    med_midi = 69 + 12 * np.log2(med_f0 / 440.0)
                    note_idx = int(round(med_midi)) % 12
                    octave = int(round(med_midi)) // 12 - 1
                    blocks.append({
                        "start": t0,
                        "end": t1,
                        "midi": med_midi,
                        "midi_round": int(round(med_midi)),
                        "note_name": f"{NOTE_NAMES[note_idx]}{octave}",
                    })
                    block_start_f = i
        else:
            if in_block:
                in_block = False
                t0 = frame_times[block_start_f]
                t1 = frame_times[i]
                seg_f0 = f0[block_start_f:i]
                med_f0 = float(np.median(seg_f0))
                if med_f0 > 30:
                    med_midi = 69 + 12 * np.log2(med_f0 / 440.0)
                    note_idx = int(round(med_midi)) % 12
                    octave = int(round(med_midi)) // 12 - 1
                    blocks.append({
                        "start": t0,
                        "end": t1,
                        "midi": med_midi,
                        "midi_round": int(round(med_midi)),
                        "note_name": f"{NOTE_NAMES[note_idx]}{octave}",
                    })

    return blocks


import librosa


class AutotuneApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto-Detect Autotune Studio v4.0 — FL Studio Newtone Edition")
        self.root.geometry("1000x820")
        self.root.resizable(False, False)

        if not _ffmpeg_available():
            messagebox.showwarning(
                "ffmpeg tidak ditemukan",
                "ffmpeg belum terpasang / tidak ada di PATH.\n\n"
                "File .wav tetap bisa diproses, namun file .mp3 dan .m4a membutuhkan ffmpeg.",
            )

        self.ref_path = tk.StringVar()
        self.vocal_path = tk.StringVar()
        self.out_path = tk.StringVar()
        self.mode_key = tk.StringVar(value="auto")
        self.manual_root = tk.StringVar(value="C")
        self.manual_scale = tk.StringVar(value="Major")
        self.speed = tk.DoubleVar(value=1.0)
        self.volume = tk.DoubleVar(value=1.0)
        self.transpose = tk.DoubleVar(value=0.0)  # -12 to +12 semitones
        self.fine_tune = tk.DoubleVar(value=0.0)  # -100 to +100 cents
        self.status = tk.StringVar(value="Siap. Muat file vokal untuk membuka Tampilan Visual Piano Roll & Multitrack DAW.")

        # Audio Data
        self.raw_y = None
        self.raw_sr = 44100
        self.raw_f0 = None
        self.raw_voiced = None
        self.raw_preview_wav = None

        self.tuned_y = None
        self.tuned_sr = 44100
        self.raw_note_blocks = []

        # Player State
        self.is_playing = False
        self.play_mode = None  # 'raw' atau 'tuned'
        self.play_start_time = 0
        self.play_duration = 0
        self.playhead_timer = None

        self._build_ui()

    def _build_ui(self):
        # Header Studio (Wide Dark Header)
        title_frame = tk.Frame(self.root, bg="#11111B", pady=10)
        title_frame.pack(fill="x")
        tk.Label(
            title_frame,
            text="🎛️ Auto-Detect Autotune Studio v4.0 — Newtone DAW Edition",
            font=("Segoe UI", 16, "bold"),
            fg="#F5E0DC",
            bg="#11111B",
        ).pack()
        tk.Label(
            title_frame,
            text="Interactive Piano Roll Pitch Canvas • Multitrack DAW Waveforms • Crystal Clear Engine",
            font=("Segoe UI", 9),
            fg="#BAC2DE",
            bg="#11111B",
        ).pack()

        main_frame = tk.Frame(self.root)
        main_frame.pack(fill="both", expand=True, padx=16, pady=6)

        # ---------------------------------------------------------------------
        # TOP PANEL: VISUAL PIANO ROLL PITCH CANVAS (NEWTONE STYLE)
        # ---------------------------------------------------------------------
        pr_sec = tk.LabelFrame(main_frame, text=" 🎹 Piano Roll Pitch Editor (FL Studio Newtone Display) ", font=("Segoe UI", 10, "bold"), padx=8, pady=4)
        pr_sec.pack(fill="x", pady=4)

        self.canvas_pr = tk.Canvas(pr_sec, height=130, bg="#11111B", highlightthickness=1, highlightbackground="#313244")
        self.canvas_pr.pack(fill="x", pady=2)
        self.canvas_pr.bind("<Configure>", lambda e: self.draw_piano_roll())

        # ---------------------------------------------------------------------
        # MIDDLE PANEL: MULTITRACK WAVEFORMS (TRACK 1 & TRACK 2)
        # ---------------------------------------------------------------------
        sec_tracks = tk.LabelFrame(main_frame, text=" 🎚️ Multitrack Waveform Audio Display ", font=("Segoe UI", 10, "bold"), padx=8, pady=4)
        sec_tracks.pack(fill="x", pady=4)

        # Track Grid (Side-by-side or stacked wide)
        f_tr_container = tk.Frame(sec_tracks)
        f_tr_container.pack(fill="x")

        # Track 1 Box
        f_tr1 = tk.Frame(f_tr_container)
        f_tr1.pack(fill="x", pady=2)
        h_tr1 = tk.Frame(f_tr1)
        h_tr1.pack(fill="x")
        tk.Label(h_tr1, text="🎤 TRACK 1: Vokal Asli (Raw Vocal)", font=("Segoe UI", 9, "bold"), fg="#89B4FA").pack(side="left")
        self.lbl_tr1_info = tk.Label(h_tr1, text="Durasi: --", font=("Segoe UI", 8), fg="gray")
        self.lbl_tr1_info.pack(side="right")

        self.canvas_tr1 = tk.Canvas(f_tr1, height=65, bg="#11111B", highlightthickness=1, highlightbackground="#313244")
        self.canvas_tr1.pack(fill="x", pady=2)
        self.canvas_tr1.bind("<Configure>", lambda e: self.draw_track1())

        # Track 2 Box
        f_tr2 = tk.Frame(f_tr_container)
        f_tr2.pack(fill="x", pady=2)
        h_tr2 = tk.Frame(f_tr2)
        h_tr2.pack(fill="x")
        tk.Label(h_tr2, text="✨ TRACK 2: Hasil Autotune (Autotuned Track)", font=("Segoe UI", 9, "bold"), fg="#A6E3A1").pack(side="left")
        self.lbl_tr2_info = tk.Label(h_tr2, text="Belum diproses", font=("Segoe UI", 8), fg="gray")
        self.lbl_tr2_info.pack(side="right")

        self.canvas_tr2 = tk.Canvas(f_tr2, height=65, bg="#11111B", highlightthickness=1, highlightbackground="#313244")
        self.canvas_tr2.pack(fill="x", pady=2)
        self.canvas_tr2.bind("<Configure>", lambda e: self.draw_track2())

        # ---------------------------------------------------------------------
        # PLAYER TOOLBAR (CLEAN BUG-FREE PLAYER LOGIC)
        # ---------------------------------------------------------------------
        p_bar = tk.Frame(sec_tracks)
        p_bar.pack(fill="x", pady=(4, 2))

        self.btn_play_raw = tk.Button(
            p_bar,
            text="▶ Play Track 1 (Vokal Asli)",
            state="disabled",
            bg="#89B4FA",
            fg="#11111B",
            font=("Segoe UI", 9, "bold"),
            width=24,
            command=lambda: self.play_audio("raw"),
        )
        self.btn_play_raw.pack(side="left", padx=(0, 6))

        self.btn_play_tuned = tk.Button(
            p_bar,
            text="▶ Play Track 2 (Hasil Autotune)",
            state="disabled",
            bg="#A6E3A1",
            fg="#11111B",
            font=("Segoe UI", 9, "bold"),
            width=26,
            command=lambda: self.play_audio("tuned"),
        )
        self.btn_play_tuned.pack(side="left", padx=6)

        self.btn_stop = tk.Button(
            p_bar,
            text="⏹ Stop Pemutaran",
            state="disabled",
            bg="#F38BA8",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            width=18,
            command=self.stop_audio,
        )
        self.btn_stop.pack(side="right")

        # ---------------------------------------------------------------------
        # BOTTOM PANEL: 2-COLUMN CONTROL GRID
        # ---------------------------------------------------------------------
        ctrl_grid = tk.Frame(main_frame)
        ctrl_grid.pack(fill="x", pady=4)

        # Left Column: File Selectors & Key Config
        col_left = tk.LabelFrame(ctrl_grid, text=" 📂 File & Pitch Scale Setup ", font=("Segoe UI", 9, "bold"), padx=8, pady=4)
        col_left.pack(side="left", fill="both", expand=True, padx=(0, 4))

        f_vocal = tk.Frame(col_left)
        f_vocal.pack(fill="x", pady=2)
        tk.Button(f_vocal, text="📁 File Vokal", command=self.pick_vocal, width=14, bg="#EBA0AC", font=("Segoe UI", 8, "bold")).pack(side="left")
        tk.Label(f_vocal, textvariable=self.vocal_path, fg="#1e66f5", wraplength=280, justify="left").pack(side="left", padx=6)

        r_auto = tk.Radiobutton(col_left, text="Auto-Detect dari Musik Referensi", variable=self.mode_key, value="auto", command=self._on_mode_change, font=("Segoe UI", 8))
        r_auto.pack(anchor="w", pady=(4, 0))

        ref_sub = tk.Frame(col_left)
        ref_sub.pack(fill="x", padx=16, pady=2)
        self.btn_ref = tk.Button(ref_sub, text="🎵 Pilih Referensi", command=self.pick_ref, width=16)
        self.btn_ref.pack(side="left")
        self.lbl_ref = tk.Label(ref_sub, textvariable=self.ref_path, fg="blue", wraplength=220, justify="left")
        self.lbl_ref.pack(side="left", padx=4)

        r_manual = tk.Radiobutton(col_left, text="Pilih Key & Scale Manual:", variable=self.mode_key, value="manual", command=self._on_mode_change, font=("Segoe UI", 8))
        r_manual.pack(anchor="w", pady=(4, 0))

        man_sub = tk.Frame(col_left)
        man_sub.pack(fill="x", padx=16, pady=2)
        tk.Label(man_sub, text="Root:").pack(side="left")
        self.cb_root = ttk.Combobox(man_sub, textvariable=self.manual_root, values=NOTE_NAMES, width=4, state="disabled")
        self.cb_root.pack(side="left", padx=(2, 8))

        tk.Label(man_sub, text="Scale:").pack(side="left")
        self.cb_scale = ttk.Combobox(man_sub, textvariable=self.manual_scale, values=["Major", "Minor", "Pentatonic Major", "Pentatonic Minor", "Chromatic"], width=14, state="disabled")
        self.cb_scale.pack(side="left", padx=2)

        # Right Column: Pitch Transpose, Retune Speed & Volume Controls
        col_right = tk.LabelFrame(ctrl_grid, text=" 🎛️ Pitch Transpose, Retune Speed & Volume ", font=("Segoe UI", 9, "bold"), padx=8, pady=4)
        col_right.pack(side="right", fill="both", expand=True, padx=(4, 0))

        # Pitch Transpose Slider (-12 to +12 semitones)
        f_tr = tk.Frame(col_right)
        f_tr.pack(fill="x", pady=2)
        tk.Label(f_tr, text="Transpose (-12 / +12 St):", width=22, anchor="w", font=("Segoe UI", 8, "bold")).pack(side="left")
        ttk.Scale(f_tr, from_=-12.0, to=12.0, variable=self.transpose, orient="horizontal").pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_tr_val = tk.Label(f_tr, text="0 Semitones", width=12, font=("Segoe UI", 8, "bold"), fg="#FAB387")
        self.lbl_tr_val.pack(side="right")
        self.transpose.trace_add("write", lambda *args: self.lbl_tr_val.config(text=f"{self.transpose.get():+.1f} St"))

        # Fine Tune Slider (-100 to +100 cents)
        f_ft = tk.Frame(col_right)
        f_ft.pack(fill="x", pady=2)
        tk.Label(f_ft, text="Fine Tune (-100 / +100 Cents):", width=22, anchor="w", font=("Segoe UI", 8, "bold")).pack(side="left")
        ttk.Scale(f_ft, from_=-100.0, to=100.0, variable=self.fine_tune, orient="horizontal").pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_ft_val = tk.Label(f_ft, text="0 Cents", width=12, font=("Segoe UI", 8, "bold"), fg="#F9E2AF")
        self.lbl_ft_val.pack(side="right")
        self.fine_tune.trace_add("write", lambda *args: self.lbl_ft_val.config(text=f"{int(self.fine_tune.get()):+} Cents"))

        # Retune Speed Slider (0% to 200%)
        f_speed = tk.Frame(col_right)
        f_speed.pack(fill="x", pady=2)
        tk.Label(f_speed, text="Retune Speed (0% - 200%):", width=22, anchor="w", font=("Segoe UI", 8, "bold")).pack(side="left")
        ttk.Scale(f_speed, from_=0.0, to=2.0, variable=self.speed, orient="horizontal").pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_speed_val = tk.Label(f_speed, text="100%", width=12, font=("Segoe UI", 8, "bold"), fg="#89B4FA")
        self.lbl_speed_val.pack(side="right")
        self.speed.trace_add("write", lambda *args: self.lbl_speed_val.config(text=f"{int(self.speed.get() * 100)}%"))

        # Volume Slider (0% to 200%)
        f_vol = tk.Frame(col_right)
        f_vol.pack(fill="x", pady=2)
        tk.Label(f_vol, text="Volume Gain (0% - 200%):", width=22, anchor="w", font=("Segoe UI", 8, "bold")).pack(side="left")
        ttk.Scale(f_vol, from_=0.0, to=2.0, variable=self.volume, orient="horizontal").pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_vol_val = tk.Label(f_vol, text="100%", width=12, font=("Segoe UI", 8, "bold"), fg="#A6E3A1")
        self.lbl_vol_val.pack(side="right")
        self.volume.trace_add("write", lambda *args: self.lbl_vol_val.config(text=f"{int(self.volume.get() * 100)}%"))

        # ---------------------------------------------------------------------
        # PROCESS BUTTON & STATUS
        # ---------------------------------------------------------------------
        self.btn_process = tk.Button(
            main_frame,
            text="⚡ PROSES AUTOTUNE VOKAL & UPDATE PIANO ROLL",
            bg="#4CAF50",
            fg="white",
            font=("Segoe UI", 11, "bold"),
            height=2,
            command=self.run_process,
        )
        self.btn_process.pack(fill="x", pady=6)

        # Status Bar
        tk.Label(main_frame, textvariable=self.status, fg="#2E7D32", wraplength=960, font=("Segoe UI", 9, "italic")).pack(pady=2)

        self._on_mode_change()

    def _on_mode_change(self):
        if self.mode_key.get() == "auto":
            self.btn_ref.config(state="normal")
            self.cb_root.config(state="disabled")
            self.cb_scale.config(state="disabled")
        else:
            self.btn_ref.config(state="disabled")
            self.cb_root.config(state="readonly")
            self.cb_scale.config(state="readonly")

    def pick_ref(self):
        path = filedialog.askopenfilename(
            title="Pilih file referensi musik (instrumen/nada, TANPA vokal)",
            filetypes=[("Audio files", "*.wav *.mp3 *.m4a *.flac *.ogg"), ("All files", "*.*")],
        )
        if path:
            self.ref_path.set(path)

    def pick_vocal(self):
        path = filedialog.askopenfilename(
            title="Pilih file rekaman vokal",
            filetypes=[("Audio files", "*.wav *.mp3 *.m4a *.flac *.ogg"), ("All files", "*.*")],
        )
        if path:
            self.vocal_path.set(path)
            self.load_raw_vocal(path)

    def load_raw_vocal(self, path):
        """Memuat Track 1 (Vokal Asli), mengekstrak pitch F0, dan merender Piano Roll."""
        def _load():
            try:
                y, sr = load_audio_universal(path, sr=44100, mono=True)
                self.raw_y = y
                self.raw_sr = sr
                self.tuned_y = None

                # Save temporary PCM WAV for guaranteed Windows winsound preview playback
                tmp_preview = os.path.join(tempfile.gettempdir(), "raw_vocal_preview.wav")
                sf.write(tmp_preview, y, sr)
                self.raw_preview_wav = tmp_preview

                # Detect F0 for Piano Roll Display
                f0, voiced_flag, _ = librosa.pyin(y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C6"), sr=sr, hop_length=256)
                self.raw_f0 = f0
                self.raw_voiced = voiced_flag
                self.raw_note_blocks = extract_piano_roll_notes(f0, voiced_flag, sr=sr)

                dur = len(y) / sr
                self.lbl_tr1_info.config(text=f"Durasi: {dur:.1f}s | {sr}Hz")
                self.lbl_tr2_info.config(text="Belum diproses")

                self.root.after(0, self.draw_piano_roll)
                self.root.after(0, self.draw_track1)
                self.root.after(0, self.draw_track2)

                if winsound:
                    self.btn_play_raw.config(state="normal")
            except Exception as e:
                self.status.set(f"Gagal memuat Track 1: {e}")

        threading.Thread(target=_load, daemon=True).start()

    def draw_piano_roll(self):
        """Menggambar tampilan Visual Piano Roll (FL Studio Newtone Canvas)."""
        canvas = self.canvas_pr
        canvas.delete("all")
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 10 or h < 10:
            return

        # Piano Key Margins on the Left (width = 45px)
        keys_w = 45
        canvas.create_rectangle(0, 0, keys_w, h, fill="#181825", outline="#313244")
        canvas.create_line(keys_w, 0, keys_w, h, fill="#585B70", width=2)

        if self.raw_y is None or len(self.raw_y) == 0:
            canvas.create_text(w / 2 + 20, h / 2, text="🎹 Tampilan Visual Piano Roll Newtone (Muat File Vokal)", fill="#6C7086", font=("Segoe UI", 10, "bold"))
            return

        duration = len(self.raw_y) / self.raw_sr

        # MIDI Range for Display (C3 = 48 to C6 = 84)
        min_midi = 48
        max_midi = 84
        midi_range = max_midi - min_midi

        # Draw Horizontal Note Guide Lines
        for m in range(min_midi, max_midi + 1):
            y_pos = h - ((m - min_midi) / midi_range) * (h - 10) - 5
            note_idx = m % 12
            is_black_key = note_idx in [1, 3, 6, 8, 10]
            
            # Key background line
            line_color = "#1E1E2E" if is_black_key else "#2A2B3D"
            canvas.create_line(keys_w, y_pos, w, y_pos, fill=line_color, width=1)
            
            # Draw Piano Key Label on left margin
            if note_idx == 0:  # C note label
                octave = m // 12 - 1
                canvas.create_text(22, y_pos, text=f"C{octave}", fill="#F5E0DC", font=("Segoe UI", 7, "bold"))

        # Draw Note Blocks for Track 1 (Orange Blocks #FAB387)
        plot_w = w - keys_w
        for b in self.raw_note_blocks:
            x0 = keys_w + (b["start"] / duration) * plot_w
            x1 = keys_w + (b["end"] / duration) * plot_w
            m_val = b["midi"]
            y_center = h - ((m_val - min_midi) / midi_range) * (h - 10) - 5

            canvas.create_rectangle(x0, y_center - 4, x1, y_center + 4, fill="#FAB387", outline="#E64553", width=1)
            if (x1 - x0) > 25:
                canvas.create_text((x0 + x1) / 2, y_center, text=b["note_name"], fill="#11111B", font=("Segoe UI", 7, "bold"))

    def draw_track1(self):
        """Draw Waveform Canvas for Track 1 (Vokal Asli)."""
        self._render_waveform(self.canvas_tr1, self.raw_y, "#89B4FA", "Belum ada Vokal Asli yang dimuat")

    def draw_track2(self):
        """Draw Waveform Canvas for Track 2 (Hasil Autotune)."""
        self._render_waveform(self.canvas_tr2, self.tuned_y, "#A6E3A1", "Proses autotune terlebih dahulu untuk menampilkan Track 2")

    def _render_waveform(self, canvas, y, color, empty_text):
        canvas.delete("all")
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 10 or h < 10:
            return

        mid_y = h / 2
        canvas.create_line(0, mid_y, w, mid_y, fill="#313244", dash=(4, 4))

        if y is None or len(y) == 0:
            canvas.create_text(w / 2, mid_y, text=empty_text, fill="#6C7086", font=("Segoe UI", 9))
            return

        n_samples = len(y)
        samples_per_pixel = max(1, n_samples // w)
        reshaped_len = (n_samples // samples_per_pixel) * samples_per_pixel

        y_sub = y[:reshaped_len].reshape(-1, samples_per_pixel)
        peaks = np.max(np.abs(y_sub), axis=1)
        max_val = np.max(peaks) + 1e-6
        scaled_peaks = (peaks / max_val) * (mid_y - 4)

        for x in range(min(w, len(scaled_peaks))):
            p = scaled_peaks[x]
            canvas.create_line(x, mid_y - p, x, mid_y + p, fill=color)

    def run_process(self):
        if not self.vocal_path.get():
            messagebox.showwarning("Belum lengkap", "Pilih file rekaman vokal terlebih dahulu.")
            return

        if self.mode_key.get() == "auto" and not self.ref_path.get():
            messagebox.showwarning("Belum lengkap", "Pilih file referensi musik untuk auto-detect key, atau pilih mode Key Manual.")
            return

        self.btn_process.config(state="disabled")
        threading.Thread(target=self._process, daemon=True).start()

    def _process(self):
        try:
            if self.mode_key.get() == "auto":
                self.status.set("Menganalisa key dari file referensi...")
                key_info = detect_key(self.ref_path.get())
                allowed_classes = key_info["allowed_pitch_classes"]
                key_label = key_info["label"]
            else:
                root_name = self.manual_root.get()
                root_idx = NOTE_NAMES.index(root_name)
                mode_name = self.manual_scale.get()
                allowed_classes = get_pitch_classes_for_key(root_idx, mode_name)
                key_label = f"{root_name} {mode_name}"

            self.status.set(f"Key: {key_label}. Memproses Autotune & Pitch Transpose...")

            base, _ = os.path.splitext(self.vocal_path.get())
            out_file = base + "_autotuned.wav"

            autotune_vocal(
                self.vocal_path.get(),
                allowed_classes,
                out_file,
                retune_speed=self.speed.get(),
                volume_gain=self.volume.get(),
                transpose_semitones=self.transpose.get(),
                fine_tune_cents=self.fine_tune.get(),
            )

            self.out_path.set(out_file)
            self.status.set(f"✅ Selesai! Key: {key_label}.\nTrack 2 Siap! File disimpan di: {out_file}")

            # Memuat Track 2 untuk merender waveform
            try:
                y_out, sr_out = load_audio_universal(out_file, sr=44100, mono=True)
                self.tuned_y = y_out
                self.tuned_sr = sr_out
                dur = len(y_out) / sr_out
                self.lbl_tr2_info.config(text=f"Durasi: {dur:.1f}s | {sr_out}Hz | Autotuned")
                self.root.after(0, self.draw_track2)
                self.root.after(0, self.draw_piano_roll)
            except Exception:
                pass

            if winsound:
                self.btn_play_tuned.config(state="normal")

            messagebox.showinfo(
                "Autotune Selesai!",
                f"Proses Autotune Track 2 Selesai!\n\n"
                f"Key / Scale: {key_label}\n"
                f"Transpose: {self.transpose.get():+.1f} Semitones\n"
                f"Retune Speed: {int(self.speed.get() * 100)}%\n"
                f"Volume Gain: {int(self.volume.get() * 100)}%\n\n"
                f"Gunakan tombol 'Play Track 2' untuk mendengarkan hasil!",
            )
        except Exception as e:
            self.status.set(f"❌ Error: {e}")
            messagebox.showerror("Terjadi Kesalahan", str(e))
        finally:
            self.btn_process.config(state="normal")

    def play_audio(self, mode):
        """Memutar audio untuk Track 1 atau Track 2 dengan logika button yang bersih."""
        if not winsound:
            return

        self.stop_audio()

        path = None
        y_data = None
        if mode == "raw":
            if self.raw_preview_wav and os.path.isfile(self.raw_preview_wav):
                path = self.raw_preview_wav
            elif self.vocal_path.get() and os.path.isfile(self.vocal_path.get()):
                path = self.vocal_path.get()
            y_data = self.raw_y
        elif mode == "tuned" and self.out_path.get():
            path = self.out_path.get()
            y_data = self.tuned_y

        if not path or not os.path.isfile(path) or y_data is None:
            return

        try:
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            self.is_playing = True
            self.play_mode = mode
            self.play_start_time = time.time()
            self.play_duration = len(y_data) / 44100

            self.btn_stop.config(state="normal")
            self._update_playhead()
        except Exception as e:
            self.status.set(f"Gagal memutar audio: {e}")

    def stop_audio(self):
        """Menghentikan pemutaran audio dan mereset posisi playhead."""
        if winsound and self.is_playing:
            winsound.PlaySound(None, winsound.SND_PURGE)

        self.is_playing = False
        self.play_mode = None

        if self.playhead_timer:
            self.root.after_cancel(self.playhead_timer)
            self.playhead_timer = None

        self.btn_stop.config(state="disabled")

        # Redraw canvases to clear playhead line
        self.draw_piano_roll()
        self.draw_track1()
        self.draw_track2()

    def _update_playhead(self):
        """Menggambar animasi garis Playhead merah di Piano Roll & Track canvas."""
        if not self.is_playing or self.play_duration <= 0:
            return

        elapsed = time.time() - self.play_start_time
        if elapsed >= self.play_duration:
            self.stop_audio()
            return

        frac = elapsed / self.play_duration

        self.draw_piano_roll()
        self.draw_track1()
        self.draw_track2()

        # Target canvas based on play mode
        target_canvas = self.canvas_tr1 if self.play_mode == "raw" else self.canvas_tr2
        w_tr = target_canvas.winfo_width()
        h_tr = target_canvas.winfo_height()
        play_x_tr = int(frac * w_tr)
        target_canvas.create_line(play_x_tr, 0, play_x_tr, h_tr, fill="#F38BA8", width=2)

        # Also draw playhead line on Piano Roll Canvas
        w_pr = self.canvas_pr.winfo_width()
        h_pr = self.canvas_pr.winfo_height()
        keys_w = 45
        play_x_pr = keys_w + int(frac * (w_pr - keys_w))
        self.canvas_pr.create_line(play_x_pr, 0, play_x_pr, h_pr, fill="#F38BA8", width=2)

        self.playhead_timer = self.root.after(30, self._update_playhead)


if __name__ == "__main__":
    root = tk.Tk()
    app = AutotuneApp(root)
    root.mainloop()


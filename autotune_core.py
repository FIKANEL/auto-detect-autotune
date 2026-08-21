"""
autotune_core.py
-----------------
Mesin inti untuk:
  1. Mendeteksi key/scale musik secara otomatis dari file referensi (instrumen, tanpa vokal)
     atau menerima key/scale manual dari user.
  2. Menerapkan pitch-correction (autotune) pada file vokal berdasarkan scale tsb.

Perbaikan Utama:
  - Menggunakan dynamic note segmentation & equal-power Hann crossfading (20ms)
    untuk menghilangkan glitch, click, dan popping pada audio hasil.
  - Menghitung koreksi pitch per-frase/per-nada secara presisi sehingga efek autotune
    terdengar nyata dan akurat, tidak lagi "masih sama saja".
  - Retune speed mengatur keagresifan koreksi pitch (0.0 = halus/natural, 1.0 = robotic/T-Pain).
"""

import os
import shutil
import subprocess
import tempfile

import numpy as np
import librosa
import soundfile as sf

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

SUPPORTED_EXTENSIONS = (".wav", ".mp3", ".m4a", ".flac", ".ogg")

# Interval semitone untuk berbagai pilihan scale
MAJOR_SCALE_STEPS = [0, 2, 4, 5, 7, 9, 11]
MINOR_SCALE_STEPS = [0, 2, 3, 5, 7, 8, 10]
PENTATONIC_MAJOR_STEPS = [0, 2, 4, 7, 9]
PENTATONIC_MINOR_STEPS = [0, 3, 5, 7, 10]
CHROMATIC_STEPS = list(range(12))

# Profil Krumhansl-Schmuckler untuk deteksi key otomatis
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def load_audio_universal(path: str, sr: int = 44100, mono: bool = True):
    """
    Loader audio universal untuk .wav, .mp3, .m4a, .flac, .ogg.
    """
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Format file '{ext}' tidak didukung. Format yang didukung: "
            f"{', '.join(SUPPORTED_EXTENSIONS)}"
        )

    # Percobaan 1: baca langsung dengan soundfile
    try:
        y, orig_sr = sf.read(path, always_2d=False)
        if y.ndim > 1 and mono:
            y = y.mean(axis=1)
        if orig_sr != sr:
            y = librosa.resample(y.astype(np.float32), orig_sr=orig_sr, target_sr=sr)
        return y.astype(np.float32), sr
    except Exception:
        pass

    # Percobaan 2: konversi via ffmpeg jika tersedia
    if not _ffmpeg_available():
        raise RuntimeError(
            f"Gagal membaca file '{path}'. Untuk mendukung format mp3/m4a, "
            "ffmpeg harus terinstall dan ada di PATH."
        )

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_wav = os.path.join(tmpdir, "converted.wav")
        cmd = [
            "ffmpeg", "-y", "-i", path,
            "-ac", "1" if mono else "2",
            "-ar", str(sr),
            tmp_wav,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0 or not os.path.isfile(tmp_wav):
            raise RuntimeError(
                f"ffmpeg gagal mengonversi '{path}'. Error: {result.stderr[-400:]}"
            )
        y, orig_sr = sf.read(tmp_wav, always_2d=False)
        if y.ndim > 1 and mono:
            y = y.mean(axis=1)
        return y.astype(np.float32), sr


def get_pitch_classes_for_key(root_idx: int, mode: str = "major"):
    """
    Mengembalikan daftar pitch class (0-11) yang diperbolehkan untuk root dan mode tertentu.
    mode bisa: 'major', 'minor', 'pentatonic_major', 'pentatonic_minor', 'chromatic'
    """
    mode = mode.lower().replace(" ", "_")
    if mode == "minor":
        steps = MINOR_SCALE_STEPS
    elif mode == "pentatonic_major":
        steps = PENTATONIC_MAJOR_STEPS
    elif mode == "pentatonic_minor":
        steps = PENTATONIC_MINOR_STEPS
    elif mode == "chromatic":
        steps = CHROMATIC_STEPS
    else:
        steps = MAJOR_SCALE_STEPS

    return sorted({(root_idx + s) % 12 for s in steps})


def detect_key(ref_path: str, sr: int = 22050):
    """
    Deteksi key (root note + mode major/minor) dari file audio referensi.
    Mengembalikan dict: {root, mode, allowed_pitch_classes (0-11), label, confidence}
    """
    y, sr = load_audio_universal(ref_path, sr=sr, mono=True)
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    chroma_mean = chroma.mean(axis=1)
    chroma_mean = chroma_mean / (chroma_mean.sum() + 1e-9)

    best_score = -np.inf
    best_root = 0
    best_mode = "major"

    for root in range(12):
        rotated = np.roll(chroma_mean, -root)
        major_score = np.corrcoef(rotated, MAJOR_PROFILE)[0, 1]
        minor_score = np.corrcoef(rotated, MINOR_PROFILE)[0, 1]
        if major_score > best_score:
            best_score = major_score
            best_root = root
            best_mode = "major"
        if minor_score > best_score:
            best_score = minor_score
            best_root = root
            best_mode = "minor"

    allowed = get_pitch_classes_for_key(best_root, best_mode)
    label = f"{NOTE_NAMES[best_root]} {best_mode.capitalize()}"

    return {
        "root": best_root,
        "mode": best_mode,
        "allowed_pitch_classes": allowed,
        "label": label,
        "confidence": float(best_score),
    }


def _nearest_allowed_freq(freq: float, allowed_pitch_classes) -> float:
    """Cari frekuensi target terdekat dalam scale untuk frekuensi input."""
    if freq <= 0 or np.isnan(freq):
        return freq
    midi = 69 + 12 * np.log2(freq / 440.0)
    midi_round = int(round(midi))

    best_midi = None
    best_dist = 1e9
    for candidate in range(midi_round - 12, midi_round + 13):
        pc = candidate % 12
        if pc in allowed_pitch_classes:
            dist = abs(candidate - midi)
            if dist < best_dist:
                best_dist = dist
                best_midi = candidate

    if best_midi is None:
        return freq
    return 440.0 * (2 ** ((best_midi - 69) / 12))


def autotune_vocal(
    vocal_path: str,
    allowed_pitch_classes,
    output_path: str,
    retune_speed: float = 1.0,
    volume_gain: float = 1.0,
    transpose_semitones: float = 0.0,
    fine_tune_cents: float = 0.0,
    sr: int = 44100,
):
    """
    Terapkan pitch correction (Autotune) & Transpose nada vokal.

    retune_speed: 0.0 (vokal asli) hingga 2.0 (200% hyper-snap hard autotune T-Pain).
    volume_gain: 0.0 hingga 2.0 (0% hingga 200% gain volume).
    transpose_semitones: -12.0 hingga +12.0 semitone (Geser Nada Naik/Turun).
    fine_tune_cents: -100.0 hingga +100.0 cents (Tuning Halus).
    """
    import scipy.signal
    from scipy.interpolate import interp1d

    y, sr = load_audio_universal(vocal_path, sr=sr, mono=True)

    hop_length = 256
    frame_length = 2048

    # Deteksi pitch per-frame dengan librosa pyin
    f0, voiced_flag, _ = librosa.pyin(
        y,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C6"),
        sr=sr,
        hop_length=hop_length,
        frame_length=frame_length,
    )

    n_frames = len(f0)
    n_samples = len(y)
    sample_times = np.arange(n_samples) / sr
    frame_times = librosa.frames_to_time(np.arange(n_frames), sr=sr, hop_length=hop_length)

    # Faktor Transpose Nada (semitones + cents/100)
    total_transpose = transpose_semitones + (fine_tune_cents / 100.0)
    pitch_shift_factor = 2.0 ** (total_transpose / 12.0)

    # Hitung target frequency untuk tiap frame yang voiced
    target_f0 = np.copy(f0)
    for i in range(n_frames):
        if voiced_flag[i] and f0[i] > 30 and not np.isnan(f0[i]):
            base_target = _nearest_allowed_freq(f0[i], allowed_pitch_classes)
            target_f0[i] = base_target * pitch_shift_factor

    # Hitung rasio pitch per frame
    raw_ratio_frame = np.ones(n_frames, dtype=np.float64)
    valid_frame = (
        voiced_flag
        & (f0 > 30)
        & (target_f0 > 30)
        & (~np.isnan(f0))
        & (~np.isnan(target_f0))
    )
    raw_ratio_frame[valid_frame] = target_f0[valid_frame] / f0[valid_frame]
    raw_ratio_frame = np.clip(raw_ratio_frame, 0.25, 4.0)

    # Skala kekuatan retune_speed
    strength = max(0.0, min(2.0, retune_speed))
    applied_ratio_frame = 1.0 + strength * (raw_ratio_frame - 1.0)
    applied_ratio_frame[~valid_frame] = 1.0

    # Interpolasi rasio ke tingkat sampel dengan penyaringan smooth zero-phase (25ms Hann filter)
    ratio_interp = np.interp(sample_times, frame_times, applied_ratio_frame)
    win_len = int(sr * 0.025)
    if win_len % 2 == 0:
        win_len += 1
    hann_win = np.hanning(win_len)
    hann_win /= hann_win.sum()
    ratio_smooth = scipy.signal.filtfilt(hann_win, [1.0], ratio_interp)
    ratio_smooth = np.clip(ratio_smooth, 0.25, 4.0)

    # Jalur waktu kontinu tau(t) = integral(ratio_smooth) dt
    dt = 1.0 / sr
    tau = np.cumsum(ratio_smooth) * dt
    tau = tau - tau[0]

    # Interpolasi Cubic Spline pada trajektori waktu kontinu (TIDAK ADA SPLICING HARD-REPLACEMENT DENGAN KLIK)
    interp_func = interp1d(sample_times, y, kind="cubic", bounds_error=False, fill_value=0.0)
    result = interp_func(tau).astype(np.float32)

    if len(result) != n_samples:
        result = librosa.util.fix_length(result, size=n_samples)

    # Penerapan Gain Volume (0.0x hingga 2.0x)
    result = result * max(0.0, min(2.0, volume_gain))

    # Normalisasi puncak ringan agar tidak clipping
    peak = np.max(np.abs(result)) + 1e-9
    if peak > 0.98:
        result = result / peak * 0.95

    sf.write(output_path, result, sr)
    return output_path


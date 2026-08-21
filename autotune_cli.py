#!/usr/bin/env python3
"""
autotune_cli.py — Auto-detect key dari referensi ATAU tentukan key manual, lalu autotune vokal.

CONTOH PEMAKAIAN:
    # 1. Dengan Auto-Detect Key dari referensi musik:
    python autotune_cli.py --ref musik_instrumen.wav --vocal rekaman_vokal.wav --out hasil_autotune.wav

    # 2. Dengan Key & Scale Manual (tanpa file referensi):
    python autotune_cli.py --vocal rekaman_vokal.wav --key C --scale major --out hasil_autotune.wav

    # 3. Atur Retune Speed (0.0 = Halus/Natural, 1.0 = Agresif/Robotic):
    python autotune_cli.py --vocal rekaman_vokal.wav --key A --scale minor --speed 0.8
"""

import argparse
import sys
import os

from autotune_core import (
    NOTE_NAMES,
    detect_key,
    get_pitch_classes_for_key,
    autotune_vocal,
)


def main():
    parser = argparse.ArgumentParser(
        description="Auto-Detect atau Manual Key Autotune Tool untuk Rekaman Vokal."
    )
    parser.add_argument("--vocal", required=True, help="Path file rekaman vokal yang ingin di-autotune")
    parser.add_argument("--ref", default=None, help="Path file referensi musik/nada (instrumen, TANPA vokal) untuk auto-detect key")
    parser.add_argument("--key", default=None, help=f"Root key manual: {', '.join(NOTE_NAMES)}")
    parser.add_argument(
        "--scale",
        default="major",
        help="Scale mode manual: major, minor, pentatonic_major, pentatonic_minor, chromatic. Default: major",
    )
    parser.add_argument("--out", default="hasil_autotune.wav", help="Path file output (default: hasil_autotune.wav)")
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Retune speed 0.0-2.0 (0.0 = natural/halus, 1.0 = T-Pain hard autotune, 2.0 = hyper-snap). Default: 1.0",
    )
    parser.add_argument(
        "--volume",
        type=float,
        default=1.0,
        help="Volume gain 0.0-2.0 (0.0 = mute, 1.0 = 100%, 1.5 = +3.5dB, 2.0 = 200% / +6dB). Default: 1.0",
    )
    args = parser.parse_args()

    if not os.path.isfile(args.vocal):
        print(f"[ERROR] File vokal tidak ditemukan: {args.vocal}")
        sys.exit(1)

    if args.ref:
        if not os.path.isfile(args.ref):
            print(f"[ERROR] File referensi tidak ditemukan: {args.ref}")
            sys.exit(1)
        print(f"[1/3] Menganalisa key dari referensi: {args.ref} ...")
        key_info = detect_key(args.ref)
        allowed_classes = key_info["allowed_pitch_classes"]
        key_label = key_info["label"]
        print(f"      -> Key terdeteksi: {key_label} (confidence: {key_info['confidence']:.2f})")
    elif args.key:
        root_upper = args.key.upper()
        if root_upper not in NOTE_NAMES:
            print(f"[ERROR] Key '{args.key}' tidak valid. Pilihan key valid: {', '.join(NOTE_NAMES)}")
            sys.exit(1)
        root_idx = NOTE_NAMES.index(root_upper)
        allowed_classes = get_pitch_classes_for_key(root_idx, args.scale)
        key_label = f"{root_upper} {args.scale.capitalize()}"
        print(f"[1/3] Menggunakan key manual: {key_label}")
    else:
        print("[ERROR] Wajib menentukan --ref <file_instrumen> ATAU --key <note_name> (misal: --key C --scale major)")
        sys.exit(1)

    print(f"[2/3] Memproses autotune pada vokal: {args.vocal} (speed: {args.speed:.2f}, volume: {args.volume:.2f}) ...")
    autotune_vocal(
        args.vocal,
        allowed_classes,
        args.out,
        retune_speed=args.speed,
        volume_gain=args.volume,
    )

    print(f"[3/3] Selesai! File hasil disimpan di: {args.out}")


if __name__ == "__main__":
    main()


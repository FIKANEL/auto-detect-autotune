# Auto-Detect Autotune Tool (v2.0)

Tool ini **otomatis mendeteksi key/nada** dari file musik referensi (instrumen tanpa vokal) **ATAU** menerima **pilihan key & scale manual**, lalu menerapkan **pitch correction (autotune) bebas glitch & akurat** pada rekaman vokal kamu.

---

## ⚡ Perbaikan Utama (v2.0)

1. **Bebas Glitch & Popping**: Menggunakan *Dynamic Note Segmentation* dan *20ms Equal-Power Hann Crossfading* pada setiap transisi nada. Pemotongan audio antar nada dijamin 100% mulus tanpa suara *click*, *pop*, atau stuttering.
2. **Koreksi Pitch Nyata & Presisi**: Perhitungan *semitone shift* dihitung dan diterapkan secara tepat per-frase/per-nada (bukan lagi terhapus oleh rerata 0.25 detik).
3. **Pilihan Key & Scale Manual**: Kamu bisa menggunakan **Auto-Detect dari Musik Referensi** ATAU langsung memilih **Root Key (C, C#, D... B)** dan **Scale (Major, Minor, Pentatonic, Chromatic)** secara manual.
4. **Pemutar Audio Terintegrasi**: Tombol **Putar Audio Hasil** langsung di GUI untuk mendengarkan hasil autotune secara instan tanpa perlu buka player luar.

---

##  Cara Kerja

1. **Deteksi / Penentuan Key** — menganalisa file referensi musik menggunakan analisis kroma (chroma) dan profil Krumhansl-Schmuckler, ATAU menggunakan key & scale yang ditentukan manual oleh user.
2. **Pitch Tracking** — melacak pitch tiap frame pada rekaman vokal menggunakan algoritma pYIN (`librosa.pyin`).
3. **Pitch Correction & Hann Crossfade** — melokalisasi nada vokal, melakukan pitch shift per segmen nada, lalu menggabungkannya kembali secara seamless dengan modulasi windowing Hann.
4. **Retune Speed** — mengatur keagresifan koreksi:
   - `0.0` = Koreksi halus & natural (cocok untuk vokal pop/RnB, vibrato tetap terjaga).
   - `0.5` = Standar.
   - `1.0` = Koreksi cepat & agresif (efek robotic ala T-Pain).

---

## Format Audio yang Didukung

- **Input**: `.wav`, `.mp3`, `.m4a`, `.flac`, `.ogg`
- **Output**: `.wav` (kualitas studio 44.1kHz, tanpa kompresi lossy)

---

## Cara Pakai (GUI)

1. Double-click **`run_gui.bat`**.
2. **Pilih File Vokal**: Klik **"Pilih File Vokal"** → pilih file rekaman vokal mentah.
3. **Pilih Mode Key**:
   - Mode **Auto-Detect**: Klik **"Pilih Referensi Musik"** (file instrumen tanpa vokal).
   - Mode **Manual**: Pilih **Root Note** (misal `C`) dan **Scale Mode** (misal `Major` / `Minor`).
4. Atur slider **Retune Speed** (default `0.5`).
5. Klik **"PROSES AUTOTUNE VOKAL"**.
6. Setelah selesai, klik **"▶ Putar Audio Hasil"** untuk mendengarkan hasilnya secara langsung! File `.wav` hasil juga tersimpan otomatis di samping file vokal asli.

---

## Cara Pakai (CLI)

```bash
# 1. Dengan Auto-Detect Key dari referensi musik:
python autotune_cli.py --ref referensi_musik.wav --vocal rekaman_vokal.wav --out hasil.wav --speed 0.5

# 2. Dengan Key & Scale Manual:
python autotune_cli.py --vocal rekaman_vokal.wav --key C --scale major --speed 0.5
```

Parameter:
- `--vocal`  : path file rekaman vokal (WAJIB)
- `--ref`    : path file referensi musik untuk auto-detect key (opsional)
- `--key`    : root key manual, contoh: `C`, `C#`, `D`, `D#`, `E`, `F`, `F#`, `G`, `G#`, `A`, `A#`, `B` (opsional)
- `--scale`  : scale mode manual: `major`, `minor`, `pentatonic_major`, `pentatonic_minor`, `chromatic` (default: `major`)
- `--out`    : path file output (default: `hasil_autotune.wav`)
- `--speed`  : retune speed 0.0–1.0 (default: `0.5`)

---

## Isi Folder

```
├── autotune_core.py     -> Mesin inti (deteksi key + pitch correction + Hann crossfade)
├── autotune_cli.py       -> Versi Command Line (CLI)
├── autotune_gui.py       -> Versi GUI modern dengan audio player
├── requirements.txt      -> Daftar library Python yang dibutuhkan
├── install.bat            -> Installer otomatis (Windows)
├── run_gui.bat             -> Shortcut buka GUI (Windows)
└── README.md               -> Dokumentasi ini
```

## Lisensi
MIT, lihat [LICENSE](LICENSE).

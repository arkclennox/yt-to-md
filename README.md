# yt-to-md

CLI ringan untuk mengekspor **poin-poin penting** dari video tutorial YouTube menjadi file Markdown (`.md`) **tanpa mengunduh file video**.

## Cara Kerja
1. Mengambil metadata (judul, channel, durasi, *chapters*) via `yt-dlp --dump-json --skip-download` (hanya teks JSON, bukan video).
2. Mengambil transkrip teks langsung via `youtube-transcript-api`.
3. Menyaring & merangkum **khusus poin penting tutorial** (ringkasan, prasyarat/tools, langkah-langkah ber-timestamp, perintah/kode kunci, tips).

## Cara Pakai

### 1. Mode AI (Hasil Paling Rapi — Direkomendasikan)
Set salah satu API key (Gemini API tersedia gratis di Google AI Studio):
```bash
export GEMINI_API_KEY="API_KEY_ANDA"
# atau
export OPENAI_API_KEY="API_KEY_ANDA"
```
Lalu jalankan:
```bash
yt-to-md "https://www.youtube.com/watch?v=VIDEO_ID"
```

### 2. Mode Lokal Tanpa API Key
Jika tidak mengatur API key (atau menambahkan flag `--no-ai`), CLI otomatis memakai mode ekstraktif lokal (mengambil kalimat paling informatif per *chapter*/bagian):
```bash
yt-to-md "https://www.youtube.com/watch?v=VIDEO_ID" --no-ai
```

### Opsi Tambahan
- `-o catatan.md` — tentukan nama/lokasi file output (default: `output/<judul>.md`).
- `--lang en` — ubah bahasa output ringkasan (default: `id`).
- `--sub-langs id,en` — prioritas bahasa subtitle yang diambil.

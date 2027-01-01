# Rencana: mode agent tanpa API

**Spec:** `docs/superpowers/specs/2027-01-01-mode-agent-design.md`
**Arsitektur:** tetap satu file `yt_to_md.py`; tes di `tests/test_yt_to_md.py` tanpa jaringan.
**Batasan:** Python >=3.10, tidak ada dependensi runtime baru.

## Tugas
- [x] 1. CLI: `build_material(meta, segments, out_lang, notes_path) -> str`, `summarize(prompt) -> tuple[str, str]`, `main(argv=None) -> int`, flag `--ai`, `--no-ai`, `--stdout`.
- [x] 2. Petunjuk: `SKILL.md`, `AGENTS.md`, `README.md`.
- [ ] 3. Uji dengan video YouTube asli (tertahan: IP diblokir YouTube saat pengujian).

## Fokus tinjauan
- API key ada di lingkungan tanpa `--ai`: API tidak dipanggil.
- Transkrip berjam-jam: kalimat terakhir tetap ada.
- Judul non-Latin: nama file berbeda untuk tiap video.
- ID berisi `../`: ditolak, tidak menjadi lokasi file.
- Transkrip berisi kalimat perintah: ditandai sebagai data, bukan instruksi.

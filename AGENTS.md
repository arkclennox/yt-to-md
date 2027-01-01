# Petunjuk untuk agent

- **Membuat catatan dari video YouTube:** ikuti [SKILL.md](SKILL.md).
- **Mengubah kode:** semua logika ada di `yt_to_md.py`. Jalankan tes dengan `uv run --extra dev pytest`; tes tidak memakai jaringan.
- Stdout hanya untuk hasil (lokasi file atau isi `--stdout`). Progres dan error lewat `log()` ke stderr.
- API AI hanya boleh dipanggil lewat `--ai`.

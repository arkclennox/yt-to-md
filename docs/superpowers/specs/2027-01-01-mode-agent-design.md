# Desain: mode agent tanpa API

**Tujuan:** agent AI (Claude Code, Codex, Gemini CLI, dll.) memakai yt-to-md langsung. Tool mengambil bahan, agent yang merangkum, tanpa API key.

## Perilaku
- Default: simpan `output/<judul>-<id>.transkrip.md` hanya berisi judul dan transkrip lengkap (tidak dipotong), dalam paragraf yang berakhir di ujung kalimat, dengan judul bagian hanya jika video punya chapter. URL video dan petunjuk format catatan dicetak ke stderr agar file tetap bersih.
- Stdout hanya berisi lokasi file; dengan `--stdout` berisi seluruh bahan dan tidak menulis file. Progres dan error ke stderr. Exit code: 0 sukses, 1 gagal, 2 argumen salah.
- Format catatan: isi video lengkap yang dirapikan per topik dalam paragraf pendek; bukan ringkasan, tanpa tabel, timestamp, atau komentar tambahan.
- `--ai`: rangkum lewat Gemini/OpenAI. API tidak pernah dipanggil tanpa flag ini. Jika satu penyedia gagal, coba yang lain; jika semua gagal, simpan bahan dan keluar dengan kode 1.
- `--no-ai`: mode ekstraktif lokal lama.
- `--cookies FILE|BROWSER`: opsional, memakai sesi YouTube pengguna lewat yt-dlp saat IP diblokir. Tidak pernah aktif otomatis.
- Catatan jadi disimpan di `output/<judul>-<id>.md`.
- URL tanpa `https://` diterima; ID video di nama file mencegah saling menimpa.
- Petunjuk agent: `SKILL.md` dan `AGENTS.md`. README memuat instalasi.

## Bukan tujuan
Server MCP, unduh video/audio, transkripsi video tanpa subtitle.

## Pendekatan
1. **CLI + skill (dipilih):** jalan di agent mana pun yang punya terminal, paling dekat dengan kode sekarang.
2. Server MCP: untuk agent tanpa terminal, tetapi perlu konfigurasi per aplikasi.
3. Skill saja: lebih kecil, tetapi pengambilan transkrip tidak konsisten.

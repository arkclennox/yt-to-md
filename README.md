# yt-to-md

CLI ringan agar agent AI (Claude Code, Codex, Gemini CLI, dan lainnya) bisa membuat catatan Markdown dari video tutorial YouTube, **tanpa mengunduh video dan tanpa API key**.

Tool mengambil bahannya, agent yang menulis. Hasil bawaannya isi video lengkap yang dirapikan per topik, bukan ringkasan. Minta ke agent jika ingin ringkasan atau format lain.

## Instalasi

Butuh Python 3.10+ dan [uv](https://docs.astral.sh/uv/).

```bash
uv tool install git+https://github.com/arkclennox/yt-to-md
```

Agar Claude Code mengenalinya sebagai skill:

```bash
git clone https://github.com/arkclennox/yt-to-md ~/.claude/skills/yt-to-md
```

Untuk agent lain, minta agent membaca [SKILL.md](SKILL.md).

## Cara Pakai

Cukup minta ke agent:

> Buatkan catatan dari https://www.youtube.com/watch?v=VIDEO_ID

Agent akan menjalankan:

```bash
yt-to-md "https://www.youtube.com/watch?v=VIDEO_ID"
```

Hasilnya `output/<judul>-<id>.transkrip.md`, hanya berisi judul dan transkrip lengkap dalam paragraf yang rapi, dengan judul bagian jika video punya chapter. Agent membaca file itu lalu menulis catatan ke `output/<judul>-<id>.md`.

### Satu Channel

1. Simpan semua link videonya (video biasa, live, dan Shorts) ke `output/<channel>-link.txt`:

   ```bash
   yt-to-md --channel "https://www.youtube.com/@NAMACHANNEL"
   ```

   Tambahkan `/videos`, `/shorts`, atau `/streams` di akhir link untuk satu jenis saja. Menjalankannya lagi memperbarui daftar.

2. Ambil transkripnya sedikit demi sedikit:

   ```bash
   yt-to-md --list output/NAMACHANNEL-link.txt
   ```

   Setiap sesi mengambil 25 video dengan jeda acak 20–30 detik. Jalankan perintah yang sama untuk melanjutkan; video yang transkripnya sudah ada di folder `output` dilewati. Sesi berhenti sendiri jika YouTube memblokir atau 3 video berturut-turut gagal.

   Atur dengan `--limit 10` (jumlah video) dan `--delay 60` (jeda minimal dalam detik). Belum ada batas resmi yang aman dari YouTube, jadi naikkan pelan-pelan.

`--list` menerima file teks apa pun yang berisi satu link per baris. Video tanpa transkrip dicatat di `output/tanpa-transkrip.txt` dan tidak dicoba lagi; hapus barisnya untuk mencoba ulang.

### Opsi
- `-o catatan.md`: lokasi file hasil.
- `--stdout`: cetak hasil ke stdout tanpa menulis file.
- `--lang en`: bahasa catatan (default: `id`).
- `--sub-langs id,en`: prioritas bahasa subtitle. Jika tidak ada, dipakai bahasa yang tersedia.
- `--channel URL`: simpan semua link video satu channel.
- `--list FILE`: ambil transkrip dari daftar link, dengan `--limit` dan `--delay`.
- `--cookies chrome`: pakai sesi YouTube Anda jika IP diblokir (lihat di bawah).

Stdout hanya berisi lokasi file atau isi hasil. Progres, petunjuk untuk agent, dan error masuk ke stderr. Exit code: `0` sukses, `1` gagal, `2` argumen salah.

### Jika YouTube memblokir IP

Coba lagi nanti atau dari jaringan lain. Jika tetap diblokir, Anda bisa memakai sesi YouTube sendiri:

```bash
yt-to-md "URL" --cookies chrome
```

Nilainya nama browser (`chrome`, `safari`, `firefox`, `edge`, `brave`, dan lainnya) atau lokasi file cookies. Cookies dibaca `yt-dlp` di komputer Anda dan hanya dipakai jika opsi ini ditulis.

Untuk memasukkan cookies secara manual:

1. Buka youtube.com dalam keadaan login, buka DevTools, lalu tab **Network**.
2. Muat ulang halaman, pilih permintaan `www.youtube.com`, lalu salin nilai `cookie` di **Request Headers**.
3. Simpan ke file dan jalankan (contoh macOS):

   ```bash
   (umask 077; pbpaste > ~/yt-cookies.txt)
   yt-to-md "URL" --cookies ~/yt-cookies.txt
   ```

File `cookies.txt` format Netscape juga diterima. Jangan menempelkan cookies ke chat agent.

**Risiko:** YouTube bisa membatasi akun yang dipakai, jadi sebaiknya gunakan akun cadangan. File `cookies.txt` setara dengan akses login; jangan dibagikan atau di-commit.

## Tanpa Agent

- `--no-ai`: ekstraksi lokal sederhana berdasarkan frekuensi kata.
- `--ai`: tulis catatan lewat API. Butuh `GEMINI_API_KEY` atau `OPENAI_API_KEY`; API tidak pernah dipanggil tanpa flag ini.

## Batasan

- Video harus punya subtitle, baik manual maupun otomatis.
- YouTube kadang memblokir sementara IP yang terlalu sering meminta data, terutama IP cloud atau VPN. Coba lagi nanti atau dari jaringan lain.

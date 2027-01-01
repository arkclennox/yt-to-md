#!/usr/bin/env python3
"""Ekstrak poin-poin penting dari video tutorial YouTube tanpa mengunduh video."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TranscriptSegment:
    start: float
    duration: float
    text: str


@dataclass
class VideoMetadata:
    video_id: str
    url: str
    title: str = "Untitled Video"
    channel: str = ""
    duration: int = 0
    chapters: list[dict[str, Any]] = field(default_factory=list)


def extract_video_id(url_or_id: str) -> str:
    """Ambil ID video YouTube (11 karakter) dari URL atau ID langsung."""
    value = url_or_id.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value

    parsed = urllib.parse.urlparse(value)
    host = parsed.netloc.lower()
    if "youtu.be" in host:
        vid = parsed.path.lstrip("/").split("/")[0]
        if vid:
            return vid
    if "youtube.com" in host or "youtube-nocookie.com" in host:
        qs = urllib.parse.parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            return qs["v"][0]
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live", "v"}:
            return parts[1]

    raise ValueError(f"Tidak dapat mengenali URL/ID YouTube: {url_or_id}")


def format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def slugify(text: str, max_len: int = 60) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return (slug[:max_len].rstrip("-")) or "tutorial-notes"


def fetch_metadata(url: str, video_id: str) -> VideoMetadata:
    """Ambil judul, channel, durasi, dan chapters tanpa mengunduh video."""
    meta = VideoMetadata(video_id=video_id, url=url)

    # Coba yt-dlp --dump-json --skip-download (hanya ambil metadata JSON, tidak download video)
    yt_dlp_bin = Path(sys.executable).with_name("yt-dlp")
    cmd_bin = str(yt_dlp_bin) if yt_dlp_bin.exists() else "yt-dlp"
    try:
        proc = subprocess.run(
            [cmd_bin, "--dump-json", "--skip-download", "--no-warnings", url],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            data = json.loads(proc.stdout.splitlines()[0])
            meta.title = data.get("title") or meta.title
            meta.channel = data.get("channel") or data.get("uploader") or ""
            meta.duration = int(data.get("duration") or 0)
            meta.chapters = data.get("chapters") or []
            return meta
    except Exception:
        pass

    # Fallback ringan via YouTube oEmbed (hanya judul & nama channel)
    try:
        oembed_url = (
            "https://www.youtube.com/oembed?format=json&url="
            + urllib.parse.quote(url, safe="")
        )
        with urllib.request.urlopen(oembed_url, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            meta.title = data.get("title") or meta.title
            meta.channel = data.get("author_name") or ""
    except Exception:
        pass

    return meta


def fetch_transcript(video_id: str, languages: list[str]) -> list[TranscriptSegment]:
    """Ambil transkrip teks langsung dari YouTube tanpa mengunduh video."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError as exc:
        raise RuntimeError(
            "Paket 'youtube-transcript-api' belum terpasang. Jalankan: pip install -r requirements.txt"
        ) from exc

    segments: list[TranscriptSegment] = []

    # Kompatibel dengan youtube-transcript-api v1.x dan v0.6.x
    api = YouTubeTranscriptApi()
    if hasattr(api, "list"):
        transcript_list = api.list(video_id)
        try:
            transcript = transcript_list.find_transcript(languages)
        except Exception:
            transcript = next(iter(transcript_list))
        raw_items = transcript.fetch()
    else:
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
        try:
            transcript = transcript_list.find_transcript(languages)
        except Exception:
            transcript = next(iter(transcript_list))
        raw_items = transcript.fetch()

    for item in raw_items:
        if isinstance(item, dict):
            text = str(item.get("text", "")).strip()
            start = float(item.get("start", 0.0))
            duration = float(item.get("duration", 0.0))
        else:
            text = str(getattr(item, "text", "")).strip()
            start = float(getattr(item, "start", 0.0))
            duration = float(getattr(item, "duration", 0.0))

        text = re.sub(r"\s+", " ", text).strip()
        if text and not re.fullmatch(r"\[.*?\]", text):
            segments.append(TranscriptSegment(start=start, duration=duration, text=text))

    return segments


def build_timestamped_transcript(segments: list[TranscriptSegment], max_chars: int = 45000) -> str:
    """Gabungkan segmen menjadi blok teks ber-timestamp yang ringkas untuk AI."""
    lines: list[str] = []
    bucket_start = 0.0
    bucket_words: list[str] = []

    for seg in segments:
        if not bucket_words:
            bucket_start = seg.start
        bucket_words.append(seg.text)
        if seg.start - bucket_start >= 30.0:
            lines.append(f"[{format_timestamp(bucket_start)}] {' '.join(bucket_words)}")
            bucket_words = []

    if bucket_words:
        lines.append(f"[{format_timestamp(bucket_start)}] {' '.join(bucket_words)}")

    joined = "\n".join(lines)
    if len(joined) > max_chars:
        joined = joined[:max_chars] + "\n... (transkrip dipotong karena terlalu panjang)"
    return joined


def build_tutorial_prompt(meta: VideoMetadata, transcript_text: str, out_lang: str) -> str:
    lang_label = "Bahasa Indonesia" if out_lang.lower().startswith("id") else "English"
    chapters_info = ""
    if meta.chapters:
        ch_lines = [
            f"- [{format_timestamp(ch.get('start_time', 0))}] {ch.get('title', '')}"
            for ch in meta.chapters
        ]
        chapters_info = "\nDaftar Chapter Video:\n" + "\n".join(ch_lines) + "\n"

    return f"""Kamu adalah asisten pembuat catatan materi tutorial yang ringkas, padat, dan praktis.
Tugasmu: ekstrak HANYA poin-poin penting dari transkrip video tutorial berikut dalam {lang_label}.
JANGAN menyalin seluruh isi transkrip atau basa-basi pembicara (intro panjang, promosi, sponsor, ajakan subscribe).

Judul Video: {meta.title}
Channel: {meta.channel or '-'}
{chapters_info}
Format output Markdown yang WAJIB diikuti:
## Ringkasan Singkat
(2-3 kalimat tentang apa yang dipelajari dan hasil akhirnya)

## Prasyarat & Tools
(Daftar singkat tools/library/bahan yang dibutuhkan; tulis "Tidak ada prasyarat khusus" jika tidak disebutkan)

## Poin Penting & Langkah-Langkah Tutorial
(Daftar bernomor/bullet yang runtut, padat, langsung ke inti, sertakan timestamp [MM:SS] di setiap poin utama)

## Perintah / Kode / Konsep Kunci
(Daftar perintah CLI, potongan konfigurasi, rumus, atau istilah penting yang dibahas; lewati bagian ini jika tidak ada)

## Tips & Catatan Penting
(Kesalahan umum, best practice, atau kesimpulan akhir yang ditekankan pemateri)

Transkrip:
{transcript_text}
"""


def summarize_with_gemini(prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        f"?key={urllib.parse.quote(api_key)}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


def summarize_with_openai(prompt: str, api_key: str, model: str = "gpt-4o-mini") -> str:
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": "Kamu mengekstrak poin penting dari video tutorial."},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


STOPWORDS = {
    # Indonesia
    "yang", "dan", "di", "ke", "dari", "ini", "itu", "untuk", "dengan", "pada",
    "adalah", "jadi", "kalau", "kita", "saya", "kamu", "anda", "bisa", "akan",
    "juga", "atau", "ada", "tidak", "tapi", "karena", "nah", "oke", "ya", "aja",
    "gitu", "kayak", "seperti", "sudah", "udah", "belum", "saja", "dalam", "lagi",
    # English
    "the", "and", "for", "that", "this", "with", "you", "your", "are", "from",
    "have", "will", "can", "just", "like", "here", "there", "then", "now", "going",
    "about", "what", "when", "how", "into", "they", "them", "our", "out", "all",
    "not", "but", "very", "really", "actually", "basically", "okay", "right",
}


def extractive_keypoints(meta: VideoMetadata, segments: list[TranscriptSegment], max_points: int = 12) -> str:
    """Mode offline (tanpa API key): ambil kalimat paling informatif per chapter/bagian."""
    all_words = re.findall(r"[a-zA-Z0-9_-]{3,}", " ".join(s.text.lower() for s in segments))
    freq = Counter(w for w in all_words if w not in STOPWORDS)

    def pick_best_sentence(group: list[TranscriptSegment], top_k: int = 2) -> list[tuple[float, str]]:
        # Gabung jadi potongan kalimat/frasa ~15-30 kata
        chunks: list[tuple[float, str]] = []
        buf: list[str] = []
        buf_start = group[0].start if group else 0.0
        for seg in group:
            if not buf:
                buf_start = seg.start
            buf.append(seg.text)
            if len(" ".join(buf).split()) >= 22 or seg.text.endswith((".", "?", "!")):
                chunks.append((buf_start, " ".join(buf).strip()))
                buf = []
        if buf:
            chunks.append((buf_start, " ".join(buf).strip()))

        scored = []
        for idx, (ts, text) in enumerate(chunks):
            words = [w for w in re.findall(r"[a-zA-Z0-9_-]{3,}", text.lower()) if w not in STOPWORDS]
            if len(words) < 4:
                continue
            score = sum(freq[w] for w in set(words)) / (len(words) ** 0.5)
            scored.append((score, idx, ts, text))

        top = sorted(scored, key=lambda x: x[0], reverse=True)[:top_k]
        top.sort(key=lambda x: x[1])
        return [(ts, text) for _, _, ts, text in top]

    lines = [
        "## Poin Penting (Mode Ekstraktif Tanpa AI)",
        "> *Tip: Set `GEMINI_API_KEY` atau `OPENAI_API_KEY` untuk ringkasan tutorial yang jauh lebih rapi.*",
        "",
    ]

    if meta.chapters:
        for ch in meta.chapters:
            start = float(ch.get("start_time", 0))
            end = float(ch.get("end_time", 10**9))
            title = ch.get("title", "Bagian")
            group = [s for s in segments if start <= s.start < end]
            if not group:
                continue
            lines.append(f"### [{format_timestamp(start)}] {title}")
            for ts, text in pick_best_sentence(group, top_k=2):
                lines.append(f"- **[{format_timestamp(ts)}]** {text}")
            lines.append("")
    else:
        # Bagi ke beberapa segmen waktu merata
        total_dur = segments[-1].start if segments else 0
        num_buckets = min(max_points, max(3, int(total_dur // 120) + 1))
        bucket_size = max(1, len(segments) // num_buckets)
        for i in range(0, len(segments), bucket_size):
            group = segments[i : i + bucket_size]
            for ts, text in pick_best_sentence(group, top_k=1):
                lines.append(f"- **[{format_timestamp(ts)}]** {text}")

    return "\n".join(lines).strip()


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="yt-to-md",
        description="Ekstrak poin penting materi dari video tutorial YouTube (tanpa download video).",
    )
    parser.add_argument("url", help="URL atau ID video YouTube")
    parser.add_argument(
        "-o", "--output", help="Path file Markdown output (default: output/<judul>.md)"
    )
    parser.add_argument(
        "--lang",
        default="id",
        help="Bahasa output ringkasan: id atau en (default: id)",
    )
    parser.add_argument(
        "--sub-langs",
        default="id,en",
        help="Urutan prioritas bahasa subtitle dipisah koma (default: id,en)",
    )
    parser.add_argument(
        "--no-ai",
        action="store_true",
        help="Paksa mode ekstraktif lokal tanpa memanggil API AI",
    )
    args = parser.parse_args()

    try:
        video_id = extract_video_id(args.url)
    except ValueError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    canonical_url = f"https://www.youtube.com/watch?v={video_id}"
    print(f"[1/3] Mengambil metadata video ({video_id})...")
    meta = fetch_metadata(canonical_url, video_id)
    print(f"      Judul: {meta.title}")

    print("[2/3] Mengambil transkrip teks (tanpa mengunduh video)...")
    sub_langs = [s.strip() for s in args.sub_langs.split(",") if s.strip()]
    try:
        segments = fetch_transcript(video_id, sub_langs)
    except Exception as err:
        print(f"Error mengambil transkrip: {err}", file=sys.stderr)
        return 1

    if not segments:
        print("Error: Transkrip kosong atau tidak tersedia untuk video ini.", file=sys.stderr)
        return 1

    print(f"      Berhasil mengambil {len(segments)} segmen transkrip.")
    print("[3/3] Mengekstrak poin-poin penting tutorial...")

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    mode = "extractive"

    if not args.no_ai and gemini_key:
        prompt = build_tutorial_prompt(meta, build_timestamped_transcript(segments), args.lang)
        body = summarize_with_gemini(prompt, gemini_key)
        mode = "Gemini API"
    elif not args.no_ai and openai_key:
        prompt = build_tutorial_prompt(meta, build_timestamped_transcript(segments), args.lang)
        body = summarize_with_openai(prompt, openai_key)
        mode = "OpenAI API"
    else:
        body = extractive_keypoints(meta, segments)
        mode = "Ekstraktif Lokal (tanpa API key)"

    duration_str = format_timestamp(meta.duration) if meta.duration else "-"
    markdown = (
        f"# {meta.title}\n\n"
        f"- **Sumber:** {canonical_url}\n"
        f"- **Channel:** {meta.channel or '-'}\n"
        f"- **Durasi:** {duration_str}\n"
        f"- **Mode Ekstraksi:** {mode}\n\n"
        f"---\n\n"
        f"{body}\n"
    )

    out_path = Path(args.output) if args.output else Path("output") / f"{slugify(meta.title)}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(markdown, encoding="utf-8")

    print(f"\nSelesai! Poin penting disimpan ke: {out_path.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

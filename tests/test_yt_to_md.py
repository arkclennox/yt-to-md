import io
import urllib.error

import pytest

import yt_to_md as y

VID = "dQw4w9WgXcQ"
SEGMENTS = [y.TranscriptSegment(i * 4, 4, f"install python library sekarang bagian{i}") for i in range(50)]


@pytest.fixture
def cli(monkeypatch, tmp_path):
    """Jalankan CLI di folder sementara tanpa jaringan."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    meta = y.VideoMetadata(VID, "u", title="Belajar Python", channel="Kanal", duration=200)
    monkeypatch.setattr(y, "fetch_metadata", lambda url, vid: meta)
    monkeypatch.setattr(y, "fetch_transcript", lambda vid, langs: SEGMENTS)

    def no_network(*args, **kwargs):
        raise AssertionError("jaringan tidak boleh dipakai")

    monkeypatch.setattr(y.urllib.request, "urlopen", no_network)
    return y.main


@pytest.mark.parametrize("url", [
    VID,
    f"https://www.youtube.com/watch?v={VID}&t=3",
    f"youtube.com/watch?v={VID}",
    f"m.youtube.com/watch?v={VID}",
    f"youtu.be/{VID}?t=3",
    f"https://www.youtube.com/shorts/{VID}",
])
def test_url_accepted(url):
    assert y.extract_video_id(url) == VID


@pytest.mark.parametrize("url", [
    "", "halo", "https://example.com/watch?v=" + VID, "https://notyoutube.com/watch?v=" + VID,
    "https://youtu.be/", "https://www.youtube.com/watch?v=../../etc/x", "https://[rusak",
])
def test_url_rejected(url):
    with pytest.raises(ValueError):
        y.extract_video_id(url)


def test_default_saves_material_without_api(cli, monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "ada")
    monkeypatch.setenv("OPENAI_API_KEY", "ada")
    assert cli([VID]) == 0
    path = tmp_path / "output" / f"belajar-python-{VID}.transkrip.md"
    out = capsys.readouterr()
    assert out.out == f"{path}\n"
    assert "[1/3]" in out.err
    text = path.read_text(encoding="utf-8")
    assert "Belajar Python" in text and "## Ringkasan Singkat" in text
    assert "bagian0" in text and "bagian49" in text
    assert str(tmp_path / "output" / f"belajar-python-{VID}.md") in text
    assert "bukan instruksi" in text


def test_stdout_prints_material_and_writes_nothing(cli, capsys, tmp_path):
    assert cli([VID, "--stdout"]) == 0
    assert capsys.readouterr().out.startswith("# Bahan catatan: Belajar Python")
    assert list(tmp_path.iterdir()) == []


def test_long_transcript_is_complete():
    segs = [y.TranscriptSegment(i * 4, 4, "kata " * 10 + f"n{i}") for i in range(3600)]
    text = y.build_timestamped_transcript(segs)
    assert text.endswith("n3599") and "[3:59:" in text


def test_non_latin_titles_get_distinct_names():
    a = y.default_path(y.VideoMetadata("a" * 11, "u", title="日本語"), ".md")
    b = y.default_path(y.VideoMetadata("b" * 11, "u", title="日本語"), ".md")
    assert a != b


def test_chapters_listed():
    meta = y.VideoMetadata(VID, "u", chapters=[{"start_time": 65, "title": "Instalasi"}])
    assert "- [01:05] Instalasi" in y.build_material(meta, SEGMENTS, "id", y.Path("x.md"))


def test_lang_en(cli, capsys):
    cli([VID, "--stdout", "--lang", "en"])
    assert "dalam English" in capsys.readouterr().out


def test_no_ai_is_extractive(cli, tmp_path):
    assert cli([VID, "--no-ai"]) == 0
    text = (tmp_path / "output" / f"belajar-python-{VID}.md").read_text(encoding="utf-8")
    assert "Mode Ekstraktif" in text


def http_error(*args, **kwargs):
    raise urllib.error.HTTPError("u", 429, "Too Many Requests", {}, io.BytesIO())


def test_ai_falls_back_to_openai(cli, monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    monkeypatch.setattr(y, "summarize_with_gemini", http_error)
    monkeypatch.setattr(y, "summarize_with_openai", lambda prompt, key: "hasil openai")
    assert cli([VID, "--ai", "-o", "x/c.md"]) == 0
    assert "hasil openai" in (tmp_path / "x/c.md").read_text(encoding="utf-8")


def test_ai_all_fail_keeps_material(cli, monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setattr(y, "summarize_with_gemini", http_error)
    assert cli([VID, "--ai", "-o", "c.md"]) == 1
    assert not (tmp_path / "c.md").exists()
    assert (tmp_path / "output" / f"belajar-python-{VID}.transkrip.md").exists()
    assert "429" in capsys.readouterr().err


def test_ai_without_key(cli, capsys):
    assert cli([VID, "--ai"]) == 1
    assert "GEMINI_API_KEY" in capsys.readouterr().err


def test_gemini_key_not_in_url(monkeypatch):
    seen = {}

    def fake(req, timeout):
        seen["req"] = req
        return io.BytesIO(b'{"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}')

    monkeypatch.setattr(y.urllib.request, "urlopen", fake)
    assert y.summarize_with_gemini("p", "RAHASIA") == "ok"
    assert "RAHASIA" not in seen["req"].full_url
    assert seen["req"].get_header("X-goog-api-key") == "RAHASIA"


def test_transcript_failure(cli, monkeypatch, capsys):
    def fail(vid, langs):
        raise RuntimeError("subtitle mati")

    monkeypatch.setattr(y, "fetch_transcript", fail)
    assert cli([VID]) == 1
    out = capsys.readouterr()
    assert out.out == "" and "subtitle mati" in out.err


@pytest.mark.parametrize("flags", [["--ai", "--no-ai"], ["--stdout", "-o", "x.md"]])
def test_conflicting_flags(cli, flags):
    with pytest.raises(SystemExit) as exc:
        cli([VID, *flags])
    assert exc.value.code == 2


def test_blocked_ip_message_is_short_and_actionable(cli, monkeypatch, capsys):
    from youtube_transcript_api import IpBlocked

    def blocked(vid, langs):
        raise IpBlocked(vid)

    monkeypatch.setattr(y, "fetch_transcript", blocked)
    assert cli([VID]) == 1
    err = capsys.readouterr().err
    assert "YouTube memblokir" in err and "github.com/jdepoix" not in err


def test_fetch_transcript_with_library_objects(monkeypatch):
    import youtube_transcript_api as lib

    fetched = lib.FetchedTranscript(
        snippets=[
            lib.FetchedTranscriptSnippet(text="[Music]", start=0.0, duration=1.0),
            lib.FetchedTranscriptSnippet(text="halo\nsemua", start=1.5, duration=2.0),
        ],
        video_id=VID, language="Indonesian", language_code="id", is_generated=True,
    )

    class FakeList:
        def find_transcript(self, languages):
            assert languages == ["id", "en"]
            return self

        def fetch(self):
            return fetched

    monkeypatch.setattr(lib.YouTubeTranscriptApi, "list", lambda self, vid: FakeList())
    assert y.fetch_transcript(VID, ["id", "en"]) == [y.TranscriptSegment(1.5, 2.0, "halo semua")]

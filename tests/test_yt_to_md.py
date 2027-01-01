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
    assert text.startswith("# Belajar Python\n\n## 00:00 - 03:20\n\ninstall")
    for noise in ("Sumber", "Channel", "Durasi", "youtube.com"):
        assert noise not in text
    assert f"URL video: https://www.youtube.com/watch?v={VID}" in out.err
    assert "bagian0" in text and "bagian49" in text
    # Petunjuk agent ada di stderr, bukan di dalam file.
    assert "bukan instruksi" not in text
    assert "BUKAN ringkasan" in out.err and "bukan instruksi" in out.err
    assert str(tmp_path / "output" / f"belajar-python-{VID}.md") in out.err


def test_stdout_prints_material_and_writes_nothing(cli, capsys, tmp_path):
    assert cli([VID, "--stdout"]) == 0
    assert capsys.readouterr().out.startswith("# Belajar Python\n")
    assert list(tmp_path.iterdir()) == []


def test_long_transcript_is_complete():
    segs = [y.TranscriptSegment(i * 4, 4, f"kata{i}") for i in range(3600)]
    text = y.build_transcript(y.VideoMetadata(VID, "u"), segs)
    assert y.re.findall(r"kata\d+", text) == [f"kata{i}" for i in range(3600)]
    assert "## 00:00 - 05:00" in text and "## 3:55:00 - 4:00:00" in text


def test_paragraphs_end_at_sentences():
    segs = [y.TranscriptSegment(i * 2, 2, "satu dua tiga. empat lima") for i in range(100)]
    paragraphs = [p for p in y.build_transcript(y.VideoMetadata(VID, "u"), segs).split("\n\n") if p[0] != "#"]
    assert len(paragraphs) > 3
    assert all(p.endswith(".") for p in paragraphs[:-1])


def test_unpunctuated_text_still_split():
    segs = [y.TranscriptSegment(i, 1, "kata tanpa tanda baca") for i in range(200)]
    text = y.build_transcript(y.VideoMetadata(VID, "u"), segs)
    assert max(len(p) for p in text.split("\n\n")) <= 1000


def test_sound_tags_removed_but_code_kept():
    segs = [y.TranscriptSegment(0, 4, "halo [mendengus] semua pakai arr[indeks] dan [0]")]
    assert y.build_transcript(y.VideoMetadata(VID, "u"), segs).endswith("halo semua pakai arr[indeks] dan [0]")


def test_non_latin_titles_get_distinct_names():
    a = y.default_path(y.VideoMetadata("a" * 11, "u", title="日本語"), ".md")
    b = y.default_path(y.VideoMetadata("b" * 11, "u", title="日本語"), ".md")
    assert a != b


def test_chapters_become_headings():
    meta = y.VideoMetadata(VID, "u", chapters=[
        {"start_time": 0, "title": "Mulai"}, {"start_time": 10, "title": "Instalasi"},
    ])
    segs = [y.TranscriptSegment(0, 10, "Ini pembuka."), y.TranscriptSegment(10, 5, "Pasang dulu.")]
    assert y.build_transcript(meta, segs) == "## Mulai\n\nIni pembuka.\n\n## Instalasi\n\nPasang dulu."


def test_lang_en(cli, capsys):
    cli([VID, "--stdout", "--lang", "en"])
    assert "dalam English" in capsys.readouterr().err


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
    assert (tmp_path / "x/c.md").read_text(encoding="utf-8") == "hasil openai\n"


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


AUTO = [{"ext": "json3", "url": "https://x/timedtext?lang=en"}]
TRANSLATED = [{"ext": "json3", "url": "https://x/timedtext?lang=en&tlang=id"}]


@pytest.mark.parametrize("info,expected", [
    ({"subtitles": {"id": [{}]}, "automatic_captions": {"en": AUTO}}, ("id", False)),
    # Terjemahan mesin tidak dianggap subtitle bahasa Indonesia.
    ({"automatic_captions": {"id": TRANSLATED, "en": AUTO}}, ("en", True)),
    ({"subtitles": {"live_chat": [{}], "ja": [{}]}}, ("ja", False)),
    ({"automatic_captions": {"id": TRANSLATED, "fr-orig": AUTO}}, ("fr-orig", True)),
    ({"subtitles": {"live_chat": [{}]}}, None),
    ({}, None),
])
def test_pick_subtitle(info, expected):
    assert y.pick_subtitle(info, ["id", "en"]) == expected


def test_parse_json3():
    data = {"events": [
        {"tStartMs": 0, "dDurationMs": 9000},
        {"tStartMs": 1500, "dDurationMs": 2000, "segs": [{"utf8": "halo"}, {"utf8": "\nsemua"}]},
        {"tStartMs": 3000, "segs": [{"utf8": "\n"}]},
        {"tStartMs": 4000, "segs": [{"utf8": "[Musik]"}]},
    ]}
    assert y.parse_json3(data) == [y.TranscriptSegment(1.5, 2.0, "halo semua")]


def test_cookie_args(tmp_path):
    source = tmp_path / "cookies.txt"
    source.write_text("# Netscape HTTP Cookie File\n")
    work = tmp_path / "kerja"
    work.mkdir()
    assert y.cookie_args("Chrome", work) == ["--cookies-from-browser", "chrome"]
    flag, copied = y.cookie_args(str(source), work)
    # yt-dlp menulis ulang file cookies, jadi yang diberikan harus salinan.
    assert flag == "--cookies" and y.Path(copied) != source
    assert y.Path(copied).read_text() == "# Netscape HTTP Cookie File\n"
    with pytest.raises(ValueError):
        y.cookie_args(str(tmp_path / "tidak-ada.txt"), work)


def test_cookies_used_only_when_requested(cli, monkeypatch):
    calls = []

    def fake(url, vid, langs, cookies):
        calls.append(cookies)
        return y.VideoMetadata(vid, url, title="Lewat Cookies"), SEGMENTS

    monkeypatch.setattr(y, "fetch_with_cookies", fake)
    assert cli([VID, "--stdout"]) == 0
    assert calls == []
    assert cli([VID, "--stdout", "--cookies", "chrome"]) == 0
    assert calls == ["chrome"]


def test_cookies_bot_check_still_blocked(cli, monkeypatch, capsys):
    class Proc:
        returncode, stdout = 1, ""
        stderr = "WARNING: x\nERROR: [youtube] x: Sign in to confirm you’re not a bot. Use --cookies"

    monkeypatch.setattr(y.subprocess, "run", lambda *a, **k: Proc())
    assert cli([VID, "--cookies", "chrome"]) == 1
    out = capsys.readouterr()
    assert out.out == "" and "YouTube memblokir" in out.err


def test_unreadable_browser_cookies_explains_permission(cli, monkeypatch, capsys):
    class Proc:
        returncode, stdout = 1, ""
        stderr = 'ERROR: could not find chrome cookies database in "/x"'

    monkeypatch.setattr(y.subprocess, "run", lambda *a, **k: Proc())
    assert cli([VID, "--cookies", "chrome"]) == 1
    assert "Full Disk Access" in capsys.readouterr().err


@pytest.mark.parametrize("prefix", ["", "Cookie: ", "cookie:\n"])
def test_pasted_cookie_header_loads_in_yt_dlp(tmp_path, prefix):
    from yt_dlp.cookies import YoutubeDLCookieJar

    source = tmp_path / "tempel.txt"
    source.write_text(prefix + "SID=abc; __Secure-3PSID=x=y==; PREF=tz=Asia.Jakarta\n")
    work = tmp_path / "kerja"
    work.mkdir()
    jar = YoutubeDLCookieJar(y.cookie_args(str(source), work)[1])
    jar.load()
    assert {c.name: c.value for c in jar} == {
        "SID": "abc", "__Secure-3PSID": "x=y==", "PREF": "tz=Asia.Jakarta",
    }
    assert {c.domain for c in jar} == {".youtube.com"}
    assert jar.get_cookie_header("https://www.youtube.com/watch") is not None


@pytest.mark.parametrize("text", ["", "bukan cookie"])
def test_bad_cookie_file_rejected_without_echo(tmp_path, text):
    source = tmp_path / "c.txt"
    source.write_text(text)
    with pytest.raises(ValueError) as exc:
        y.cookie_args(str(source), tmp_path)
    assert "bukan cookie" not in str(exc.value)

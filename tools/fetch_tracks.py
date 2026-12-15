#!/usr/bin/env python3
"""Find each track from data/playlist.tsv on YouTube, download best audio and convert it to WAV in tracks/.

    python tools/fetch_tracks.py --dry-run        # only show which video was picked for each track
    python tools/fetch_tracks.py [--only 3 7]     # download + convert (skips tracks whose WAV already exists)
    python tools/fetch_tracks.py --url 3=https://youtu.be/...   # force a specific video for track 3

playlist.tsv columns: artists, title, duration (m:ss, as shown in Spotify), url (optional), trim (optional).
A filled url pins the approved video; an empty one means "search YouTube" - after checking the pick with
--dry-run, paste its URL into the row so every machine downloads the same version.
trim "START-END" in seconds (either side may be empty) cuts a music video down to the song, e.g. "-163".
Row N becomes "NN Artist - Title.wav". Rows that repeat an earlier row's url and trim (the same song in
several slots, each with its own cut) are not downloaded again: the earlier WAV is copied.
Sources (.webm/.m4a from yt-dlp -f ba) are kept in tracks/_src/. Requires yt-dlp and ffmpeg on PATH.
"""
import argparse
import csv
import re
import shutil
import subprocess
from pathlib import Path

from common import REPO

PLAYLIST = REPO / "data" / "playlist.tsv"
TRACKS_DIR = REPO / "tracks"
SRC_DIR = TRACKS_DIR / "_src"
SEARCH_N = 10
BAD_WORDS = ("remix", "speed", "sped", "slowed", "reverb", "reaction", "реакция", "разбор", "breakdown",
             "cover", "кавер", "karaoke", "караоке", "instrumental", "минус", "live", "лайв", "концерт",
             "8d", "nightcore", "bass boost", "mashup", "мэшап", "tiktok", "1 hour", "1 час")


def seconds(mmss):
    m, s = mmss.split(":")
    return int(m) * 60 + int(s)


def safe_name(text):
    return re.sub(r'[<>:"/\\|?*]', "_", text).strip(" .")


def load_playlist():
    with PLAYLIST.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    return [{"n": i, "artists": [a.strip() for a in r["artists"].split(",")], "title": r["title"].strip(),
             "duration": seconds(r["duration"]), "url": (r.get("url") or "").strip(),
             "trim": (r.get("trim") or "").strip()}
            for i, r in enumerate(rows, 1)]


def search(track):
    query = f"{' '.join(track['artists'])} {track['title']}"
    # --encoding: on Windows yt-dlp otherwise prints in the console code page (e.g. cp1251) when piped
    out = subprocess.run(["yt-dlp", "--encoding", "utf-8", "--flat-playlist", "--print", "%(id)s\t%(duration)s\t%(channel)s\t%(title)s",
                          f"ytsearch{SEARCH_N}:{query}"], capture_output=True, text=True, encoding="utf-8")
    results = []
    for line in out.stdout.splitlines():
        vid, dur, channel, title = (line.split("\t", 3) + ["", "", ""])[:4]
        try:
            dur = float(dur)
        except ValueError:
            continue
        results.append({"id": vid, "duration": dur, "channel": channel, "title": title})
    return results


def score(track, r):
    """Lower is better. Duration match dominates; artist channel / Topic and a clean title break ties."""
    low_title, low_channel = r["title"].lower(), r["channel"].lower()
    diff = abs(r["duration"] - track["duration"])
    s = diff if diff <= 4 else 20 + diff
    if any(w in low_title and w not in track["title"].lower() for w in BAD_WORDS):
        s += 100
    if track["title"].lower() not in low_title:
        s += 30
    if any(a.lower() in low_channel for a in track["artists"]) or low_channel.endswith("- topic"):
        s -= 3
    return s


def pick(track):
    results = search(track)
    if not results:
        return None, None
    best = min(results, key=lambda r: score(track, r))
    return best, score(track, best)


class StepFailed(Exception):
    pass


def run(cmd):
    if subprocess.run(cmd).returncode != 0:
        raise StepFailed(cmd[0])


def download_and_convert(track, url, wav):
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    stem = wav.stem
    # Keep the pinned recording if the default audio format fails to download.
    for audio_format in ("ba", "ba[ext=m4a]"):
        result = subprocess.run(
            ["yt-dlp", "--remote-components", "ejs:github", "-f", audio_format, "--no-playlist",
             "--encoding", "utf-8", "--no-simulate", "--print", "after_move:filepath",
             "-o", str(SRC_DIR / f"{stem}.%(ext)s"), url],
            stdout=subprocess.PIPE, text=True, encoding="utf-8")
        paths = result.stdout.splitlines()
        if result.returncode == 0 and paths and Path(paths[-1]).is_file():
            src = Path(paths[-1])
            break
    else:
        raise StepFailed("yt-dlp produced no file")
    # 2. WAV 24-bit / 48 kHz, optionally trimmed to the song (playlist.tsv "trim" = "START-END")
    start, _, end = track["trim"].partition("-")
    cut = (["-ss", start] if start else []) + (["-to", end] if end else [])
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), *cut, "-vn",
         "-c:a", "pcm_s24le", "-ar", "48000", str(wav)])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="only print the chosen videos")
    ap.add_argument("--only", type=int, nargs="+", metavar="N", help="process only these playlist rows")
    ap.add_argument("--url", action="append", default=[], metavar="N=URL", help="use this video for row N")
    ap.add_argument("--force", action="store_true", help="re-download even if the WAV exists")
    args = ap.parse_args()

    forced = {}
    for item in args.url:
        n, _, url = item.partition("=")
        forced[int(n)] = url
    all_tracks = load_playlist()
    tracks = [t for t in all_tracks if not args.only or t["n"] in args.only]
    wav_of = {t["n"]: TRACKS_DIR / (safe_name(f"{t['n']:02d} {', '.join(t['artists'])} - {t['title']}") + ".wav")
              for t in all_tracks}
    first_by_source = {}
    for t in all_tracks:
        if t["url"]:
            first_by_source.setdefault((t["url"], t["trim"]), t["n"])
    doubtful, failed = [], []
    for t in tracks:
        wav = wav_of[t["n"]]
        name = wav.stem
        if wav.exists() and not args.force and not args.dry_run:
            print(f"[{t['n']:02d}] exists, skip: {wav.name}")
            continue
        original = first_by_source.get((t["url"], t["trim"])) if t["url"] else None
        if original is not None and original != t["n"]:
            src = wav_of[original]
            print(f"[{t['n']:02d}] same source as [{original:02d}], copy: {src.name}")
            if not args.dry_run:
                if not src.exists():
                    failed.append(t["n"])
                    print(f"[{t['n']:02d}] FAILED: {src.name} not downloaded yet, fetch row {original} first")
                else:
                    shutil.copyfile(src, wav)
            continue
        if t["n"] in forced:
            url, info = forced[t["n"]], "(forced URL)"
        elif t["url"]:
            url, info = t["url"], "(pinned in playlist.tsv)"
        else:
            best, s = pick(t)
            if not best:
                doubtful.append(t["n"])
                print(f"[{t['n']:02d}] NOT FOUND: {name}")
                continue
            url = f"https://www.youtube.com/watch?v={best['id']}"
            flag = "" if s <= 4 else "  <-- CHECK"
            if flag:
                doubtful.append(t["n"])
            info = (f"{best['duration']:.0f}s vs {t['duration']}s  [{best['channel']}] {best['title']}{flag}")
        print(f"[{t['n']:02d}] {name}\n     {url}  {info}")
        if not args.dry_run:
            try:
                download_and_convert(t, url, wav)
            except StepFailed as e:
                failed.append(t["n"])
                print(f"[{t['n']:02d}] FAILED ({e}), skipped")
    if failed:
        print(f"\nFailed (age-restricted/unavailable? give another URL with --url N=...): {' '.join(map(str, failed))}")
    if doubtful:
        print(f"\nCheck these rows manually (use --url N=...): {' '.join(map(str, doubtful))}")


if __name__ == "__main__":
    main()

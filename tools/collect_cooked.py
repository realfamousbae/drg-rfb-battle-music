#!/usr/bin/env python3
"""Copy the cooked SoundWaves and Sound Cues listed in build/import into a folder ready for packing.

    python tools/collect_cooked.py --cooked "<FSD project>/Saved/Cooked/WindowsNoEditor" --clean
    python tools/collect_cooked.py --cooked "<Package Project output>/WindowsNoEditor" --layout drgpacker --clean

Keeping the pak to audio assets only is what lets the game auto-verify the mod,
so everything that is not a slot from build/import/manifest.csv or a cue from build/import/cues.csv
is left out (the master cues in /Game/_RFB stay in the project). The PowerShell build records the
validated cook and checks those files again when resuming with -SkipCook.

Layouts:
  repak      pak/RFB_BattleMusic_P/FSD/Content/...  -> repak pack --version V11 pak/RFB_BattleMusic_P
  drgpacker  pak/RFB_BattleMusic_P/Content/...      -> drag the folder onto DRGPacker's _Repack.bat
"""
import argparse
import os
import shutil
from pathlib import Path

from common import (BUILD_CUES_CSV, COOK_DONE, COOK_STARTED, CUES_DONE, MANIFEST_CSV, REPO, WAVES_DONE,
                    check_stage, clear_stage, die, file_sha256, read_csv, record_stage, stage_inputs)

REQUIRED_EXTS = (".uasset", ".uexp")
OPTIONAL_EXTS = (".ubulk", ".uptnl")


def find_content_dir(cooked):
    for candidate in (cooked, cooked / "Content", cooked / "FSD" / "Content",
                      cooked / "WindowsNoEditor" / "FSD" / "Content"):
        if candidate.name == "Content" and candidate.is_dir():
            return candidate
    die(f"no cooked FSD/Content folder under {cooked}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cooked", type=Path, required=True,
                    help="cooked output: .../WindowsNoEditor, .../WindowsNoEditor/FSD or .../FSD/Content")
    ap.add_argument("--layout", choices=["repak", "drgpacker"], default="repak")
    ap.add_argument("--out", type=Path, default=REPO / "pak" / "RFB_BattleMusic_P",
                    help="folder to fill; its name becomes the pak name, so keep the _P suffix")
    ap.add_argument("--clean", action="store_true", help="delete --out first")
    stage = ap.add_mutually_exclusive_group()
    stage.add_argument("--begin-cook", action="store_true", help="check imports and invalidate the old cook")
    stage.add_argument("--record-cook", action="store_true", help="validate and record a completed cook")
    stage.add_argument("--require-cook", action="store_true", help="require a matching cook before collecting")
    args = ap.parse_args()

    if not args.out.name.endswith("_P"):
        die(f"--out folder name must end with _P (the game ignores paks without it): {args.out.name}")
    if not MANIFEST_CSV.exists():
        die(f"{MANIFEST_CSV.relative_to(REPO)} not found - run tools/prepare_tracks.py build first")
    dest_content = args.out / "FSD" / "Content" if args.layout == "repak" else args.out / "Content"

    rows = read_csv(MANIFEST_CSV)
    cues = read_csv(BUILD_CUES_CSV) if BUILD_CUES_CSV.exists() else []
    if cues and not check_stage(CUES_DONE, stage_inputs(MANIFEST_CSV, BUILD_CUES_CSV)):
        die("cue build missing or stale: run ue_cues.py for the current manifests and project")
    require_stages = args.begin_cook or args.record_cook or args.require_cook
    if require_stages:
        volume = os.environ.get("RFB_VOLUME", "").strip()
        if not check_stage(WAVES_DONE, stage_inputs(MANIFEST_CSV) + volume + "\n"):
            die("wave import missing or stale: run ue_import.py for the current manifest, project and volume")
        for row in rows:
            wav = REPO / row["wav"]
            if not wav.is_file() or file_sha256(wav) != row["wav_sha256"]:
                die(f"missing or changed WAV: {wav}")
        inputs = [WAVES_DONE] + ([CUES_DONE] if cues else [])
        cook_signature = stage_inputs(*inputs) + str(args.cooked.resolve()) + "\n"
    if args.begin_cook:
        clear_stage(COOK_DONE)
        record_stage(COOK_STARTED, cook_signature)
        return

    content = find_content_dir(args.cooked)
    paths = {row["asset_path"] for row in rows}
    for cue in cues:
        if set(cue["waves"].split()) - paths:
            die(f"cue references waves outside the manifest: {cue['cue_path']}")
    files, missing = [], []
    for path in [r["asset_path"] for r in rows] + [c["cue_path"] for c in cues]:
        rel = path[len("/Game/"):]
        for ext in REQUIRED_EXTS + OPTIONAL_EXTS:
            src = content / (rel + ext)
            if src.is_file() and src.stat().st_size:
                files.append((src, dest_content / (rel + ext)))
            elif ext in REQUIRED_EXTS:
                missing.append(src)
    if missing:
        die("cooked files missing (did the cook include these assets?):\n  " +
            "\n  ".join(str(m) for m in missing))
    if require_stages:
        signature = cook_signature + "".join(
            f"{src.relative_to(content).as_posix()} {file_sha256(src)}\n" for src, _ in files)
        if args.record_cook:
            if not check_stage(COOK_STARTED, cook_signature):
                die("cook inputs changed or were never validated")
            started = COOK_STARTED.stat().st_mtime_ns
            stale = [str(src) for src, _ in files if src.stat().st_mtime_ns < started]
            if stale:
                die("cooked files predate this cook:\n  " + "\n  ".join(stale))
            record_stage(COOK_DONE, signature)
            clear_stage(COOK_STARTED)
            return
        if not check_stage(COOK_DONE, signature):
            die("cook missing, stale or modified: run build.ps1 without -SkipCook")

    if args.out.exists() and any(args.out.iterdir()):
        if not args.clean:
            die(f"{args.out} is not empty - pass --clean to rebuild it")
        shutil.rmtree(args.out)
    total = 0
    for src, dst in files:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        total += src.stat().st_size
    copied = len(files)

    sound_control = content / "Audio" / "SoundControl"
    if sound_control.is_dir() and any(sound_control.rglob("*.uasset")):
        print("warning: Audio/SoundControl was cooked - add it to 'Directories to never cook'. "
              "It is not copied into the pak, but the setting keeps cooks clean.")

    print(f"{len(rows)} SoundWaves, {len(cues)} SoundCues, {copied} files, {total / 1024 / 1024:.1f} MiB -> {args.out}")
    if args.layout == "repak":
        print(f"next: repak pack --version V11 \"{args.out}\"")
    else:
        print(f"next: drag \"{args.out}\" onto DRGPacker's _Repack.bat")


if __name__ == "__main__":
    main()

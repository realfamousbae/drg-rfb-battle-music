"""Import build/import/*.wav into the Audio-Modding-Template project as the vanilla mission-music SoundWaves.

Runs inside Unreal Editor 4.27 (embedded Python 3.7) with the "Python Editor Script Plugin" and
"Editor Scripting Utilities" plugins enabled. Either:
  - Editor: File > Execute Python Script... > tools/ue_import.py
  - Commandlet (editor closed):
      UE4Editor-Cmd.exe <path>/FSD.uproject -run=pythonscript -script=<repo>/tools/ue_import.py

Every WAV is imported under its exact vanilla path and name, then the SoundWave gets the vanilla
properties recorded by scan_slots.py: bStreaming (on for the *_Master_* waves, off for the looping
pressure waves), bLooping (never set on vanilla waves; the Sound Cue loops them). Mission-music waves
carry no SoundClass or attenuation - the cue does - so none is set unless the slot table has a /Game/ path.
RFB_VOLUME (build.ps1 -Volume) sets a volume multiplier on every wave.
"""
import csv
import os
import sys

import unreal

DEFAULT_COMPRESSION_QUALITY = 80  # UE default is 40; music deserves more

try:
    REPO = os.environ.get("RFB_REPO") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
except NameError:
    REPO = os.environ.get("RFB_REPO", "")
VOLUME = os.environ.get("RFB_VOLUME", "").strip()
sys.path.insert(0, os.path.join(REPO, "tools"))
from common import CUES_DONE, COOK_DONE, MANIFEST_CSV, WAVES_DONE, clear_stage, file_sha256, record_stage, stage_inputs


def log(msg):
    unreal.log("[rfb-battle-music] " + msg)


def as_bool(value):
    return str(value).strip().lower() in ("true", "1", "yes")


def load_ref(path, kind):
    if not path or not path.startswith("/Game/"):
        return None
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        raise RuntimeError("{} {} not found in the project - copy Audio/SoundControl from the template".format(kind, path))
    return unreal.EditorAssetLibrary.load_asset(path)


def set_prop(wave, name, value):
    try:
        wave.set_editor_property(name, value)
    except Exception as e:
        raise RuntimeError("{}: could not set {}: {}".format(wave.get_name(), name, e)) from e


def apply_vanilla_props(wave, row):
    sound_class = load_ref(row.get("sound_class"), "SoundClass")
    if sound_class:
        set_prop(wave, "sound_class_object", sound_class)
    attenuation = load_ref(row.get("attenuation"), "SoundAttenuation")
    if attenuation:
        set_prop(wave, "attenuation_settings", attenuation)
    set_prop(wave, "volume", float(VOLUME or 1))
    set_prop(wave, "compression_quality", int(row.get("compression_quality") or DEFAULT_COMPRESSION_QUALITY))
    set_prop(wave, "looping", as_bool(row.get("looping")))
    if row.get("streaming"):
        set_prop(wave, "streaming", as_bool(row["streaming"]))


def imported_wave(task, asset_path):
    # UE 4.27 can report a reimport in ImportedObjectPaths but leave Result empty.
    # Never load the target by name alone: an older wave may already exist there.
    objects = task.get_editor_property("result")
    if not objects:
        paths = list(task.get_editor_property("imported_object_paths"))
        if len(paths) != 1 or paths[0].split(".", 1)[0] != asset_path:
            raise RuntimeError("expected one imported wave at {}, got {}".format(asset_path, paths))
        objects = [unreal.EditorAssetLibrary.load_asset(paths[0])]
    if len(objects) != 1 or not isinstance(objects[0], unreal.SoundWave):
        raise RuntimeError("import did not produce one SoundWave: " + asset_path)
    wave = objects[0]
    if wave.get_path_name().split(".", 1)[0] != asset_path:
        raise RuntimeError("import produced unexpected SoundWave path: " + wave.get_path_name())
    return wave


def main():
    for marker in (WAVES_DONE, CUES_DONE, COOK_DONE):
        clear_stage(marker)
    if not MANIFEST_CSV.is_file():
        raise RuntimeError("manifest not found: {} - run `python tools/prepare_tracks.py build` first "
                           "(or set RFB_REPO to the repo path)".format(MANIFEST_CSV))
    signature = stage_inputs(MANIFEST_CSV) + VOLUME + "\n"
    with MANIFEST_CSV.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    log("importing {} slots from {}".format(len(rows), MANIFEST_CSV) + (", volume x{}".format(VOLUME) if VOLUME else ""))

    tasks = []
    for row in rows:
        wav = os.path.join(REPO, row["wav"])
        if not os.path.isfile(wav) or file_sha256(wav) != row["wav_sha256"]:
            raise RuntimeError("missing or changed WAV: " + wav)
        package_dir, name = row["asset_path"].rsplit("/", 1)
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", wav)
        task.set_editor_property("destination_path", package_dir)
        task.set_editor_property("destination_name", name)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", False)
        tasks.append(task)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

    with unreal.ScopedSlowTask(len(rows), "Applying vanilla SoundWave settings") as slow:
        slow.make_dialog(True)
        for row, task in zip(rows, tasks):
            slow.enter_progress_frame(1, row["asset_path"])
            wave = imported_wave(task, row["asset_path"])
            if abs(wave.get_editor_property("duration") - float(row["duration_sec"])) > 0.02:
                raise RuntimeError("import duration does not match manifest: " + row["asset_path"])
            apply_vanilla_props(wave, row)
            if not unreal.EditorAssetLibrary.save_loaded_asset(wave, False):
                raise RuntimeError("could not save " + row["asset_path"])

    record_stage(WAVES_DONE, signature)
    log("done: {} SoundWaves imported and saved".format(len(rows)))


main()

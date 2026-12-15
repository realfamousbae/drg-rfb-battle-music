"""Shared helpers for the RFB Battle Music tooling (plain Python 3.8+, no dependencies)."""
import csv
import hashlib
import os
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data"
BUILD = REPO / "build"

SLOTS_CSV = DATA / "mission_slots.csv"
CUES_CSV = DATA / "mission_cues.csv"
MAPPING_CSV = DATA / "mapping.csv"
CUTS_CSV = DATA / "cuts.csv"
ROTATION_TRACKS_CSV = DATA / "rotation_tracks.csv"
IMPORT_DIR = BUILD / "import"
MANIFEST_CSV = IMPORT_DIR / "manifest.csv"
BUILD_CUES_CSV = IMPORT_DIR / "cues.csv"
CUES_DONE = IMPORT_DIR / "cues.done"  # written by ue_cues.py once the cues in the project are replaced
WAVES_DONE = IMPORT_DIR / "waves.done"
COOK_STARTED = IMPORT_DIR / "cook.started"
COOK_DONE = IMPORT_DIR / "cook.done"


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def stage_inputs(*paths):
    """Bind successful stages to the project and checksums of their input files."""
    return "\n".join([os.environ.get("RFB_PROJECT", "")] + [file_sha256(path) for path in paths]) + "\n"


def record_stage(path, signature):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(signature + uuid.uuid4().hex + "\n", encoding="utf-8")
    temporary.replace(path)


def check_stage(path, signature):
    return path.is_file() and path.read_text(encoding="utf-8").rsplit("\n", 2)[0] + "\n" == signature


def clear_stage(path):
    if path.exists():  # Unreal 4.27 embeds Python 3.7.
        path.unlink()

# Rotation (prepare_tracks.py --rotate): every cue of a category is replaced by a copy of a master cue that
# plays all waves of that category in random order. The masters are made by hand once in the UE project
# (docs/rotation.md); ue_cues.py checks them and copies them over the vanilla cue paths.
MASTERS_DIR = "/Game/_RFB/Masters"


def master_name(category, loops):
    return f"RFB_{category}_{'loop' if loops else 'once'}"


# Every other looping cue the mod replaces plays one wave: a copy of this master (Wave Player, looping ->
# Enveloper with a 0 -> 1 volume curve over 6 s -> Output) fades it in once, which a rendered fade cannot do
# for a wave the cue loops.
SINGLE_LOOP_MASTER = "RFB_single_loop"

# Properties copied from the vanilla SoundWave so the replacement behaves the same in game.
# Mission music waves carry no SoundClass/attenuation themselves (the Sound Cue does), but the
# columns stay so a scan of a newer game build can still record them.
WAVE_PROPS = ["sound_class", "attenuation", "volume", "compression_quality", "looping", "streaming"]
SLOT_FIELDS = ["asset_path", "name", "category", "cue", "cue_loops", "duration_sec", "shared_with"] + WAVE_PROPS
# One row per vanilla music cue (data/mission_cues.csv): what a replacement cue must keep. Empty priority /
# volume = not serialized in the vanilla asset, i.e. the engine default below.
CUE_FIELDS = ["cue_path", "name", "category", "loops", "sound_class", "submix", "priority", "volume", "waves"]
CUE_DEFAULT_PRIORITY = 1.0   # USoundBase
CUE_DEFAULT_VOLUME = 0.75    # USoundCue::VolumeMultiplier

# Where each vanilla wave is played. The folder of the wave decides the category; a few waves are
# special-cased because the game reuses them (see docs/mission-music.md).
#   ambient     Music_Level: cave background music during every mission
#   swarm       Music_Wave single cues: a Mission Control announced swarm, plays once
#   pressure    Music_Wave looping cues: sustained fights (Refinery pumping, Ommoran, Caretaker, ...)
#   extraction  Music_EndWave: run to the drop pod / wait for it
#   boss        Boss: Dreadnoughts (Elimination), Core Stone rift
#   machine     Music_SpecialEvents: Machine Event
#   endscreen   mission statistics screen
#   deepdive    screen between Deep Dive stages
#   loading     mission loading screen (shares its wave with an ambient slot)
#   memorial    Space Rig Memorial Hall (lives in Music_Level but is not mission music)
#   spacerig    Space Rig ambience, holiday sets, arcade, promotion fanfares
#   jingle      short stingers (treasure found, player down) - never replaced
CATEGORY_BY_FOLDER = {
    "Music_Level/AudioFiles": "ambient",
    "Music_Wave/AudioFilesSingle": "swarm",
    "Music_Wave/AudioFilesLooping": "pressure",
    "Music_EndWave/AudioFiles": "extraction",
    "Boss/AudioFiles": "boss",
    "Boss": "boss",
    "Music_SpecialEvents/AudioFiles": "machine",
    "Music_Menu": "deepdive",
    "SpaceRigMusic": "spacerig",
}
CATEGORY_BY_NAME = {
    "St_Action_Master_1": "endscreen",
    "St_Action_Edited_B_3": "unused",
    "DeepDives_InbetweenScreen_Music": "unused",
    "St_Goodbye_Master_1": "memorial",
    "DiscoverMusic_1": "jingle",
    # Core Stone drafts next to RC_Rift_Master3_Looping: no cue in the 1.40 pak plays them
    "RC_Rift_Looping_1": "unused",
    "RC_Rift_V2_Short_intro": "unused",
    "RC_Rift_V2_Shorter_intro": "unused",
    "RC_Rift_V3_Shorter": "unused",
    "RC_DRGS5_Rift_Final_V4_Looping_1": "unused",
    "RC_DRGS5_Rift_Final_V4_Looping_2": "unused",
}
# wave -> other cue that also plays it
SHARED_WITH = {"St_Deep_Master_1": "LoadingScreenMusic_Cue (loading)"}
# cues whose category is not the category of the wave they play
CATEGORY_BY_CUE = {"LoadingScreenMusic_Cue": "loading"}

# Slots of the mod's own waves, not in the game. The loading screen shares St_Deep_Master_1 with a cave track;
# to give it a track of its own, LoadingScreenMusic_Cue is replaced (ue_cues.py) by a copy of
# SINGLE_LOOP_MASTER that plays this wave instead.
LOADING_WAVE = "/Game/_RFB/Loading/RFB_LoadingScreen_Master"
EXTRA_SLOTS = [
    {"asset_path": LOADING_WAVE, "name": LOADING_WAVE.rsplit("/", 1)[1], "category": "loading",
     "cue": "LoadingScreenMusic_Cue", "cue_loops": "true", "duration_sec": "", "shared_with": "",
     "sound_class": "", "attenuation": "", "volume": "", "compression_quality": "", "looping": "false",
     "streaming": "true"},
]

# Categories a default build replaces. The rest keep the vanilla music unless asked for.
DEFAULT_CATEGORIES = ["swarm", "pressure", "extraction", "boss", "machine", "endscreen", "deepdive", "ambient",
                      "loading"]
MISSION_CATEGORIES = ["ambient", "swarm", "pressure", "extraction", "boss", "machine", "endscreen", "deepdive",
                      "loading"]


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if not (next(iter(r.values())) or "").startswith("#")]


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def category_of(asset_path, name):
    """Category for a wave under /Game/Audio/Music/<folder>/<name>."""
    if name in CATEGORY_BY_NAME:
        return CATEGORY_BY_NAME[name]
    rel = asset_path[len("/Game/Audio/Music/"):] if asset_path.startswith("/Game/Audio/Music/") else ""
    folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
    while folder:
        if folder in CATEGORY_BY_FOLDER:
            return CATEGORY_BY_FOLDER[folder]
        folder = folder.rsplit("/", 1)[0] if "/" in folder else ""
    return "other"


def load_slots(categories=None):
    if not SLOTS_CSV.exists():
        die(f"{SLOTS_CSV.relative_to(REPO)} not found - run tools/scan_slots.py first")
    slots = read_csv(SLOTS_CSV)
    if not slots:
        die(f"{SLOTS_CSV.relative_to(REPO)} is empty")
    slots += [dict(s) for s in EXTRA_SLOTS]
    names = [s["asset_path"] for s in slots]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        die(f"duplicate slots in {SLOTS_CSV.name}: {', '.join(sorted(dupes))}")
    for s in slots:
        if not s["asset_path"].startswith("/Game/"):
            die(f"slot asset_path must start with /Game/: {s['asset_path']}")
    if categories is not None:
        unknown = set(categories) - set(MISSION_CATEGORIES) - {"memorial", "spacerig"}
        if unknown:
            die(f"unknown categories: {', '.join(sorted(unknown))} (known: {', '.join(MISSION_CATEGORIES)})")
        slots = [s for s in slots if s["category"] in categories]
    return slots

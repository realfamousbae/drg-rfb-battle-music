# RFB Battle Music

[Русский](README.md) · **English**

This **Deep Rock Galactic** mod replaces the mission soundtrack. Version **1.2.0** includes 47 distinct
songs, with 14 in the swarm rotation and 18 in the cave rotation. The mission loading screen plays
Lida’s «Новая рок звезда».

[Track list by event](docs/tracklist.md) · [Changes in 1.2.0](CHANGELOG.md) (both in Russian)

- **Audio only.** The pak contains SoundWave and Sound Cue assets.
- **Client-side.** Only players who have the mod hear the music.
- **Smooth transitions.** Cave music resumes after a swarm. Long fights have their own loops.

A follow-up to [RFB Jukebox](https://github.com/realfamousbae/drg-rfb-jukebox-music): same pipeline,
different part of the game.

## How it works

The game starts Sound Cues from `Content/Audio/Music/**`. The mod replaces waves and cues at the same paths.
Swarm and cave cues can select from multiple SoundWaves, including the mod's extra tracks.
See [docs/mission-music.md](docs/mission-music.md) for categories, cues and durations (Russian).

| Category | Slots | Vanilla length | Loop | When it plays |
|---|---|---|---|---|
| `swarm` | 10 | 2:12 – 3:46 | 5 of 10 | announced swarm |
| `pressure` | 7 | 2:10 – 3:32 | all | long fights |
| `extraction` | 6 | 2:01 – 5:17 | all | run to the drop pod |
| `boss` | 4 | 2:15 – 4:30 | all | Dreadnoughts, Core Stone rift |
| `machine` | 1 | 1:27 | yes | Machine Event |
| `endscreen` | 1 | 2:19 | no | mission statistics screen |
| `deepdive` | 1 | 0:52 | yes | between Deep Dive stages |
| `ambient` | 14 | 4:32 – 9:05 | all | cave music |
| `loading` | 1 | shared with `ambient` in vanilla | yes | mission loading screen, separate 32-second loop |

### Slots and rotation

- Mission waves carry no SoundClass or attenuation: those live on the cue. The `*_Master_*` waves are
  streamed, the seven `pressure` loops are not (their audio sits in `.uexp`). The import reproduces these
  flags.
- Swarm and cave tracks play from their selected start to the end of the song or until the game stops
  the cue. The statistics screen plays its excerpt once. The other categories use loops.
- The game may cut mission music at the vanilla duration, as it does for the jukebox. If so, build with `-FitSlots`.
- `data/mission_slots.csv` was scanned from the live 1.40 game pak (2026-10-25). Compared to the U38P10
  template, only the Core Stone rift slot was added.
- The game picks **one cue per category for the whole mission**, so in 1.0.0 the swarm and the cave music
  play one track each for the whole run. Since 1.1.0 the release is built with the rotation
  (`-Rotate swarm,ambient`): copies of master cues with a Random node over every track of the category
  replace the vanilla cues, and the other looping cues get a fade-in: [docs/rotation.md](docs/rotation.md)
  (Russian).

## Layout

```
data/
  playlist.tsv         tracklist: artists, title, duration, YouTube link, clip trim
  cuts.csv             where each track starts (hook/drop) and where the fragment ends
  mission_slots.csv    every mission-music wave: category, cue, vanilla duration and flags
  mission_cues.csv     every music cue: path, loops, SoundClass, submix, Priority, volume, waves
  mapping.csv          which track goes into which slot (example: mapping.example.csv)
  rotation_tracks.csv  additional swarm and cave songs, by playlist row number
docs/
  mission-music.md     how the mission music system works
  rotation.md          track rotation within a mission: master cues, build
  tracklist.md         track-to-slot layout with reasons
tools/
  scan_slots.py        waves and cues from the game pak (repak unpack) or the template's Audio.zip
  fetch_tracks.py      downloads playlist.tsv tracks into tracks/ (WAV 24-bit / 48 kHz)
  find_cuts.py         suggests start/end for cuts.csv from the loudness curve and tempo
  prepare_tracks.py    loudness, cuts, loops, per-slot layout -> build/import/
  ue_import.py         imports the WAVs into the UE project as SoundWaves with vanilla flags
  ue_cues.py           rotation: copies of the master cues in place of the vanilla cues
  collect_cooked.py    takes only the slot assets (and rotation cues) from the cook
  build.ps1            everything in order: prepare -> import -> cues -> cook -> pak -> zip
modio/
  description.md       mod.io page texts and settings
  logo.png             mod.io cover image
tracks/                audio, not stored in git
CHANGELOG.md           version history
```

## Building

Requires Windows, **UE 4.27.2**, [Audio-Modding-Template](https://github.com/DRG-Modding/Audio-Modding-Template)
(with `PythonScriptPlugin` and `EditorScriptingUtilities` enabled in `FSD.uproject` and `Audio/SoundControl`
in Directories to never cook), [repak](https://github.com/trumank/repak), Python 3.8+ (standard library only),
ffmpeg and yt-dlp. The repo path must not contain spaces. For the release build, set up the
[master cues](docs/rotation.md) in the editor with 14 Wave Players per swarm master and 18 for caves.

```
python tools/fetch_tracks.py
powershell -ExecutionPolicy Bypass -File tools\build.ps1 -Project <template>\FSD.uproject -Repak <repak.exe> -Rotate swarm,ambient
```

Output: `dist\RFB_BattleMusic_P.pak` and `dist\RFB_BattleMusic.zip` for mod.io. Close the Unreal Editor
before building. The script finds UE 4.27 through the Epic Games Launcher, or pass `-UERoot`. Resume from a
later step with `-SkipPrepare`, `-SkipImport`, `-SkipCues`, `-SkipCook`.

### Build options

- `-Categories swarm,pressure,extraction,boss`: which categories to replace; the rest keep the vanilla
  music. Default: every mission category, including `ambient`.
- `-Rotate swarm,ambient`: in these categories every cue plays all tracks of the category in random order.
  The expanded playlist has 47 songs, with 14 choices for swarms and 18 for caves.
  Needs master cues made once by hand in the project: [docs/rotation.md](docs/rotation.md).
- `-NoRotationExtras`: keep rotation with the original 10/14 choices for comparison with 1.1.0.
- `-FitSlots`: render every slot at exactly its vanilla length (if the game cuts music there).
- `-Volume 1.5`: volume multiplier on every wave, if the music is quieter than vanilla in game.
- `-TargetLufs -11`: loudness target. Vanilla exports can be measured with
  `python tools/prepare_tracks.py measure <files>`.

For local testing, install the `.pak` with [mint](https://github.com/trumank/mint). Remove that test copy
before playing with the mod.io version, or the music ends up in two paks.

For each release, update `CHANGELOG.md`, attach `RFB_BattleMusic-X.Y.Z.zip` to the GitHub release
`vX.Y.Z` and include the archive’s SHA-256. Upload the same ZIP to the [existing mod on mod.io](modio/description.md).

### Tracks

- `fetch_tracks.py` downloads the best audio from the link in `playlist.tsv`. Row N becomes
  `tracks/NN Artists - Title.wav`. The `trim` column (`START-END`, seconds) cuts a music video down to the
  song.
- `fetch_tracks.py` does not download a row with the same link and trim twice: one song can sit in several
  slots with different fragments, so the file is copied.
- In `cuts.csv`, `start` and `end` mark the main excerpt in seconds. Leave `end` empty to play through
  the end of the song. Rotation ignores `end`. Loops normally blend the seconds before `start` into
  the tail. For track 44, `intro_end` marks the end of a separate instrumental intro. It plays for
  2.5 seconds before the first lyric. Run `python tools/find_cuts.py` for suggested timings based
  on the bass curve and tempo. Use `--profile N` to print the curve for a track.
- `mapping.csv`: a track per slot, by wave name or playlist row number. Slots without a row are filled
  round-robin with the remaining tracks.

## After a DRG patch

```
repak unpack -i FSD/Content/Audio/Music -o <dir> "<DRG>\FSD\Content\Paks\FSD-WindowsNoEditor.pak"
python tools/scan_slots.py <dir>\FSD\Content\Audio\Music
git diff data/mission_slots.csv data/mission_cues.csv
```

If the waves and durations didn't change, there's no need to rebuild.

---

All music belongs to its respective artists and labels. The mod is hidden and meant for friends.

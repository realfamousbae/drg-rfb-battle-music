# RFB Battle Music на Windows

## Исходная точка

- Релиз `v1.1.0`, коммит `afdc7a1`, DRG 1.40 / Steam build 26107973.
- [RFB_BattleMusic-1.1.0.zip](https://github.com/realfamousbae/drg-rfb-battle-music/releases/tag/v1.1.0), SHA-256 `546421eed1ff59ff61ece14f914a9036db5d15125bdf286682b8be796a87c7b2`. На Mac совпали хеши всех 215 файлов пака, декодированы все 45 Vorbis, включая 37 стриминговых. Источник пиликанья пока неизвестен.
- На Mac расширенный прогон на реальных записях подготовил 53 WAV и манифест 44 кью. Все WAV декодировались целиком, их хеши совпали с манифестом. Исходники лежат в локальном `tracks/`, сборочный лог — в `build/macos-prepare.log`. Эти папки исключены из Git.
- Найти копию проекта Audio-Modding-Template, UE 4.27.2, исходные WAV и repak. Сделать рабочую копию проекта. Если проекта нет, восстановить шаблон и кью по [инструкции](rotation.md). Закрыть редактор для сборки.
- Сохранить текущую ревизию (`git rev-parse HEAD`) и версию игры. В Steam проверить build ID по `steamapps\appmanifest_548430.acf`. Для сравнения держать активным один вариант пака, включая установки через mint и mod.io.

```powershell
Get-FileHash .\RFB_BattleMusic-1.1.0.zip -Algorithm SHA256
repak unpack -i FSD/Content/Audio/Music -o build\vanilla "<DRG>\FSD\Content\Paks\FSD-WindowsNoEditor.pak"
python tools\scan_slots.py build\vanilla\FSD\Content\Audio\Music --out build\live-slots.csv --cues-out build\live-cues.csv
git diff --no-index data\mission_slots.csv build\live-slots.csv
git diff --no-index data\mission_cues.csv build\live-cues.csv
```

Проверить различия путей, петель, классов и стриминга до сборки.

## Воспроизведение пиликанья

1. Запустить опубликованный 1.1.0, затем тот же сценарий на ванили. Пройти фон до смены трека, объявленный рой, возврат фона, затяжной бой, эвакуацию и загрузку. При повторе записать 20–30 секунд звука, время, тип события и активную волну, если её показывает лог/отладка. Проверить папку `%LOCALAPPDATA%\FSD\Saved\Logs`. Если команды доступны в сборке, снять `stat audiostreaming` и `au.Debug.Sounds 1`.
2. Шум на том же таймкоде — сравнить источник, `build/import` и экспорт cooked SoundWave. Шум на переходе — сравнить тот же WAV в одиночном кью, отдельно проверить переход `Looping → Random` и приглушение с `PlayWhenSilent`. Если подозрение падает на стриминг, сравнить две сборки одной волны со стримингом и без, сохраняя остальное одинаковым.
3. Подтвердить найденное исправление тем же сценарием на старых 39 песнях. Для сборки прежнего состава из текущего кода добавить `-NoRotationExtras` к команде ниже и использовать прежние образцы на 10/14. Если сбой не повторился, записать «не воспроизведён».

## Расширенный пак

Если работа начинается из архива переноса с готовым `build/import/`, распаковать его в отдельный каталог
без пробелов, например `C:\Mods\RFB-BattleMusic`. Первый запуск команды сборки ниже сделать с
`-SkipPrepare`. Скрипт проверит хеш каждого WAV перед импортом. Для повторной обработки музыки или
сборки диагностического варианта на 39 песен понадобятся исходники в `tracks/`.

```powershell
python tools\fetch_tracks.py --only 45 46 47 48 49 50 51 52
powershell -ExecutionPolicy Bypass -File tools\build.ps1 -Project C:\Mods\FSD.uproject -Repak C:\Tools\repak.exe -Rotate swarm,ambient -ModName RFB_BattleMusic_Test
repak list dist\RFB_BattleMusic_Test_P.pak
Get-FileHash dist\RFB_BattleMusic_Test.zip -Algorithm SHA256
```

На старых образцах первый запуск остановится после импорта волн и сообщит, сколько Wave Player добавить.
Открыть проект, обновить образцы по [схеме ротации](rotation.md), закрыть редактор и повторить команду сборки
с `-SkipPrepare -SkipImport`. Если WAV для строк 1–44 отсутствуют, загрузить весь плейлист командой
`python tools\fetch_tracks.py`. Если yt-dlp выдаёт ошибку решателя Deno, попробовать Node через конфиг
yt-dlp с опциями `--no-js-runtimes` и `--js-runtimes node`.

Прослушать точки входа всех восьми новых песен из `data/cuts.csv`. Они выставлены по кривой баса на Mac. Проверить связи в редакторе. Короткими WAV пройти весь пул в зацикленных кью и повторными запусками в одиночном. Затем собрать обычные WAV и проверить в игре все восемь новых песен, оба режима роя, смену фона и возврат после боя, эвакуацию и загрузку. Ожидаются 47 песен, 53 SoundWave, 44 Sound Cue и пулы на 14/18 волн. Сравнить размер пака и время загрузки с 1.1.0.

| Пак и хеш | Steam build | Миссия и событие | Cue / Wave / таймкод | Результат и путь к записи |
|---|---|---|---|---|
| Ваниль | | | | |
| 1.1.0 | | | | |
| Диагностический, 39 песен | | | | |
| Расширенный, 47 песен | | | | |

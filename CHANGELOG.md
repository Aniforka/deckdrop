# Changelog · Что нового

Every version has a section here, in English and in Russian. The GitHub release of a version
takes its description from its section, so a version cannot be released without one.

У каждой версии здесь свой раздел, на английском и на русском. Описание релиза на GitHub
берётся из этого раздела, поэтому без него версия не выйдет.

## 0.7.0 — 2026-12-07

### English

**Added**
- **Move a game to another disk**, internal ↔ microSD, from its page. The folder is copied, the
  same Steam shortcut is pointed at the copy, then the old folder is deleted: name, Proton,
  artwork, controller layout and the Proton prefix with saves and settings stay. The copy is a
  task with progress and can be cancelled; a cancelled or failed move leaves the game as it was.

**Fixed**
- **A game in one file never showed up in the list.** A downloaded `.exe` (or a Linux binary,
  or an AppImage) stayed in `_inbox`, so there was nothing to add to Steam. Now it gets its own
  game folder. An installer stays in `_inbox`, and the task says it is one; so does any file
  that is not a game.
- An archive behind a link without a file name (`.../download?id=1`) was not unpacked: it is
  now recognised by its contents.
- Executables named in capitals (`GAME.EXE`, common in older games) or deeper than one folder
  (Unreal: `Game/Binaries/Win64/...`) were not found, so the game had no "add to Steam".
- Split archives: `.7z.001` / `.zip.001` parts failed on a stock SteamOS (it has no 7z); they
  are joined first. The first part of any split archive no longer fails when the others are
  still downloading: it waits, and the last part to arrive unpacks it.
- Steam control after Steam client updates: the page DeckDrop talks to is found under its new
  names too.
- A cover set made before Steam had written the new shortcut recorded a guessed app id, so later
  renames and Proton changes could go to the wrong app. The guess is never recorded; covers are
  made again once the shortcut is there.
- "Clear" left finished game updates in the task list; uploading a file from the main page
  showed nothing when the Deck refused it.

### Русский

**Добавлено**
- **Перенос игры на другой диск**, внутренний ↔ microSD, со страницы игры. Папка копируется,
  тот же ярлык Steam переключается на копию, потом старая папка удаляется: название, Proton,
  обложки, раскладка и префикс Proton с сейвами и настройками сохраняются. Копирование идёт
  заданием с прогрессом и отменой; отменённый или неудавшийся перенос оставляет игру как была.

**Исправлено**
- **Игра одним файлом не появлялась в списке.** Скачанный `.exe` (а также Linux-файл
  или AppImage) оставался в `_inbox`, и добавлять в Steam было нечего. Теперь для него
  создаётся своя папка игры. Установщик остаётся в `_inbox`, и в задании написано, что это
  установщик; так же и с любым файлом, который не игра.
- Архив по ссылке без имени файла (`.../download?id=1`) не распаковывался: теперь он узнаётся
  по содержимому.
- Не находились exe с именем заглавными буквами (`GAME.EXE`, частое у старых игр) или глубже
  одной папки (Unreal: `Game/Binaries/Win64/...`), и у игры не было кнопки «добавить в Steam».
- Архивы из частей: `.7z.001` / `.zip.001` не распаковывались на штатной SteamOS (там нет 7z);
  теперь части сначала склеиваются. Первая часть любого составного архива больше не падает,
  пока остальные ещё качаются: она ждёт, а последняя пришедшая часть запускает распаковку.
- Управление Steam после обновлений клиента Steam: страница, с которой работает DeckDrop,
  находится и под новыми именами.
- Обложки, сделанные до того, как Steam записал новый ярлык, сохраняли угаданный AppID, и потом
  переименование и смена Proton могли уйти не той игре. Догадка больше не сохраняется; обложки
  делаются заново, когда ярлык появится.
- «Очистить» не убирало из списка готовые обновления игр; загрузка файла с главной страницы
  молчала, если дек её отклонил.

## 0.6.0 — 2026-10-07

### English

**Added**
- **Update a game** from its page: a link to the new version or its file from your phone or PC.
  It is unpacked aside, and the page shows what the update will do before anything changes: new
  and replaced files, which exe Steam will start, which of your files stay. Then "update".
- The game keeps its folder and its Steam shortcut, so the Proton prefix with saves and settings,
  the name, Proton, artwork and controller layout stay. A renamed exe gets the same shortcut.
- Save folders in the game are never overwritten, your settings files (`*.ini`, `*.cfg`, ...)
  are kept unless you say otherwise, and old files stay unless you ask to clear them.
- The last update can be rolled back: what it replaced or cleared is kept aside, not deleted.
  An update waits while the game is running.

### Русский

**Добавлено**
- **Обновление игры** со страницы игры: ссылка на новую версию или её файл с телефона или ПК.
  Она распаковывается в сторонку, и страница показывает, что сделает обновление, до того как
  что-то изменится: новые и заменяемые файлы, какой exe будет запускать Steam, какие твои файлы
  останутся. Потом «обновить».
- Игра остаётся в своей папке и со своим ярлыком Steam, поэтому префикс Proton с сейвами
  и настройками, название, Proton, обложки и раскладка сохраняются. Переименованный exe получает
  тот же ярлык.
- Папки сейвов в игре никогда не перезаписываются, файлы настроек (`*.ini`, `*.cfg`…) остаются,
  если не сказать иначе, а старые файлы остаются, если не попросить их убрать.
- Последнее обновление можно откатить: то, что оно заменило или убрало, лежит в сторонке, а не
  удалено. Пока игра запущена, обновление ждёт.

## 0.5.1 — 2026-10-06

### English

**Added**
- **Select several items in Media.** Hold a photo or a video (right-click on a PC, or the new
  "select" button) and the gallery switches to selecting: tap more tiles or pick "all". The bar at
  the bottom shows how many are selected and their size, and offers "download" (one zip archive,
  or separate files) and "delete 🔒" with one PIN for all of them.

### Русский

**Добавлено**
- **Выбор нескольких файлов в «Медиа».** Зажми фото или видео (на ПК правый клик или новая
  кнопка «выбрать»), и галерея перейдёт в режим выбора: тапай другие плитки или жми «все».
  Панель внизу показывает, сколько выбрано и сколько это весит, и предлагает «скачать» (одним
  zip-архивом или отдельными файлами) и «удалить 🔒» с одним PIN на все.

## 0.5.0 — 2026-09-28

### English

**Added**
- **Controller layouts shared between games.** Steam offers a layout only in the game it was
  made for. Now the game page lists the game's layouts in Steam, and "Save to DeckDrop" makes
  one available to every game on the Deck: controller settings → Templates → "DeckDrop: name".
- **Apply a saved layout from the phone**: "Layout from DeckDrop" → "Apply" on the game page
  (with Steam control). DeckDrop checks that Steam took it; the game's previous layout stays in
  Steam. The page also shows the game's current layout.
- **Layout for new games** in Settings: applied when DeckDrop adds a game to Steam; "—" by default.
- **Settings → Controller layouts**: rename, delete, download as `.vdf`, or upload a `.vdf`,
  for example one from another Deck.
- Saving, renaming and deleting change only DeckDrop's own layout files: never a game's layouts,
  Valve's templates or DeckDrop's settings. If a Steam update clears the templates, DeckDrop
  puts its layouts back when it starts.

**Fixed**
- Settings → Performance → self-check no longer counts as a download of `deckdrop.py` on GitHub:
  it checks that the releases page answers instead of knocking on the file. The tests do not touch
  GitHub at all, so the download counter shows real downloads again.

### Русский

**Добавлено**
- **Раскладки контроллера, общие для всех игр.** Steam предлагает раскладку только в той игре,
  для которой её сделали. Теперь на странице игры видны её раскладки в Steam, а «Сохранить
  в DeckDrop» делает раскладку доступной в любой игре на деке: настройки контроллера →
  Шаблоны → «DeckDrop: название».
- **Применить сохранённую раскладку с телефона**: на странице игры «Раскладка из DeckDrop» →
  «Применить» (при управлении Steam). DeckDrop проверяет, что Steam её поставил; прежняя раскладка
  игры остаётся в Steam. Там же видно, какая раскладка у игры сейчас.
- **Раскладка для новых игр** в настройках: ставится, когда DeckDrop добавляет игру в Steam;
  по умолчанию «—».
- **Настройки → Раскладки контроллера**: переименовать, удалить, скачать `.vdf` или загрузить
  `.vdf`, например с другого дека.
- Сохранение, переименование и удаление меняют только собственные файлы раскладок DeckDrop:
  ни раскладки игр, ни шаблоны Valve, ни настройки DeckDrop не трогаются. Если обновление Steam
  очистит шаблоны, DeckDrop вернёт свои раскладки при запуске.

**Исправлено**
- Самопроверка (Настройки → Производительность) больше не засчитывается на GitHub как скачивание
  `deckdrop.py`: она проверяет, что отвечает страница релизов, а не сам файл. Тесты к GitHub
  вообще не обращаются, так что счётчик скачиваний снова показывает настоящие скачивания.

## 0.4.2 — 2026-09-28

### English

**Changed**
- An open page costs the Deck far less, and no longer grows with the size of your games. Each
  update used to look through every game's folders again; now a game is looked at only when its
  files change. Measured on a test library: 5 games 16 → 0.8 ms per update, 30 games 122 → 5 ms,
  100 games 311 → 16 ms, i.e. from about a third of a CPU core down to under 2% with 100 games.
- Free space and memory cards are checked once per update instead of once per game and task.
- A page in a hidden tab (a locked phone, another app or browser tab) stops asking the Deck for
  updates and catches up the moment it is shown again. A visible page still updates every second.

### Русский

**Изменено**
- Открытая страница нагружает дек гораздо меньше, и нагрузка больше не растёт с размером игр.
  Раньше каждое обновление заново перебирало папки всех игр, теперь игра просматривается, только
  когда её файлы изменились. На тестовой библиотеке одно обновление: 5 игр — 16 → 0,8 мс,
  30 игр — 122 → 5 мс, 100 игр — 311 → 16 мс, то есть при 100 играх с трети ядра до менее чем 2%.
- Свободное место и карты памяти проверяются один раз за обновление, а не для каждой игры
  и каждого задания.
- Страница в свёрнутой вкладке (телефон заблокирован, открыто другое приложение или вкладка)
  перестаёт опрашивать дек и сразу обновляется, когда её снова открывают. Видимая страница
  по-прежнему обновляется раз в секунду.

## 0.4.1 — 2026-09-27

### English

**Added**
- **Settings → Performance**, measured on the Deck itself:
  - **Self-check**: autostart, background tasks, the settings file, free space and writing on
    every disk, leftovers of downloads, Steam and its shortcuts, Steam control, queued Steam
    changes, games whose files are gone, unpacking tools, Mega decryption, ffmpeg, the internet,
    the update link, VNDB and errors in the log. Each item says what is wrong and what to do.
  - **Measure the load**: how much CPU DeckDrop and the whole Deck use right now, the Deck's
    power draw from the battery, the memory DeckDrop takes, what one page update costs, and the
    speed of Mega decryption, zip unpacking and writing to each disk.
  - **Copy report**: the result as text, for a message or a GitHub issue; the small **⤓**
    button downloads it as a Markdown file, laid out by the template `src/deckdrop/web/report.md`.

**Fixed**
- Rows of buttons in Settings (proxy, PIN) had a large empty gap under them.

### Русский

**Добавлено**
- **«Настройки» → «Производительность»**, всё измеряется на самом деке:
  - **Самопроверка**: автозапуск, фоновые задачи, файл настроек, место и запись на каждом диске,
    остатки загрузок, Steam и его ярлыки, управление Steam, отложенные изменения Steam, игры,
    чьи файлы пропали, распаковщики, расшифровка Mega, ffmpeg, интернет, адрес обновления, VNDB
    и ошибки в журнале. У каждого пункта написано, что не так и что делать.
  - **Замерить нагрузку**: сколько процессора сейчас берут DeckDrop и весь дек, потребление дека
    по датчику батареи, сколько памяти занимает DeckDrop, во что обходится одно обновление
    страницы, скорость расшифровки Mega, распаковки zip и записи на каждый диск.
  - **Скопировать отчёт**: результат текстом, для сообщения или issue на GitHub; маленькая
    кнопка **⤓** скачивает его файлом Markdown по шаблону `src/deckdrop/web/report.md`.

**Исправлено**
- Под рядами кнопок в настройках (прокси, PIN) была большая пустая полоса.

## 0.4.0 — 2026-09-27

### English

**Added**
- The interface is now in **English as well as Russian**: the whole page and every message
  from the Deck, including errors, download tasks, the installer and `--install`.
- The language is taken from **the Steam client on the Deck**, i.e. the language picked in the
  Deck's settings. SteamOS keeps its system locale in English, so DeckDrop reads Steam's own.
- **Settings → Language**: Auto (same as Steam), Русский or English. The choice applies to that
  phone or PC only, so different people can use different languages.
- A new language is one JSON file in `src/deckdrop/i18n/`; see the README.
- New READMEs: `README.en.md` and `README.ru.md` with screenshots, a demo GIF, a quick start
  and troubleshooting.

**Changed**
- Dates in the gallery and archives follow the page language.
- Gallery items of Steam recordings are named after the file; the tile badge shows the kind.

**Fixed**
- On Python 3.8 importing a game, Mega links, patches, custom artwork and save import failed
  with "unsupported operand" (SteamOS ships a newer Python, so Decks were not affected).

### Русский

**Добавлено**
- Интерфейс теперь **на английском и на русском**: вся страница и все сообщения дека, включая
  ошибки, задания загрузки, установщик и `--install`.
- Язык берётся **из клиента Steam на деке** — того, что выбран в настройках дека. Системная
  локаль SteamOS всегда английская, поэтому DeckDrop смотрит на язык самого Steam.
- **«Настройки» → «Язык»**: Авто (как в Steam), Русский или English. Выбор действует только на
  этом телефоне или ПК, так что у разных людей могут быть разные языки.
- Новый язык — это один JSON-файл в `src/deckdrop/i18n/`, см. README.
- Новые README: `README.ru.md` и `README.en.md` со скриншотами, GIF, быстрым стартом
  и разделом «Частые проблемы».

**Изменено**
- Даты в галерее и архивах выводятся на языке страницы.
- Записи Steam в галерее называются по имени файла; тип показывает значок на плитке.

**Исправлено**
- На Python 3.8 не работали импорт игры, ссылки Mega, патчи, свои обложки и импорт сейвов
  (ошибка «unsupported operand»). На деке стоит более новый Python, так что его это не касалось.

## 0.3.24 — 2026-09-27

### English

**Changed**
- DeckDrop is released through GitHub Releases: the "Update" button, `install.sh` and the
  README download the latest release. A stored update link that points at the old `main`
  branch moves to releases by itself; your own link is kept.
- The code is split into modules and built into the same single `deckdrop.py`; nothing changes
  for installing or updating.

**Added**
- Automatic checks before every release, including a test that updates earlier versions and
  makes sure no setting, password, game or file is lost.

### Русский

**Изменено**
- DeckDrop выходит через GitHub Releases: кнопка «Обновить», `install.sh` и README берут
  последний релиз. Сохранённый адрес обновления из старой ветки `main` сам переключается на
  релизы; свой адрес сохраняется.
- Код разбит на модули и собирается в тот же единый `deckdrop.py`; для установки и обновления
  ничего не меняется.

**Добавлено**
- Автоматические проверки перед каждым релизом, в том числе тест, который обновляет прошлые
  версии и следит, чтобы не потерялись настройки, пароли, игры и файлы.

## 0.3.23 — 2026-09-23

### English

**Added**
- The first public version: a LAN inbox and Steam helper for the Steam Deck. Downloads by link
  (Mega, Yandex Disk, Google Drive) and uploads, unpacking with passwords, adding to Steam with
  Proton and artwork (VNDB or the exe icon), game files and patches, save backups, archives and
  a password-protected media gallery.

### Русский

**Добавлено**
- Первая публичная версия: входящие по локальной сети и помощник Steam для Steam Deck.
  Скачивание по ссылкам (Mega, Яндекс.Диск, Google Drive) и загрузка файлов, распаковка
  с паролями, добавление в Steam с Proton и обложками (VNDB или иконка exe), файлы игры и патчи,
  бэкапы сейвов, архивы и галерея под паролем.

# Localization review brief

The brief every translation reviewer follows. Its task names the plugins. You review; you do not edit any repository.

Goal of the user: the Dalamud plugins in this workspace get a Traditional Chinese (Taiwan) interface. Game terms must be the Taiwan client's own renderings; everything else is a literal, natural Taiwan Traditional Chinese translation that adds and drops nothing. Another model translated your plugins; you are the second opinion from a different vendor.

Read first: `D:\Dev\DalamudPlugins\docs\zh-tw-localization.md`, `docs/zh-tw-glossary.tsv` (its renderings are mandatory where the English sense matches), and for each plugin its `docs/zh-TW-inventory.tsv` (columns id, file, line, state, priority, en, terms, zh, note; `terms` lists the game renderings each row relied on, `!` marks a rejected false match). Read the TSV with Python's `csv` module (tab delimiter): cells containing `"` are CSV-quoted.

Review every `translate` and `hardcoded` row that has a `zh`. Report only real problems:
- meaning wrong, or meaning added or dropped versus the English (including marketing or explanation the English does not have);
- a game term that is not the Taiwan rendering (check with `python scripts/zh_tw/glossary.py lookup "<English>"` from `D:\Dev\DalamudPlugins`), or a glossary term rendered differently;
- Mainland Chinese wording or characters where Taiwan usage differs (视频/視頻→影片, 文件→檔案, 設置→設定, 默認→預設, 信息→資訊, 屏幕→螢幕, 鼠標→滑鼠, 加載→載入, 數據 for data→資料 unless it is the game's own text, 支持→支援, 插件 is correct for plugin, 外掛 is not);
- the same English translated two ways inside one plugin without a reason;
- placeholders (`{0}`, `%s`, `\n`, `<tags>`) changed;
- Chinese that a Taiwan player would find unnatural or ambiguous.
Not problems: plugin, mode, feature and window names kept in English on purpose; a rendering that differs from what you would choose but is correct; wording taste.

Output, per plugin, a TSV file `D:\Dev\DalamudPlugins\.local\zh_tw\review\<folder>.tsv` with header `id	en	zh	suggested	reason` (tab separated, write it with Python's `csv` module, `lineterminator="\n"`), one row per problem: the row's id, its en and current zh exactly as in the inventory, your suggested zh (keeping placeholders), and a short reason in English. An empty file with only the header means no problems. Do not edit any other file.

Final report, at most 25 lines: per plugin the number of rows reviewed and problems found, and the three most serious problems overall.

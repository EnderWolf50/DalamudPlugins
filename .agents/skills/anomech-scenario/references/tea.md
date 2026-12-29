# TEA (絕亞歷山大) facts

Territory 887, duty 694, arena radius 20.

## Player terms

| Term | In code |
| --- | --- |
| P1.5, 1211 | `I1LimitCut`, `TeaI1LimitCut1211Ai` |
| 斷絕 (P3) | `P3Wormhole`; its mechanic labels keep 蟲洞 |
| 0.5測, 終審判決 | `P4FinalWord`: the march, both orders and both 制導 (Optical Sight) |
| 一測, 未來觀測α | `P4FateCalibrationAlpha` |
| 動劍 / 靜劍 (行動命令 / 靜止命令) | Ordained Motion / Stillness, in 0.5測 and α, never β |
| 名譽罪 / 集團罪 / 加重罪 | Defamation / Shared Sentence / Aggravated Assault |
| 二測, 未來觀測β | `P4FateCalibrationBeta` |
| 大光 / 大暗 | `LightBeacon` / `DarkBeacon` |
| 小光 / 小暗, 無線 / 紅綠線 / 藍線 | the followers: `Untethered` / `Near` / `Far` |

## What Taiwan parties play

[A Bahamut round-up of party finder strats](https://forum.gamer.com.tw/C.php?bsn=17608&snA=30348) and the descriptions of most Taiwan clears agree (checked 2026-12-30). [One clear](https://www.youtube.com/watch?v=Otsh-H4K2Kg) links the guide for every part and shows its macros on screen.

| Part | Strat | Guide |
| --- | --- | --- |
| P1 | 日野無視 | [video](https://www.youtube.com/watch?v=mxy_ZYEYwlE) |
| P1.5 | 1211 | [Nukemaru](https://www.youtube.com/watch?v=AMdtMyvbPNs) at 24:13 |
| P2 | sep改, D找TH | [Caviar](https://www.bilibili.com/video/BV1Hd4y1S7yg) |
| P3 時間停止 | 魚子醬 (時停腦死) | [Caviar](https://www.bilibili.com/video/BV1hT411R7RF) |
| P3 斷絕 | ぬけまる (34 固定) | [Nukemaru](https://www.youtube.com/watch?v=3wtfeXognIY) at 11:05 |
| P4 | 魚子醬 | [Caviar](https://www.bilibili.com/video/BV1DD4y1t7LZ) |

- Few clears name 斷絕 KOM, 斷絕 雲玩家改, Tuufless or ぬけまる's P4. What KOM and ぬけまる's P4 do is not checked.
- 1256 is a North American choice ([a Primal guide](https://ultistrats.com/guides/tea/)). NA's guides are on [NAUR's page](https://naurffxiv.com/ultimate/tea), a community and not a strat's name. [Tuufless's guide](https://ffxiv.tuufless.com/elemental/tea/) is for Elemental, a Japanese data centre.

## 1211 in P1.5

Counting Hawk Blaster's explosions, each pair stops on one line: 1 and 2 on the second, 3 and 4 on the fourth, 5 and 6 on the sixth, 7 and 8 on the seventh.

## 時間停止 (Temporal Stasis)

Not in AnoMech. Alexander is north, Brute Justice and Cruise Chaser west and east in either order. [Caviar](https://www.bilibili.com/video/BV1hT411R7RF) (1:46 to 3:06) goes by side, [Nukemaru](https://www.youtube.com/watch?v=3wtfeXognIY) (1:04 to 2:00) by boss, so they agree with Brute Justice west and swap the first two rows with him east.

| Debuff | 魚子醬 | ぬけまる |
| --- | --- | --- |
| none | the west boss: tank or healer north, DPS south | the same at Brute Justice |
| 接近 | the east boss: tank or healer north, DPS south | the same at Cruise Chaser |
| 禁止 | tank or healer west, DPS east; a little in on Cruise Chaser's side, at the edge on Brute Justice's | the same |
| 加重罪 | the edge on Brute Justice's side | the same |

## 斷絕 in Taiwan: 34 固定

Taiwan parties play [Nukemaru's 3 and 4 fixed](https://www.youtube.com/watch?v=3wtfeXognIY) (11:05), `TeaP3WormholeFixedThreeFourAi`: odd numbers west and even ones east whichever side Brute Justice takes, tanks north and healers south for the Enumerations. The two marked DPS split north to south by D1 > D2 > D3 > D4; the guide's diagram (14:46) shows D4 north and D2 south, against that written order, and gives the spots. 24 pulls in the user's logs agree on the lanes.

[kazenoyume's Taiwan diagrams](https://github.com/kazenoyume/ultimates) (`u4a-tw`) label their Wormhole 34 固定 but mirror the halves with Brute Justice, which is 雲玩家改.

## 魚子醬 (Caviar) in 斷絕, also 雲玩家改

Not in AnoMech. The odd numbers take Brute Justice's side and the even ones the other, so the two halves mirror with him ([per-number notes](https://www.youtube.com/watch?v=5SKS9mPynfA)).

[Caviar's Wormhole guide](https://www.bilibili.com/video/BV1PU4y1C7rp) has an overview and one part per number. Its diagrams put waymark C at the top, so up is south. It sends the tanks to Alexander's side, the south.

## 魚子醬 (Caviar) in P4

The source is [Caviar's own P4 guide](https://www.bilibili.com/video/BV1DD4y1t7LZ), with top-down diagrams to scale: A and C are 13.9y and 13.7y from the centre.

- 0.5測: 大光 at the edge past A, 大暗 on C, the other six just inside C. 制導: tanks and healers north, DPS south.
- α: 名譽罪 toward the safe image, everyone else across from it, 集團罪 on the east side and 加重罪 on the west. Tuufless swaps the two sides.
- β before the march: 大光 at the edge just west of A, 大暗 at the edge on B, the untethered 小暗 just inside B, the far-tether 小暗 on 3, everyone else on 4. The guide's own 3 and 4 are swapped.
- β after it: the five stack at the edge past A, then 44 with lights north and darks south, or a spread with H1 in the middle (the guide only says a healer).

## Telling 大光 and 大暗 apart in β

β has two patterns, mirror images of each other. About 10s into the 未來確定β cast the projections light up: one that stands still is 大光 or 大暗, by its colour, and one that walks is small. Just before that, only those two stand on the outer edge: 大光 alone on the east or west side, 大暗 at the south with the untethered 小暗 right in front of it. The exact spots come from one combat log; [a guide](https://ff14.17173.com/content/08082025/220617435.shtml) and [an analysis](https://k.sina.cn/article_1649185463_624c92b702000q2ha.html) confirm the rule.

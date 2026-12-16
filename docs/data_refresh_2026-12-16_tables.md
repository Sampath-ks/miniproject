# Data refresh comparison report
- Current database: `data\processed\cricket.db`
- Candidate database: `D:\coding\cricsheet_fresh\2026-12-16\cricket_fresh.db`
- Matches present in both: 2,224
## Table counts and integrity
| table | current | fresh | change |
|---|---|---|---|
| matches | 2224 | 2360 | 136 |
| deliveries | 520625 | 552376 | 31751 |
| players | 2447 | 2738 | 291 |
| batting_stats | 34299 | 36606 | 2307 |
| bowling_stats | 26275 | 27889 | 1614 |
| players_needing_review | 4 | 20 | 16 |
| foreign_key_violations | 0 | 0 | 0 |
| integrity | ok | ok |  |
## Matches by competition and season
| competition | season | current | fresh | change |
|---|---|---|---|---|
| IPL | 2007/08 | 58 | 58 | 0 |
| IPL | 2009 | 57 | 57 | 0 |
| IPL | 2009/10 | 60 | 60 | 0 |
| IPL | 2011 | 73 | 73 | 0 |
| IPL | 2012 | 74 | 74 | 0 |
| IPL | 2013 | 76 | 76 | 0 |
| IPL | 2014 | 60 | 60 | 0 |
| IPL | 2015 | 59 | 59 | 0 |
| IPL | 2016 | 60 | 60 | 0 |
| IPL | 2017 | 59 | 59 | 0 |
| IPL | 2018 | 60 | 60 | 0 |
| IPL | 2019 | 60 | 60 | 0 |
| IPL | 2020/21 | 60 | 60 | 0 |
| IPL | 2021 | 60 | 60 | 0 |
| IPL | 2022 | 74 | 74 | 0 |
| IPL | 2023 | 74 | 74 | 0 |
| IPL | 2024 | 71 | 71 | 0 |
| IPL | 2025 | 74 | 74 | 0 |
| IPL | 2026 | 74 | 74 | 0 |
| SMAT | 2015/16 | 83 | 83 | 0 |
| SMAT | 2017/18 | 79 | 79 | 0 |
| SMAT | 2018/19 | 130 | 130 | 0 |
| SMAT | 2019/20 | 131 | 131 | 0 |
| SMAT | 2020/21 | 92 | 92 | 0 |
| SMAT | 2021/22 | 89 | 89 | 0 |
| SMAT | 2022/23 | 44 | 44 | 0 |
| SMAT | 2023/24 | 39 | 39 | 0 |
| SMAT | 2024/25 | 8 | 8 | 0 |
| T20I | 2006/07 | 1 | 1 | 0 |
| T20I | 2007/08 | 8 | 8 | 0 |
| T20I | 2008/09 | 3 | 3 | 0 |
| T20I | 2009 | 5 | 5 | 0 |
| T20I | 2009/10 | 2 | 2 | 0 |
| T20I | 2010 | 6 | 6 | 0 |
| T20I | 2010/11 | 1 | 1 | 0 |
| T20I | 2011 | 2 | 2 | 0 |
| T20I | 2011/12 | 4 | 4 | 0 |
| T20I | 2012 | 2 | 2 | 0 |
| T20I | 2012/13 | 8 | 8 | 0 |
| T20I | 2013/14 | 7 | 7 | 0 |
| T20I | 2014 | 1 | 1 | 0 |
| T20I | 2015 | 2 | 2 | 0 |
| T20I | 2015/16 | 18 | 18 | 0 |
| T20I | 2016 | 5 | 5 | 0 |
| T20I | 2016/17 | 3 | 3 | 0 |
| T20I | 2017 | 2 | 2 | 0 |
| T20I | 2017/18 | 16 | 16 | 0 |
| T20I | 2018 | 5 | 5 | 0 |
| T20I | 2018/19 | 11 | 11 | 0 |
| T20I | 2019 | 3 | 3 | 0 |
| T20I | 2019/20 | 15 | 15 | 0 |
| T20I | 2020/21 | 8 | 8 | 0 |
| T20I | 2021 | 3 | 3 | 0 |
| T20I | 2021/22 | 13 | 13 | 0 |
| T20I | 2022 | 22 | 22 | 0 |
| T20I | 2022/23 | 17 | 17 | 0 |
| T20I | 2023 | 9 | 9 | 0 |
| T20I | 2023/24 | 7 | 7 | 0 |
| T20I | 2024 | 15 | 15 | 0 |
| T20I | 2024/25 | 12 | 12 | 0 |
| T20I | 2025 | 7 | 7 | 0 |
| T20I | 2025/26 | 23 | 23 | 0 |
| T20I | 2026 | 13 | 13 | 0 |
| T20I | 2026/27 | 7 | 10 | 3 |
| SMAT | 2026/27 | 0 | 133 | 133 |
## Newly available matches (136)
| competition | season | matches |
|---|---|---|
| SMAT | 2026/27 | 133 |
| T20I | 2026/27 | 3 |
## Matches in the current database but not in the fresh download (0)
_none_
## Matches present in both whose deliveries, runs or wickets differ (0)
_none_
## Regression: player totals over common matches that differ (0)
Restricted to matches in both databases, these should be identical.

_none_
## Players without a Cricsheet id in the fresh build (20)
Kept as separate, flagged players (`needs_review = 1`); identities are never guessed from names.

| name | xi_matches | balls_batted | balls_bowled | fielding_events | seasons |
|---|---|---|---|---|---|
| Lalchhuanliana | 3 | 37 | 0 | 0 | SMAT 2020/21 |
| AK Shukla (2) | 0 | 0 | 0 | 1 | SMAT 2026/27 |
| Abid Mushtaq (2) | 0 | 0 | 0 | 1 | SMAT 2026/27 |
| Amit Kumar (2) | 0 | 0 | 0 | 1 | SMAT 2026/27 |
| Ankush Singh (2) | 0 | 0 | 0 | 4 | SMAT 2026/27 |
| Irfan Khan (2) | 0 | 0 | 0 | 2 | SMAT 2026/27 |
| Jehu Anderson | 0 | 0 | 0 | 6 | SMAT 2026/27 |
| Manish Sharma (3) | 0 | 0 | 0 | 1 | SMAT 2026/27 |
| NK Patel | 0 | 0 | 0 | 6 | IPL 2007/08,IPL 2009 |
| Navdeep Saini | 0 | 0 | 0 | 8 | IPL 2019,IPL 2020/21,T20I 2019,T20I 2019/20 |
| Rahul Pradhan | 0 | 0 | 0 | 3 | SMAT 2026/27 |
| Rama Bishnoi | 0 | 0 | 0 | 1 | SMAT 2026/27 |
| Rohit Kumar (2) | 0 | 0 | 0 | 3 | SMAT 2026/27 |
| SS Sarkar (2) | 0 | 0 | 0 | 1 | SMAT 2026/27 |
| Salil Arora | 0 | 0 | 0 | 6 | SMAT 2026/27 |
| Sammar Gajjar | 0 | 0 | 0 | 5 | SMAT 2026/27 |
| Shashank Singh (2) | 0 | 0 | 0 | 1 | SMAT 2026/27 |
| Syed Hussain (2) | 0 | 0 | 0 | 1 | SMAT 2026/27 |
| Usman Khan (2) | 0 | 0 | 0 | 2 | T20I 2026 |
| Zubair Ali Khan | 0 | 0 | 0 | 2 | SMAT 2026/27 |
## Afghanistan
Matches involving Afghanistan in the candidate build: 0.

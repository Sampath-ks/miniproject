| Scenario | Build | CPU | p50 ms | p95 ms | p99 ms | max ms | frames >25 ms | long tasks (longest) | CLS |
|---|---|---|---|---|---|---|---|---|---|
| heroIdle | new | 1x | 7 | 8.9 | 12.4 | 16.2 | 0/410 | 0 (0 ms) | 0 |
| heroIdle | new | 4x | 7 | 8.3 | 11 | 16.4 | 0/419 | 0 (0 ms) | 0 |
| heroIdle | old | 4x | 7 | 8.5 | 15.3 | 46 | 2/406 | 0 (0 ms) | 0 |
| heroIdle | new | mob | 7 | 7.8 | 9 | 14.2 | 0/423 | 0 (0 ms) | 0 |
| heroIdle | old | mob | 7 | 7.4 | 8.8 | 16.5 | 0/425 | 0 (0 ms) | 0 |
| navigate (trusted click) | new | 1x | 7.9 | 49.6 | 566.1 | 1244.8 | 15/129 | 5 (1244 ms) | 0 |
| navigate (trusted click) | old | 1x | 8.3 | 63.7 | 527.4 | 1324.9 | 12/131 | 6 (1320 ms) | 0 |
| navigate (trusted click) | new | 4x | 48.7 | 1235.4 | 1235.4 | 1235.4 | 13/19 | 8 (1010 ms) | 0 |
| navigate (trusted click) | old | 4x | 41.9 | 7750.3 | 7750.3 | 7750.3 | 11/18 | 9 (367 ms) | 0 |
| pointer | new | 1x | 7 | 7.2 | 8.1 | 11.5 | 0/626 | 0 (0 ms) | 0 |
| pointer | new | 4x | 7 | 14 | 14.3 | 27.9 | 1/512 | 0 (0 ms) | 0 |
| pointer | old | 4x | 7 | 8.7 | 10.4 | 15.8 | 0/608 | 0 (0 ms) | 0 |
| pointer | new | mob | 7 | 13.9 | 14.1 | 30.2 | 1/562 | 0 (0 ms) | 0 |
| pointer | old | mob | 7 | 8.5 | 12.5 | 16.4 | 0/611 | 0 (0 ms) | 0 |
| rapid | new | 1x | 7 | 14 | 21 | 62.7 | 1/248 | 0 (0 ms) | 0.0013 |
| rapid | new | 4x | 15.3 | 162.1 | 178.4 | 178.4 | 33/91 | 30 (95 ms) | 0.001 |
| rapid | old | 4x | 20.9 | 191.7 | 209.1 | 209.1 | 38/89 | 31 (118 ms) | 0.002 |
| rapid | new | mob | 14 | 132.3 | 139.5 | 146.2 | 37/102 | 28 (84 ms) | 0.0472 |
| rapid | old | mob | 15.5 | 147.2 | 182 | 182 | 34/88 | 30 (113 ms) | 0.084 |
| real scroll gesture, 1st pass | new | 4x | 20.8 | 27.9 | 83.5 | 188.1 | 27/186 | 0 (0 ms) | 0 |
| real scroll gesture, 1st pass | old | 4x | 7 | 7.5 | 8.9 | 10.1 | 0/480 | 0 (0 ms) | 0 |
| real scroll gesture, 2nd pass | new | 4x | 13.9 | 21 | 28 | 34.8 | 6/266 | 0 (0 ms) | 0 |
| real scroll gesture, 2nd pass | old | 4x | 7 | 7.1 | 8 | 14.1 | 0/479 | 0 (0 ms) | 0 |
| scroll | new | 1x | 7 | 8.2 | 11.3 | 208.2 | 2/702 | 0 (0 ms) | 0 |
| scroll | new | 4x | 14 | 27.8 | 48.7 | 202 | 17/330 | 0 (0 ms) | 0 |
| scroll | old | 4x | 7 | 7.9 | 13 | 16.5 | 0/740 | 0 (0 ms) | 0 |
| scroll | new | mob | 7 | 21 | 27.9 | 209 | 9/454 | 0 (0 ms) | 0 |
| scroll | old | mob | 7 | 7.1 | 10.8 | 167.2 | 1/725 | 0 (0 ms) | 0 |
| switching | new | 1x | 7 | 7.5 | 16.2 | 188.1 | 4/616 | 0 (0 ms) | 0.0012 |
| switching | new | 4x | 12 | 32.9 | 116.3 | 157.1 | 26/337 | 12 (88 ms) | 0.0012 |
| switching | old | 4x | 20.8 | 76.7 | 181.6 | 216 | 59/222 | 16 (109 ms) | 0.0016 |
| switching | new | mob | 13.9 | 27.8 | 118.6 | 188.1 | 20/345 | 12 (90 ms) | 0.0051 |
| switching | old | mob | 20.8 | 95.4 | 189.3 | 231.5 | 59/215 | 18 (123 ms) | 0.037 |
| ticker | new | 1x | 7 | 7.1 | 7.1 | 8.2 | 0/429 | 0 (0 ms) | 0 |
| ticker | new | 4x | 7 | 10.1 | 14 | 15.5 | 0/405 | 0 (0 ms) | 0 |
| ticker | new | mob | 7 | 7.1 | 14 | 14.1 | 0/412 | 0 (0 ms) | 0 |
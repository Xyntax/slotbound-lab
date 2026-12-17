# Stage 6, wave 1,000 · Is the original build fastest?

**Two imprint swaps reduced the simulated clear time by 7.3150 seconds on seed 53.** Eight Seraphs cleared the boss in 352.5925 seconds after replacing Bash V with Volley V on seats 4 and 5. The original team took 359.9075 seconds. This 2.03% improvement shows that the original build can clear this encounter faster with a small loadout change. It does not establish the best achievable wave, the best lineup for other seeds, or a leaderboard result.

## Seed 53

| Team | Change from baseline | Outcome | Combat seconds | Deaths | Active soul observations within 36 units | Minimum distance |
|---|---|---|---:|---:|---:|---:|
| 8 Seraphs | None | Win | 359.9075 | 0 | 21,516 / 21,516 | 5.21853 |
| 8 Oracles | Class and default awakenings | Win | 353.3050 | 0 | 21,654 / 21,654 | 5.13806 |
| 8 Eclipses | Class and default awakenings | Win | 355.9017 | 0 | 21,678 / 21,678 | 5.13806 |
| 8 Phantoms | Class and default awakenings | Timed out | 450.0150 | — | 1,062 / 27,859 | 5.21853 |
| 8 Seraphs | Volley V × 2 | Win | 352.5925 | 0 | 21,059 / 21,059 | 5.21853 |
| 8 Seraphs | Relentless V × 2 | Win | 352.7667 | 0 | 21,067 / 21,067 | 5.21853 |
| 8 Seraphs | Buildup V × 2 | Win | 352.8933 | 0 | 21,079 / 21,079 | 5.21853 |

Across the three imprint variants, the entire spread on seed 53 was 0.3008 seconds. For the eight-Phantom team, only 3.81% of active soul observations fell within Transfer range. Boss HP never fell below 99.9969%. Distance offers a possible explanation for this result. Class, attack range, skills, movement and default awakenings also changed.

## Paired checks on two more seeds

Every variant faster than the baseline on seed 53 was tested again on seeds 54 and 55. The same three baseline results were independently reproduced and count once each. Every run in this table ended in a win with zero recorded deaths. Times use combat seconds.

| Team | Seed 53 | Seed 54 | Seed 55 | Mean seconds | Faster than baseline |
|---|---:|---:|---:|---:|---:|
| Seraph baseline | 359.9075 | 360.2558 | 353.4950 | 357.8861 | — |
| Oracle | 353.3050 | 356.6458 | 353.8275 | 354.5928 | 2/3 |
| Eclipse | 355.9017 | 358.4508 | 354.9358 | 356.4294 | 2/3 |
| Seraph, Volley V × 2 | 352.5925 | 353.3208 | 352.9250 | 352.9461 | 3/3 |
| Seraph, Relentless V × 2 | 352.7667 | 353.2575 | 355.0783 | 353.7008 | 2/3 |
| Seraph, Buildup V × 2 | 352.8933 | 352.7983 | 354.6033 | 353.4316 | 2/3 |

The Volley variant was fastest on seeds 53 and 55 and the only challenger faster than baseline on all three seeds. Its mean time of 352.9461 seconds was 4.9400 seconds shorter than the baseline mean. Buildup was fastest on seed 54. Both class alternatives beat the baseline on seeds 53 and 54 but fell behind it on seed 55. These three seeds include the initial screening seed, so the averages describe this small sample and provide no estimate of a population win rate.

## Experimental setup

Each independent simulation starts directly at stage 6, wave 1,000 on v1.0.4 (2), build 27012123. All eight units use their three-star forms at level 1,000, default starting positions, and 1× HP and attack. Recruiting, leveling and survival through preceding waves are outside the experiment.

Every seat has Timeless, Earthquake, Transfer and Shadow Clone. Seat 1 adds Majesty, seats 2–3 add Soul Split, and seats 4–8 add Bash. Every imprint is rank V. Imprint variants change the fifth imprint on seats 4 and 5 only. Class variants keep the baseline loadout, including the same seats for Soul Split.

| Class | Unit ID | Default awakening IDs |
|---|---|---|
| Seraph | A50a3 | A08, A04, A25 |
| Oracle | M50a3 | M01, M02, M03 |
| Eclipse | A50b3 | A01, A02, A04 |
| Phantom | W50a3 | W27, W28, W12 |

After each simulation update, each active soul with a live body contributes one distance observation. Being within 36 units permits a Transfer hit but does not establish that one occurred. The experiment stops after approximately 450 combat seconds, with a small possible overshoot from discrete updates. A timed-out run has no final death count or confirmed outcome. Elapsed combat time differs from wall-clock time.


[Download the 19 recorded comparisons](data/challenger.json) or run `python3 compare_builds.py` locally to inspect paired timings. The labels `prophet`, `combo2` and `brace2` refer to Oracle, Relentless and Buildup. These are recorded alternatives. The limited action space in IceEnv does not model class swaps or Volley.

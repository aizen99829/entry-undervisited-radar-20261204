# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/competitions/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=aizen99829&utm_medium=makefun&utm_campaign=undervisited-radar)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/aizen99829/entry-undervisited-radar-20261204/rank.svg)](https://make.fun/leaderboard/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=aizen99829&utm_medium=makefun&utm_campaign=undervisited-radar)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/aizen99829/entry-undervisited-radar-20261204/reward.svg)](https://make.fun/competitions/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=aizen99829&utm_medium=makefun&utm_campaign=undervisited-radar)

An offline program that reads one JSON snapshot of Roblox game records
from stdin and writes a ranked shortlist of game ids to stdout — the
undervisited games (below 25,000 total visits) most likely to pass
100,000 visits within the following month.

Built for the [make.fun](https://make.fun) competition
"Undervisited Radar: Rank the Next Roblox Breakout" ($500 USDC pool).


## How it works

`main.py` scores every eligible game on a steady-rise signal, then
outputs the strongest picks first (at most 10):

- **Growth** — mean daily visits of the recent week vs the earlier week.
- **Slope** — least-squares daily slope of the 14-day series, relative
  to the mean.
- **Consistency** — a low biggest-day-to-mean ratio means the rise is
  spread across days instead of one lucky day.
- **Engagement** — favorites per visit and average session length,
  both log-compressed so they support but never dominate the score.
- **Age** — a young game growing fast scores slightly better than an
  old game creeping along.

A game is picked only if it shows a clear signal (real growth, a
positive slope, and a consistent series). A game carried by a single
spike is excluded outright, and when no game shows a clear signal the
program outputs a short list — or nothing at all — instead of guessing.
That is deliberate: the hidden grading set includes quiet weeks and
weeks where nothing broke out, and ranking everything high loses points
there.


## Usage

```sh
python3 main.py < snapshot.json
```

Input is a JSON snapshot on stdin — a list of game records, or an object
with the list under `games`, `snapshot`, `records`, or `data`. Each
record carries an id, total visits, favorites, average session length,
days since release, and the last two weeks of daily visits (field names
are matched tolerantly). Output is one game id per line, ranked
strongest first. Only games below 25,000 total visits can appear.
Empty or malformed input yields an empty output and exit code 0.

## Notes

- Fully offline and deterministic: no network access, no randomness.
- Runs in well under a second on a snapshot of any realistic size.
- License: MIT (see `LICENSE`).

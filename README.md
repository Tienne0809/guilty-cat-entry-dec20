# Caught Red-Handed: The Guilty Cat

[![Bounty](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d?utm_source=github&utm_medium=badge&utm_campaign=guilty-cat-entry-dec20)
[![Rank](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/Tienne0809/guilty-cat-entry-dec20/rank.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/leaderboard?utm_source=github&utm_medium=badge&utm_campaign=guilty-cat-entry-dec20)
[![Reward](https://make.fun/badge/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/Tienne0809/guilty-cat-entry-dec20/reward.svg)](https://make.fun/bounty/u-vinzsenzo-caught-red-handed-the-guilty-cat-c8f68b0d/leaderboard?utm_source=github&utm_medium=badge&utm_campaign=guilty-cat-entry-dec20)

A wordless 1024x1024 scene drawn entirely in code with Pillow: a ginger
cat sits beside a freshly knocked-over coffee mug, one paw still in the
spill, the other raised in protest, eyes sliding as far away from the
evidence as they can go. Coffee paw prints, a crooked halo, sweat drops
and a puffed tail finish the confession it is trying not to make.

No external assets and no text in the image — the expression and the
evidence tell the story. Rendering is deterministic: the scene is drawn
at 2x and downsampled for smooth edges, so every run produces the same
PNG.

## Run

```bash
pip install Pillow
python3 main.py
```

Writes `/output/entry.png` (falls back to `./entry.png` when `/output`
is not writable).

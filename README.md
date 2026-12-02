# Epstein Family Engineering Plaza

Real-time reconstruction of the plaza at USC Viterbi in Unreal Engine 5.9, built in two days from public maps and photos. Ported from an earlier street-building pipeline I made for Hangzhou.

Watch the showcase and photo comparisons on [thhong.games](https://thhong.games/work/epstein-family-engineering-plaza), or download the playable [Windows x64 build](https://github.com/Th-Hjj/usc-viterbi-prototype/releases/latest).

## Controls (Windows build)

- `WASD` + mouse — Fly and look
- `E` / `Q` — Move up / down
- `Scroll` / `Shift` — Adjust speed / boost
- `1`–`5` — Clear afternoon, golden hour, dusk, night, rain
- `T` / `[` `]` — Toggle time / step by one hour
- `N` — Toggle collision

## How it was built

- **Site & blockout** — Pulled OpenStreetMap footprints and LARIAC6 elevation data into local coordinates to generate the plaza layout and ground massing.
- **Buildings** — Modeled visible facades in Blender with [landmark-modeling](https://github.com/Th-Hjj/world-building-skills/tree/main/skills/landmark-modeling), then ran a separate Unreal Engine 5.9 material and lighting pass with [street-level-lookdev](https://github.com/Th-Hjj/world-building-skills/tree/main/skills/street-level-lookdev).
- **Batch & checks** — Scheduled the building queue through [batch-landmarks](https://github.com/Th-Hjj/world-building-skills/tree/main/workflows/batch-landmarks) with automated clearance and walk-surface checks instead of placing assets by hand.
- **Sky & weather** — Reused my C++ sun and moon ephemeris system, tuned for five Los Angeles presets.

Time breakdown and milestones are in [Docs/TIMELOG.md](Docs/TIMELOG.md).

## Attribution

Map data © OpenStreetMap contributors (ODbL 1.0). Reference photographs are not stored in this repository. Independent student project, not affiliated with the University of Southern California.

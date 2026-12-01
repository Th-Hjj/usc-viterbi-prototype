# USC Viterbi eQuad Prototype

A real-time recreation of the Epstein Family Engineering Plaza (eQuad) at the USC Viterbi School of Engineering, built in Unreal Engine 5.9 with an AI-assisted world-building workflow.

The workflow was first developed on a 680 m square slice of downtown Hangzhou. This project tests whether it transfers: a different country, a different building tradition, a different projection and sun, and a few days instead of a few weeks.

## What it will be

- The plaza itself: layout, paving, fountain, planting, tables and chairs, and other fixtures that make the place recognisable.
- The surrounding buildings as seen from inside the plaza: facades and the massing needed to hold the view. No interiors, no neighbouring blocks.
- A free-flight walkthrough in Unreal, a short video, and side-by-side comparisons of real photographs and the same view in the scene.
- A record of how long it took: total time, human time, agent time, and what was built.

## Status

Project skeleton only. The engine module compiles, the modelling and import tools run in the new repository, and the map data for the area is in place. There is no level yet. Progress is tracked in [Docs/PLAN.md](Docs/PLAN.md).

## How it is made

| Stage | Tool | Output |
| --- | --- | --- |
| Map data | `Tools/city/` | Building outlines, heights, paths and trees in local metres |
| Modelling | Blender, scripted (`Tools/blender/`) | One generator module per building, rebuilt from a manifest |
| Import and scene assembly | Unreal Python (`Tools/unreal/`) | Level content generated from data, never placed by hand |
| Look development | Agent skills (`.agents/skills/`) | Ground-level detail, day and night lighting, review sheets |
| Verification | `Tools/unreal/capture_views.py`, `Tools/make_comparison.py` | Photo and in-engine views side by side |

Agents work through the Unreal and Blender MCP servers. The rules they follow are in [AGENTS.md](AGENTS.md) and [Docs/CONVENTIONS.md](Docs/CONVENTIONS.md); what was carried over from the Hangzhou project, and what was not, is in [Docs/MIGRATION.md](Docs/MIGRATION.md).

## Requirements

Unreal Engine 5.9 Preview 2, Blender 5.3, Python 3.11 or newer with [uv](https://docs.astral.sh/uv/), Git LFS. Exact versions are in [Docs/ENVIRONMENT.md](Docs/ENVIRONMENT.md).

## Data and attribution

Map data © OpenStreetMap contributors, ODbL 1.0. Reference photographs are used for study only and are not stored in this repository. This is an independent technical demonstration and is not affiliated with or endorsed by the University of Southern California.

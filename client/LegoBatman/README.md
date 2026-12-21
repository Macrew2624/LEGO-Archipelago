# LEGO Batman Archipelago client (Reloaded-II mod) — skeleton

Reloaded-II mod for LEGO Batman: The Videogame (Steam, `LEGOBatman.exe`). It builds and loads, logs whether
the running executable matches the inspected Steam build, and does nothing else yet.

Build from a normal terminal (not VS Code; see the TCS client notes) with `RELOADEDIIMODS` pointing at
Reloaded-II's `Mods` folder: `dotnet build -c Release`. The output goes to `Mods/LegoBatman`.

The plan is in `HANDOFF-LEGO-BATMAN.md` at the repository root.

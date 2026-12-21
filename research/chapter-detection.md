# Free Play chapter detection research

## Confirmed build

`LEGOStarWarsSaga.exe` in this directory has SHA-256
`085688E73561C61F4619FCF1F3006C56425CA365E80EA5FC0175BAB334CEC671`, matching the Steam executable hash in `GameExecutableIdentity.cs`.
The binary is PE i386 with image base `0x00400000`.

## Reference address map

The Archipelago TCS client documents the following GOG addresses and a GOG-to-Steam address conversion table:

- Current chapter area: GOG `0x007FD2C1`, Steam `0x007FD2C1`.
- Character swap enabled: GOG `0x0093B2C4`, Steam `0x0093B2A4`.
- Chapter door mode: GOG `0x0087953C`, Steam `0x0087951C` (`0` Story, `1` Free Play, `2` Challenge).
- Challenge state: GOG `0x00856C28`, Steam `0x00856C08` (`0` none, `1` in progress, `2` stopped, `3` failed).
- Game state: GOG `0x009253B4`, Steam `0x00925394` (`1` playing/loading/crawl, `2` in-level soft cutscene, `255` cutscene).
- Pause/status indicator: GOG `0x009737F8`, Steam `0x009737D8`; the reference client describes this as unstable and unsuitable as a sole signal.
- Saved Studs total: GOG `0x0086E4FC`, Steam `0x0086E4DC`. The reference client caps this wallet at 4,000,000,000; its Silver Stud item is worth 10.

The reference client uses the current area ID, chapter door mode, and character-swap state together to distinguish chapter Free Play from bonus areas, Bounty Hunter missions, and Superstory. It warns that the chapter door mode value persists after leaving a chapter and can give false positives in Bounty Hunter missions and Superstory.

## Chapter area IDs

The 36 Free Play chapters in this project correspond to area IDs `0–3`, `5–6`, `10–14`, `16`, `20–25`, `30–35`, `39–44`, and `48–53`. Each chapter has 12 locations: ten progressive Minikit checks, True Jedi, and Power Brick. Area IDs `4`, `15`, and others in the gaps are bonus levels or episode transitions. The reference level table contains the chapter-to-area mapping and per-chapter save-data addresses.

## Current detector and validation

During a user-run Negotiations Free Play completion, the probe recorded the chapter area (`0`), character swapping enabled, Free Play door mode (`1`), Challenge state (`0`), and a transition from active state (`1`) to game state (`0`) on the completion tally. The user reported that the tally offered only **Return to the Cantina**. After returning, the probe read Cantina area `66` and game state `1`.

The client requires a mapped chapter area, the corresponding unlocked mode, and a transition from active play to game state `0` that persists for three 50 ms samples. A Story tally reports Story Completion if the area-complete byte at offset `+1` is set, then reports saved collectibles. A Free Play tally reports saved collectibles: Minikit count as progressive locations 1 through 10 (offset `+5`), True Jedi if complete (offset `+2` or `+3`), and Power Brick if collected (offset `+6`, exactly `1`). A Challenge tally reports Challenge Completion if the challenge-complete byte at offset `+7` is set. Chapter availability is the separate byte at offset `+0`; mode items are enforced by the client against the current chapter-door mode. These offsets and per-chapter save-data bases come from the reference level table; GOG save addresses are translated to Steam by subtracting `0x20`.

The observed tally offered only a Return to Cantina option. Earlier end-to-end testing sent chapter-completion checks for Negotiations (area `0`) and Invasion of Naboo (area `1`). The collectible-only world replaced those locations, and the added Story Completion checks require a fresh seed. Free Play Minikit 1–5 and True Jedi checks were later confirmed live; each returned Studs, which the mod applied to the wallet. Story Completion, Challenge Completion, and the separate mode unlocks still need live validation.

## Reference sources

- [Archipelago TCS client address map](https://github.com/Mysteryem/Archipelago-TCS/blob/main/lego_star_wars_tcs/client/common_addresses.py)
- [Archipelago TCS game version identification](https://github.com/Mysteryem/Archipelago-TCS/blob/main/lego_star_wars_tcs/client/game_version_check.py)
- [Archipelago TCS chapter area table](https://github.com/Mysteryem/Archipelago-TCS/blob/main/lego_star_wars_tcs/levels.py)

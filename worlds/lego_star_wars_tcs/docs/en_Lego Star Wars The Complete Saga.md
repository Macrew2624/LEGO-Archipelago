# LEGO Star Wars: The Complete Saga

This early world scaffold targets the PC version of *LEGO Star Wars: The Complete Saga*.

## Checks and items

With default options the world defines 760 checks: the 5 bonus-level completions, 12 episode bonuses, 9 Hints shop purchases, 6 Super Stories, 20 Bounty Hunter missions and 14 Gold Brick purchases (see Options) plus 504 checks across all 36 chapters, 89 Characters shop purchases (including Indiana Jones), 44 Extras shop purchases, 55 Story/Anakin's Flight character/vehicle unlock checks, the Indiana Jones Trailer check, and the All Minikits Slave I check. Those unlock checks come from characters and vehicles declared as playable in the extracted chapter scripts and collectible as Story unlocks (plus Anakin's Flight for Naboo Starfighter). Story, Free Play, and Challenge Unlock items, 124 character unlocks, and 21 selectable vehicle unlocks are shuffled among those checks. Episode I Chapter 1 is the starting Story chapter. Story checks require the chapter's Story Unlock, collectible checks require its Free Play Unlock, and Challenge Completion requires its Challenge Unlock. Qui-Gon Jinn and Obi-Wan Kenobi are starting characters. Random colored studs (`Silver Stud` 10, `Gold Stud` 100, `Blue Stud` 1,000, `Purple Stud` 10,000) fill the remaining checks. By default the goal requires every check (see Options). Of the Gold Bricks, only the 14 sold in the Cantina have their own checks. Vehicle ability logic remains outside this implementation.

## Options

- **Goal**: `all_checks` (default) needs every check. `story_chapters` needs Story completed in all 36 chapters. `percentages` needs the share of four groups set below.
- **Minikit / Challenge / Characters Shop / Extras Shop Percentage** (0–100, default 100): used only by the `percentages` goal. Each group needs that percentage of its checks, rounded up (360 Minikits, 36 Challenge Completions, 89 Characters shop purchases, 44 Extras shop purchases). Every location stays in the game; the percentages only change what the goal needs.
- **Bonus Levels** (default on): adds a check for completing Pod Race (Original), Gunship Cavalry (Original), A New Hope, New Town and LEGO City. Their Gold Brick doors keep the vanilla requirements (10, 10, 20, 50 and 10).
- **Episode Bonuses** (default on): adds a check for beating each episode's Character Bonus and Minikit Bonus in time (12 checks). Both open once all six of the episode's chapters are complete in Story; logic also expects every character ability for the Character Bonus and one of the episode's Minikit vehicles built for the Minikit Bonus.
- **Hint Purchases** (default on): adds a check for buying each of the 9 Hints the Cantina shop sells (Hints 6 to 14; the first five are free from the start). They cost only studs.
- **Super Stories** (default on): adds a check for completing each episode's Super Story (6 checks). The door opens once all six chapters are complete; logic also expects Free Play and Challenge for all six, plus a character for every ability.
- **Bounty Missions** (default on): adds a check for each of the 20 Bounty Hunter missions. The room opens once you have received Boba Fett, Greedo, IG-88, 4-LOM, Bossk and Dengar.
- **Gold Brick Purchases** (default on): adds a check for buying each of the 14 Gold Bricks in the Cantina shop (10,000 to 75,000 studs each, 595,000 in total).
- **Randomize Extras** (default on): the 44 Extras become items. Buying one in the Extras shop is still a check, but the Extra only works once its item arrives. Logic expects True Jedi only once you have a Score multiplier (x2 to x10), or can buy one if this is off.
- **Bundle Mode Unlocks** (default off): a Chapter Unlock also opens that chapter's Free Play and Challenge modes. The 72 Free Play and Challenge Unlock items leave the pool and Studs take their place.
- **Open Levels** (default off): every chapter starts unlocked in Story, Free Play and Challenge. The unlock items become starting items and Studs take their place in the pool.

## Client status

The Reloaded II mod can connect to an Archipelago server, authenticate, send location checks, and receive protocol messages. Its opt-in detector reports Story Completion, saved collectibles, Challenge Completion, both shop purchase categories, Story/Anakin's Flight/All-Minikits unlock checks, and the Indiana Jones Trailer check. Once the slot's chosen goal is met, the client sends Archipelago's goal status. Challenge mode reporting and mode enforcement need live validation. Received `Silver Stud`, `Gold Stud`, `Blue Stud`, and `Purple Stud` items add 10, 100, 1,000, or 10,000 to the saved wallet (and generic `Studs` pick randomly among those four); chapter, Free Play, and Challenge Unlock items control their respective progression; character and vehicle items unlock their mapped save entries. While connected, the client enforces randomized unlocks. Check IDs, item cursor, and unlock state are persisted for reconnect recovery.

## Game-state safety

The inspected Steam executable has a matching SHA-256 identity check. The detector also requires a 32-bit process, expected image base, a mapped chapter area, the corresponding unlocked mode, and a transition from active play to the tally state. Challenge checks require the saved challenge-complete byte.

## Validation status

The client compiles successfully. Character and vehicle unlocks use the extracted Steam `CHARS/COLLECTION.TXT` and `CHARS/CHARS.TXT` tables. The updated world requires a fresh seed. Story and mode unlock enforcement, Challenge Completion detection, playable save-index mapping, and goal reporting need live-game validation.

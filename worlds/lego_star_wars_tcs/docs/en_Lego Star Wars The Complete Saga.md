# LEGO Star Wars: The Complete Saga

This early world scaffold targets the PC version of *LEGO Star Wars: The Complete Saga*.

## Checks and items

The world defines 694 checks: 504 checks across all 36 chapters, 89 Characters shop purchases (including Indiana Jones), 44 Extras shop purchases, 55 Story/Anakin's Flight character/vehicle unlock checks, the Indiana Jones Trailer check, and the All Minikits Slave I check. Those unlock checks come from characters and vehicles declared as playable in the extracted chapter scripts and collectible as Story unlocks (plus Anakin's Flight for Naboo Starfighter). Story, Free Play, and Challenge Unlock items, 124 character unlocks, and 21 selectable vehicle unlocks are shuffled among those checks. Episode I Chapter 1 is the starting Story chapter. Story checks require the chapter's Story Unlock, collectible checks require its Free Play Unlock, and Challenge Completion requires its Challenge Unlock. Qui-Gon Jinn and Obi-Wan Kenobi are starting characters. Random colored studs (`Silver Stud` 10, `Gold Stud` 100, `Blue Stud` 1,000, `Purple Stud` 10,000) fill the remaining checks. The goal requires every check, including all 36 Challenge Completion checks; no Gold Brick locations are added. Vehicle ability logic remains outside this implementation.

## Client status

The Reloaded II mod can connect to an Archipelago server, authenticate, send location checks, and receive protocol messages. Its opt-in detector reports Story Completion, saved collectibles, Challenge Completion, both shop purchase categories, Story/Anakin's Flight/All-Minikits unlock checks, and the Indiana Jones Trailer check. After all 694 locations are reported, the client sends Archipelago's goal status. Challenge mode reporting and mode enforcement need live validation. Received `Silver Stud`, `Gold Stud`, `Blue Stud`, and `Purple Stud` items add 10, 100, 1,000, or 10,000 to the saved wallet (and generic `Studs` pick randomly among those four); chapter, Free Play, and Challenge Unlock items control their respective progression; character and vehicle items unlock their mapped save entries. While connected, the client enforces randomized unlocks. Check IDs, item cursor, and unlock state are persisted for reconnect recovery.

## Game-state safety

The inspected Steam executable has a matching SHA-256 identity check. The detector also requires a 32-bit process, expected image base, a mapped chapter area, the corresponding unlocked mode, and a transition from active play to the tally state. Challenge checks require the saved challenge-complete byte.

## Validation status

The client compiles successfully. Character and vehicle unlocks use the extracted Steam `CHARS/COLLECTION.TXT` and `CHARS/CHARS.TXT` tables. The updated world requires a fresh seed. Story and mode unlock enforcement, Challenge Completion detection, playable save-index mapping, and goal reporting need live-game validation.

# LEGO Star Wars: The Complete Saga — Reloaded II Client

The mod contains a basic Archipelago WebSocket client. It authenticates to a room, continuously consumes server updates, sends location checks, and processes `ReceivedItems` packet indices. Local check IDs and the next expected item index are saved under `%LOCALAPPDATA%\LEGO-Archipelago\checked-locations.json` and replayed after authentication and reconnect.

## Current limitations

- Location check detection is opt-in; randomized unlock enforcement runs whenever connected. Story tallies report that chapter's Story Completion check, any matching Story character/vehicle unlock checks, and saved Minikits, True Jedi, and Power Brick. Free Play tallies report the same collectible checks, and successful Challenge tallies report Challenge Completion. Characters and Extras shop purchases are read from their separate purchase flags.
- Colored stud items (`Silver Stud`, `Gold Stud`, `Blue Stud`, `Purple Stud`) add 10, 100, 1,000, or 10,000 to the saved wallet, and generic `Studs` items pick randomly among those four values. Chapter Unlock items set the chapter-availability field; Free Play and Challenge Unlock items gate their modes separately. Character and selectable vehicle items unlock their save-table entries. The client enforces these randomized unlocks while connected.
- Received Studs wait in the progress file (`PendingStuds`) and are paid while a save is being played, never on the title screen. Added 2026-12-23; not yet tried in game.
- Automatic reconnection retries every five seconds while the mod remains loaded.
- On the first successful connection to a different server/slot/seed, the client backs up and removes all six TCS save-slot files, then resets randomized progress in the currently loaded game memory. Backups are kept in an `ArchipelagoBackup-*` folder inside `SavedGames`. Reconnecting to the same seed does not reset progress. This triggers when the client first connects to the generated seed, since the mod cannot observe seed generation while the game is closed.
- With the default all-checks goal, the client reports every location the server lists for the slot (694 base checks plus any option-enabled bonus checks), including 36 Challenge Completion checks, 89 Characters shop purchases, 44 Extras shop purchases, 9 Hints shop purchases, 6 Super Stories, 20 Bounty Hunter missions and 14 Gold Brick purchases when enabled, 55 Story/Anakin's Flight character/vehicle unlock checks, the Indiana Jones Trailer check, and the All Minikits Slave I check. The client sends Archipelago's `CLIENT_GOAL` status once all have been sent, including after reconnecting and replaying saved checks.
- Item index mismatch triggers a server `Sync`; live-server recovery has not been exercised.
- Enable **Game Detection → Detect Story and collectible checks** in Reloaded II to report Story, Free Play, and Challenge checks. Free Play collectibles and Studs delivery were confirmed live; Challenge completion detection, mode gating, character/vehicle index mapping, and all-check goal reporting need live-game validation. Item unlock state is persisted in the local check store. Generate a new seed with the updated `.apworld` after installing it.

## Build

Use the .NET 9 SDK and set `RELOADEDIIMODS` to the intended Reloaded II Mods folder before building:

```powershell
$env:RELOADEDIIMODS = 'C:\path\to\Reloaded-II\Mods'
dotnet build .\client\LegoStarWarsTCS\LegoStarWarsTCS.csproj
```

# LEGO Indiana Jones 2: The Adventure Continues

For the PC (Steam) version of *LEGO Indiana Jones 2: The Adventure Continues*, meant to share a multiworld with the other
LEGO games here. The game client is a Reloaded-II mod that has not been tested in the game yet.

## Checks

Everything the game counts towards 100%, 346 checks with default options:

- **Levels:** completing each of the 30 story levels, 30 treasure levels, 30 bonus levels and 6 super bonus levels, and
  True Adventurer in all but the super bonus levels. Logic expects True Adventurer only once you have a Score multiplier
  (Score x2 to x10), or can buy one if Randomize Extras is off.
- **Purchases:** 78 characters, 48 vehicles and 18 Extras. A character or vehicle that several hubs sell is a check in each
  of them, such as `Purchase Army Jeep (Raiders)`. An Extra is the brick you buy in a hub once its ten coloured pieces are
  found.
- **Level Creator:** four tutorials, and one check for every 21 objects bought for it, up to 252.

## Items

- One **Level Unlock** for each of the 30 story levels. The five levels of the first Crystal Skull hub are open from the
  start.
- Every **character and vehicle** that has a purchase check, except Mac (115 items). One item works in every hub that has it.
- Every **Extra** (18), unless Randomize Extras is off. Buying one is still a check, but it only works once you receive
  it. An Extra you receive works without buying it.
- Studs fill the remaining slots.

## How Level Unlocks work

The story always stays playable, as blocking it could strand your save. Instead, what you find in a story level without its
Level Unlock is held back, and so is what you find in the treasure level with the same number. The checks are all sent as
soon as the unlock arrives; you don't have to play the level again. Bonus levels have no Level Unlock.

## Characters and vehicles

In the hubs you can only switch to characters, and drive vehicles, that you have received. Buying one does not let you use
it.

**You need both.** A character stands in its hub as something for sale until you buy it there, so a received character has to
be bought in that hub before you can switch to it there. Treasure levels are different: there, the characters you received
can join you without buying them.

The characters the hubs start with are always free to use: both of Indy's outfits, Jock, Willie, Sallah (Fez), Indiana Jones
(Crystal Skull) and Mac. Story and bonus levels bring their own characters, whatever you have received.

## Logic

The logic is conservative, as the game's files don't show what each part of a hub needs. In each hub:

- Story levels only need their Level Unlock.
- Characters on sale from the start, vehicles, and most treasure levels need someone for each ability that the characters on
  sale from the start have.
- Everything else (characters who appear after a race or a puzzle, the Extras, the bonus levels, and the treasure levels
  played in vehicles) needs every ability found in that hub, and the vehicles its races use.
- Level Creator checks need nothing, except that logic expects a Score multiplier past 84 objects.

## Options

Goal (All Checks, Story Levels, Percentages), the four Percentages sliders (levels, True Adventurer, Characters shop,
Extras), Randomize Extras, Bonus Levels and Level Creator (all three on by default), and Open Levels.

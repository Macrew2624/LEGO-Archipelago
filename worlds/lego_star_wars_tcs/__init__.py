import math

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World
from .character_data import CHARACTER_SAVE_INDICES
from .vehicle_data import VEHICLE_SAVE_INDICES
from .shop_data import CHARACTER_SHOP_SLOTS
from .shop_requirement_data import CHARACTER_SHOP_REQUIREMENTS
from .extra_shop_data import EXTRA_SHOP_PURCHASES
from .story_unlock_check_data import STORY_UNLOCK_CHECKS, CHAPTER_STORY_UNLOCK_CHECKS
from .ability_data import ITEM_ABILITIES
from .options import Goal, TCSOptions


GAME_NAME = "Lego Star Wars: The Complete Saga"
BASE_ID = 1_234_567_000

CHAPTERS = {
    "Episode I": ["Negotiations", "Invasion of Naboo", "Escape from Naboo", "Mos Espa Podrace", "Retake Theed Palace", "Darth Maul"],
    "Episode II": ["Bounty Hunter Pursuit", "Discovery on Kamino", "Droid Factory", "Jedi Battle", "Gunship Cavalry", "Count Dooku"],
    "Episode III": ["Battle over Coruscant", "Chancellor in Peril", "General Grievous", "Defense of Kashyyyk", "Ruin of the Jedi", "Darth Vader"],
    "Episode IV": ["Secret Plans", "Through the Jundland Wastes", "Mos Eisley Spaceport", "Rescue the Princess", "Death Star Escape", "Rebel Attack"],
    "Episode V": ["Hoth Battle", "Escape from Echo Base", "Falcon Flight", "Dagobah", "Cloud City Trap", "Betrayal over Bespin"],
    "Episode VI": ["Jabba's Palace", "The Great Pit of Carkoon", "Speeder Showdown", "The Battle of Endor", "Jedi Destiny", "Into the Death Star"],
}
ITEM_TABLE = {
    "Studs": (BASE_ID + 1, ItemClassification.filler),
    "Silver Stud": (BASE_ID + 2, ItemClassification.filler),
    "Gold Stud": (BASE_ID + 3, ItemClassification.filler),
    "Blue Stud": (BASE_ID + 4, ItemClassification.filler),
    "Purple Stud": (BASE_ID + 5, ItemClassification.filler),
}
STUD_FILLER_ITEMS = ("Silver Stud", "Gold Stud", "Blue Stud", "Purple Stud")
CHAPTER_ENTRIES = [(episode, chapter_number, chapter)
                   for episode, chapters in CHAPTERS.items()
                   for chapter_number, chapter in enumerate(chapters, start=1)]
CHECKS_PER_CHAPTER = 12  # Ten progressive Minikits, True Jedi, and Power Brick.
FIRST_COLLECTIBLE_LOCATION_ID = BASE_ID + 1_000
FIRST_STORY_LOCATION_ID = BASE_ID + 2_000
FIRST_CHALLENGE_LOCATION_ID = BASE_ID + 3_000
FIRST_STORY_UNLOCK_ITEM_ID = BASE_ID + 100
FIRST_CHARACTER_UNLOCK_ITEM_ID = BASE_ID + 200
FIRST_VEHICLE_UNLOCK_ITEM_ID = BASE_ID + 400
FIRST_FREE_PLAY_UNLOCK_ITEM_ID = BASE_ID + 500
FIRST_CHALLENGE_UNLOCK_ITEM_ID = BASE_ID + 600


def chapter_label(chapter_index: int) -> str:
    episode, chapter_number, chapter = CHAPTER_ENTRIES[chapter_index]
    return f"{episode} - Chapter {chapter_number} - {chapter}"


def character_name(character_id: str) -> str:
    display_names = {
        "4lom": "4-LOM", "c3po": "C-3PO", "r2d2": "R2-D2",
        "r4_p17": "R4-P17", "tc14": "TC-14",
        "amidala": "Queen Amidala", "padmebattle": "Padmé (Battle)",
        "padmegeo": "Padmé (Geonosis)", "padmeclawed": "Padmé (Clawed)",
        "clone_ep3_sand": "Clone Trooper (Episode III)", "benkenobi": "Ben Kenobi",
        "hansolo_stormtrooper": "Han Solo (Stormtrooper)", "landocalrissian": "Lando Calrissian",
        "lando_palaceguard": "Lando (Palace Guard)",
        "jarjarbinks": "Jar Jar Binks", "captainpanaka": "Captain Panaka",
        "captainantilles": "Captain Antilles", "rebelfriend": "Rebel Friend",
        "captaintarpals": "Captain Tarpals", "bossnass": "Boss Nass",
        "macewindu": "Mace Windu", "macewindu_ep3": "Mace Windu (Episode III)",
        "kiadimundi": "Ki-Adi-Mundi", "kitfisto": "Kit Fisto", "shaakti": "Shaak Ti",
        "aylasecura": "Aayla Secura", "plokoon": "Plo Koon", "jangofett": "Jango Fett",
        "greedo": "Greedo", "taunwe": "Taun We", "watto": "Watto",
        "gamorreanguard": "Gamorrean Guard",
        "bibfortuna": "Bib Fortuna", "admiralackbar": "Admiral Ackbar",
        "grandmofftarkin": "Grand Moff Tarkin", "imperialshuttlepilot": "Imperial Shuttle Pilot",
        "tiefighterpilot": "TIE Fighter Pilot", "imperialofficer": "Imperial Officer",
        "imperialspy": "Imperial Spy", "royalguard": "Royal Guard", "palaceguard": "Palace Guard",
        "skiffguard": "Skiff Guard", "stormtrooper": "Stormtrooper", "snowtrooper": "Snowtrooper",
        "beachtrooper": "Beach Trooper", "deathstartrooper": "Death Star Trooper",
        "battledroid": "Battle Droid", "battledroid_security": "Battle Droid (Security)",
        "battledroid_commander": "Battle Droid (Commander)",
        "battledroid_geonosian": "Battle Droid (Geonosian)",
        "superbattledroid": "Super Battle Droid", "disguisedclone": "Disguised Clone",
        "geonosian": "Geonosian", "countdooku": "Count Dooku", "bobafett": "Boba Fett",
        "bobafett_boy": "Boba Fett (Boy)", "darthmaul": "Darth Maul", "darthvader": "Darth Vader",
        "theemperor": "The Emperor", "ig88": "IG-88", "r2q5": "R2-Q5", "dengar": "Dengar", "ewok": "Ewok",
        "wicket": "Wicket", "luminara": "Luminara Unduli", "palpatine": "Emperor Palpatine",
        "rebelscum": "Rebel Scum", "rebelhoth": "Rebel (Hoth)", "rebelpilot": "Rebel Pilot",
        "tuskenraider": "Tusken Raider", "sandtrooper": "Sandtrooper", "wookie": "Wookiee",
        "gonkdroid": "Gonk Droid", "pkdroid": "PK Droid", "pitdroid": "Pit Droid",
        "destroyer": "Droideka", "hansolo_indy": "Han Solo (Indiana Jones)",
        "ghostbenkenobi": "Ben Kenobi (Ghost)", "anakin_ghost": "Anakin Skywalker (Ghost)",
        "yoda_ghost": "Yoda (Ghost)", "zamwesell": "Zam Wesell",
        "obiwankenobi": "Obi-Wan Kenobi", "obiwankenobi_ep3": "Obi-Wan Kenobi (Episode III)",
        "obiwankenobi_jedimaster": "Obi-Wan Kenobi (Jedi Master)",
        "anakin_boy": "Anakin Skywalker (Boy)", "anakin_padawan": "Anakin Skywalker (Padawan)",
        "anakin_jedi": "Anakin Skywalker (Jedi)",
        "hansolo": "Han Solo", "hansolo_hoth": "Han Solo (Hoth)", "hansolo_hood": "Han Solo (Hood)",
        "hansolo_skiff": "Han Solo (Skiff)", "hansolo_endor": "Han Solo (Endor)",
        "lukeskywalker_tatooine": "Luke Skywalker (Tatooine)",
        "lukeskywalker_stormtrooper": "Luke Skywalker (Stormtrooper)",
        "lukeskywalker_pilot": "Luke Skywalker (Pilot)", "lukeskywalker_dagobah": "Luke Skywalker (Dagobah)",
        "lukeskywalker_bespin": "Luke Skywalker (Bespin)", "lukeskywalker_jedi": "Luke Skywalker (Jedi)",
        "lukeskywalker_endor": "Luke Skywalker (Endor)", "lukeskywalker_hoth": "Luke Skywalker (Hoth)",
        "princessleia": "Princess Leia", "princessleia_hoth": "Princess Leia (Hoth)",
        "princessleia_bespin": "Princess Leia (Bespin)", "princessleia_boushh": "Princess Leia (Boushh)",
        "princessleia_slave": "Princess Leia (Slave)", "princessleia_endor": "Princess Leia (Endor)",
        "princessleia_prisoner": "Princess Leia (Prisoner)",
    }
    if character_id in display_names:
        return display_names[character_id]

    words = character_id.replace("_", " ").split()
    return " ".join(word.upper() if word in {"ep3"} else word.title() for word in words)


def vehicle_name(vehicle_id: str) -> str:
    display_names = {
        "newanakinspod": "Anakin's Podracer", "naboostarfighter": "Naboo Starfighter",
        "anakinsspeeder": "Anakin's Speeder", "newrepublicgunship": "Republic Gunship",
        "jedistarfighter_yellow_ep3": "Jedi Starfighter (Yellow, Episode III)",
        "jedistarfighter_red_ep3": "Jedi Starfighter (Red, Episode III)",
        "xwing": "X-Wing", "ywing": "Y-Wing", "snowspeeder": "Snowspeeder",
        "millenniumfalcon": "Millennium Falcon", "sebulbaspod": "Sebulba's Podracer",
        "zamsspeeder": "Zam Wesell's Speeder", "droidtrifighter": "Droid Tri-Fighter",
        "vulturedroid": "Vulture Droid", "clonearc": "Republic ARC-170",
        "tiefighter": "TIE Fighter", "tieinterceptor": "TIE Interceptor",
        "tiefighterdarth": "Darth Vader's TIE Fighter", "tiebomber": "TIE Bomber",
        "imperialshuttle": "Imperial Shuttle", "slave1": "Slave I",
    }
    return display_names[vehicle_id]


LOCATION_TABLE = {}
for chapter_index, (episode, chapter_number, chapter) in enumerate(CHAPTER_ENTRIES):
    chapter_prefix = chapter_label(chapter_index)
    first_location_id = FIRST_COLLECTIBLE_LOCATION_ID + chapter_index * CHECKS_PER_CHAPTER
    for minikit_number in range(1, 11):
        LOCATION_TABLE[f"{chapter_prefix} - Minikit {minikit_number}"] = first_location_id + minikit_number - 1
    LOCATION_TABLE[f"{chapter_prefix} - True Jedi"] = first_location_id + 10
    LOCATION_TABLE[f"{chapter_prefix} - Power Brick"] = first_location_id + 11

STORY_LOCATION_TABLE = {
    f"{chapter_label(index)} - Story Completion": FIRST_STORY_LOCATION_ID + index
    for index in range(len(CHAPTER_ENTRIES))
}
STORY_UNLOCK_ITEM_TABLE = {
    f"Chapter Unlock: {chapter_label(index)}": FIRST_STORY_UNLOCK_ITEM_ID + index
    for index in range(len(CHAPTER_ENTRIES))
}
FREE_PLAY_UNLOCK_ITEM_TABLE = {
    f"Free Play Unlock: {chapter_label(index)}": FIRST_FREE_PLAY_UNLOCK_ITEM_ID + index
    for index in range(len(CHAPTER_ENTRIES))
}
CHALLENGE_UNLOCK_ITEM_TABLE = {
    f"Challenge Unlock: {chapter_label(index)}": FIRST_CHALLENGE_UNLOCK_ITEM_ID + index
    for index in range(len(CHAPTER_ENTRIES))
}
# Item names by chapter index, so access rules do not rebuild these strings on every state check.
CHAPTER_UNLOCK_NAMES = tuple(STORY_UNLOCK_ITEM_TABLE)
FREE_PLAY_UNLOCK_NAMES = tuple(FREE_PLAY_UNLOCK_ITEM_TABLE)
CHALLENGE_UNLOCK_NAMES = tuple(CHALLENGE_UNLOCK_ITEM_TABLE)


def power_brick_extra_chapter_index(chapter: str) -> int:
    """Converts an Extras shop chapter tag such as "4-2" (Episode IV, Chapter 2) to a chapter index."""
    episode, chapter_number = (int(part) for part in chapter.split("-"))
    return (episode - 1) * 6 + chapter_number - 1


CHALLENGE_LOCATION_TABLE = {
    f"{chapter_label(index)} - Challenge Completion": FIRST_CHALLENGE_LOCATION_ID + index
    for index in range(len(CHAPTER_ENTRIES))
}
STARTING_CHAPTER_INDEX = 0
CHARACTER_UNLOCK_ITEM_TABLE = {
    f"Character: {character_name(character_id)}": FIRST_CHARACTER_UNLOCK_ITEM_ID + index
    for index, character_id in enumerate(CHARACTER_SAVE_INDICES)
}
VEHICLE_UNLOCK_ITEM_TABLE = {
    f"Vehicle: {vehicle_name(vehicle_id)}": FIRST_VEHICLE_UNLOCK_ITEM_ID + index
    for index, vehicle_id in enumerate(VEHICLE_SAVE_INDICES)
}
SHOP_PURCHASE_LOCATION_TABLE = {
    f"Purchase {vehicle_name(item_id) if item_id in VEHICLE_SAVE_INDICES else character_name(item_id)}":
        BASE_ID + 4_000 + shop_slot
    for item_id, shop_slot in CHARACTER_SHOP_SLOTS
}
EXTRA_SHOP_PURCHASE_LOCATION_TABLE = {
    f"Purchase {name}" + (f" ({chapter})" if chapter else ""): BASE_ID + 5_000 + slot
    for name, slot, chapter in EXTRA_SHOP_PURCHASES
}
# The Cantina shop's Hints, numbered by shop position. The game prices the first five at 0 and shows them as
# already owned without ever setting their purchase bits, so only Hints 6 to 14 can be checks.
FIRST_PAID_HINT_SLOT = 5
HINT_COUNT = 14
HINT_LOCATION_TABLE = {
    f"Purchase Hint {slot + 1}": BASE_ID + 9_000 + slot for slot in range(FIRST_PAID_HINT_SLOT, HINT_COUNT)}
SUPER_STORY_LOCATION_TABLE = {
    f"{episode} - Super Story Completion": BASE_ID + 9_100 + index for index, episode in enumerate(CHAPTERS)}
# Bounty Hunter missions in LEVELS/MISSIONS.TXT order, which is also the order of their completion bytes.
BOUNTY_MISSIONS = (
    "Qui-Gon Jinn", "Queen Amidala", "Jar Jar Binks", "Mace Windu", "Kit Fisto", "Luminara", "Ki-Adi Mundi",
    "Rebel Trooper", "Shaak Ti", "Commander Cody", "R2-D2", "Obi-Wan Kenobi", "Chewbacca", "Princess Leia",
    "Admiral Ackbar", "Yoda", "C-3PO", "Lando Calrissian", "Luke Skywalker", "Han Solo",
)
BOUNTY_MISSION_LOCATION_TABLE = {
    f"Bounty Hunter Mission {index + 1} - {target}": BASE_ID + 9_200 + index
    for index, target in enumerate(BOUNTY_MISSIONS)
}
# The game opens the mission room only when every member of the missions' party is unlocked.
BOUNTY_HUNTER_PARTY = tuple(
    f"Character: {character_name(character_id)}"
    for character_id in ("bobafett", "greedo", "ig88", "4lom", "bossk", "dengar"))
assert all(name in CHARACTER_UNLOCK_ITEM_TABLE for name in BOUNTY_HUNTER_PARTY)
GOLD_BRICK_PURCHASE_COUNT = 14
GOLD_BRICK_PURCHASE_LOCATION_TABLE = {
    f"Purchase Gold Brick {slot + 1}": BASE_ID + 9_300 + slot for slot in range(GOLD_BRICK_PURCHASE_COUNT)}
LEVEL_COMPLETION_UNLOCK_LOCATION_TABLE = {
    f"Level Completion - Unlock {vehicle_name(item_id) if item_id in VEHICLE_SAVE_INDICES else character_name(item_id)}":
        BASE_ID + 6_000 + location_index
    for location_index, item_id in enumerate(STORY_UNLOCK_CHECKS)
}
SPECIAL_UNLOCK_LOCATION_TABLE = {
    "All Minikits - Unlock Slave I": BASE_ID + 7_000,
    "Indiana Jones Trailer": BASE_ID + 7_001,
}
# Cantina bonus-room levels behind Gold Brick doors: (name, game area id, Gold Bricks needed, needs every
# character ability). Area ids index the save-data array the client reads; door costs come from the
# reference TCS world. Anakin's Flight (30 bricks) already has its Naboo Starfighter unlock check.
BONUS_LEVELS = (
    ("Pod Race (Original)", 4, 10, False),
    ("Gunship Cavalry (Original)", 15, 10, False),
    ("A New Hope", 29, 20, True),
    ("New Town", 57, 50, True),
    ("LEGO City", 59, 10, True),
)
BONUS_LEVEL_LOCATION_TABLE = {
    f"Bonus Level - {name} Completion": BASE_ID + 8_000 + index for index, (name, *_rest) in enumerate(BONUS_LEVELS)
}
# Each episode's Character Bonus and Minikit Bonus, in client order: episode by episode, Character first.
EPISODE_BONUS_LOCATION_TABLE = {
    f"{episode} - {kind} Bonus Completion": BASE_ID + 8_100 + index
    for index, (episode, kind) in enumerate(
        (episode, kind) for episode in CHAPTERS for kind in ("Character", "Minikit"))
}
ALL_LOCATION_TABLE = {
    **STORY_LOCATION_TABLE, **LOCATION_TABLE, **CHALLENGE_LOCATION_TABLE,
    **SHOP_PURCHASE_LOCATION_TABLE, **EXTRA_SHOP_PURCHASE_LOCATION_TABLE,
    **LEVEL_COMPLETION_UNLOCK_LOCATION_TABLE, **SPECIAL_UNLOCK_LOCATION_TABLE,
    **BONUS_LEVEL_LOCATION_TABLE, **EPISODE_BONUS_LOCATION_TABLE, **HINT_LOCATION_TABLE,
    **SUPER_STORY_LOCATION_TABLE, **BOUNTY_MISSION_LOCATION_TABLE, **GOLD_BRICK_PURCHASE_LOCATION_TABLE,
}
# Extras as items: the item id is the Extra's shop slot, which is also its bit in the game's
# unlocked-Extras array.
EXTRA_ITEM_TABLE = {f"Extra: {name}": BASE_ID + 700 + slot for name, slot, _chapter in EXTRA_SHOP_PURCHASES}
# The stud multipliers. Logic expects one before any True Jedi.
MULTIPLIER_ITEMS = tuple(name for name in EXTRA_ITEM_TABLE if name.startswith("Extra: Score x"))
MULTIPLIER_LOCATIONS = tuple(name for name in EXTRA_SHOP_PURCHASE_LOCATION_TABLE if name.startswith("Purchase Score x"))
assert len(MULTIPLIER_ITEMS) == len(MULTIPLIER_LOCATIONS) == 5

# Free Play and Challenge let the player switch only between unlocked characters, and the client keeps
# every randomized character locked until its item arrives. Qui-Gon Jinn and Obi-Wan Kenobi are always
# available, so Jedi is always covered. Without per-collectible ability data, every Free Play and
# Challenge location conservatively needs one provider of each ability below. Requiring more than a
# level uses only delays those checks; requiring less could make a needed check unreachable.
CHARACTER_ABILITY_REQUIREMENTS = (
    "sith", "grapple", "astromech", "protocol", "bounty_hunter", "short", "high_jump", "hover", "imperial")
VEHICLE_ABILITY_REQUIREMENTS = ("tow", "tie")
# Mos Espa Podrace, Bounty Hunter Pursuit, Gunship Cavalry, Battle over Coruscant, Rebel Attack,
# Hoth Battle, Falcon Flight, Speeder Showdown, Into the Death Star.
VEHICLE_CHAPTER_INDICES = frozenset({3, 6, 10, 12, 23, 24, 26, 32, 35})


def _item_name(item_id: str) -> str:
    if item_id in VEHICLE_SAVE_INDICES:
        return f"Vehicle: {vehicle_name(item_id)}"
    return f"Character: {character_name(item_id)}"


ABILITY_PROVIDERS = {
    ability: tuple(_item_name(item_id) for item_id, abilities in ITEM_ABILITIES.items() if ability in abilities)
    for ability in (*CHARACTER_ABILITY_REQUIREMENTS, *VEHICLE_ABILITY_REQUIREMENTS)
}
for _ability, _providers in ABILITY_PROVIDERS.items():
    assert _providers, f"No randomized item provides the {_ability} ability"
    assert all(name in CHARACTER_UNLOCK_ITEM_TABLE or name in VEHICLE_UNLOCK_ITEM_TABLE for name in _providers)
CHAPTER_ABILITY_PROVIDERS = tuple(
    tuple(ABILITY_PROVIDERS[ability] for ability in (
        CHARACTER_ABILITY_REQUIREMENTS + (VEHICLE_ABILITY_REQUIREMENTS if index in VEHICLE_CHAPTER_INDICES else ())))
    for index in range(len(CHAPTER_ENTRIES))
)
ALL_ABILITY_PROVIDERS = tuple(ABILITY_PROVIDERS.values())

ITEM_NAME_TO_ID = {name: data[0] for name, data in ITEM_TABLE.items()}
ITEM_NAME_TO_ID.update(STORY_UNLOCK_ITEM_TABLE)
ITEM_NAME_TO_ID.update(FREE_PLAY_UNLOCK_ITEM_TABLE)
ITEM_NAME_TO_ID.update(CHALLENGE_UNLOCK_ITEM_TABLE)
ITEM_NAME_TO_ID.update(CHARACTER_UNLOCK_ITEM_TABLE)
ITEM_NAME_TO_ID.update(VEHICLE_UNLOCK_ITEM_TABLE)
ITEM_NAME_TO_ID.update(EXTRA_ITEM_TABLE)


class TCSItem(Item):
    game = GAME_NAME


class TCSLocation(Location):
    game = GAME_NAME


class TCSWorld(World):
    """Early Archipelago world scaffold for LEGO Star Wars: The Complete Saga."""

    game = GAME_NAME
    topology_present = True
    options_dataclass = TCSOptions
    options: TCSOptions

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def create_regions(self) -> None:
        """Add Story, Free Play collectible, and Challenge Completion checks."""
        menu = Region("Menu", self.player, self.multiworld)
        levels = Region("Chapter Checks", self.player, self.multiworld)
        levels.add_locations(self.enabled_location_table(), TCSLocation)
        menu.connect(levels, "Enter Chapters")
        self.multiworld.regions.extend([menu, levels])

    def enabled_location_table(self) -> dict[str, int]:
        excluded = {}
        if not self.options.bonus_levels:
            excluded |= BONUS_LEVEL_LOCATION_TABLE
        if not self.options.episode_bonuses:
            excluded |= EPISODE_BONUS_LOCATION_TABLE
        if not self.options.hint_purchases:
            # Hints and bought Gold Bricks cost only studs, so they have no access rule.
            excluded |= HINT_LOCATION_TABLE
        if not self.options.gold_brick_purchases:
            excluded |= GOLD_BRICK_PURCHASE_LOCATION_TABLE
        if not self.options.super_stories:
            excluded |= SUPER_STORY_LOCATION_TABLE
        if not self.options.bounty_missions:
            excluded |= BOUNTY_MISSION_LOCATION_TABLE
        return {name: code for name, code in ALL_LOCATION_TABLE.items() if name not in excluded}

    def create_items(self) -> None:
        """Start at Episode I Chapter 1, or with every chapter and mode open; shuffle the other unlocks."""
        level_unlocks = [*STORY_UNLOCK_ITEM_TABLE]
        if not self.options.bundle_mode_unlocks:
            level_unlocks += [*FREE_PLAY_UNLOCK_ITEM_TABLE, *CHALLENGE_UNLOCK_ITEM_TABLE]
        starting = level_unlocks if self.options.open_levels else \
            [f"Chapter Unlock: {chapter_label(STARTING_CHAPTER_INDEX)}"]
        # Starting items reach the client like any received item, so it needs no special handling.
        for name in starting:
            self.multiworld.push_precollected(self.create_item(name))
        item_names = [name for name in level_unlocks if name not in starting]
        item_names += [*CHARACTER_UNLOCK_ITEM_TABLE, *VEHICLE_UNLOCK_ITEM_TABLE]
        if self.options.randomize_extras:
            item_names += EXTRA_ITEM_TABLE
        self.multiworld.itempool.extend(self.create_item(name) for name in item_names)
        location_count = len(self.multiworld.get_unfilled_locations(self.player))
        self.multiworld.itempool.extend(
            self.create_item(self.get_filler_item_name()) for _ in range(location_count - len(item_names)))

    def get_filler_item_name(self) -> str:
        return self.random.choice(STUD_FILLER_ITEMS)

    def can_play_mode(self, state, chapter_index: int, mode_unlock: str) -> bool:
        """True when a chapter's Free Play or Challenge mode is open and its ability needs are met."""
        player = self.player
        return (state.has(CHAPTER_UNLOCK_NAMES[chapter_index], player)
                and (self.options.bundle_mode_unlocks or state.has(mode_unlock, player))
                and all(state.has_any(providers, player) for providers in CHAPTER_ABILITY_PROVIDERS[chapter_index]))

    def has_counted_story_completion(self, state, chapter_index: int) -> bool:
        """True when a chapter's Story completion is visible to the game outside the level.

        The client clears a chapter's completion byte until its Free Play or Challenge Unlock arrives
        (so vanilla mode access stays shut), which also hides the completion from Gold Brick counts
        and the Characters shop's area_complete entries.
        """
        player = self.player
        return state.has(CHAPTER_UNLOCK_NAMES[chapter_index], player) and (
            self.options.bundle_mode_unlocks or state.has_any(
                (FREE_PLAY_UNLOCK_NAMES[chapter_index], CHALLENGE_UNLOCK_NAMES[chapter_index]), player))

    def has_multiplier(self, state) -> bool:
        """A stud multiplier that works: a received one, or, if Extras are not items, one that can be bought."""
        if self.options.randomize_extras:
            return state.has_any(MULTIPLIER_ITEMS, self.player)
        return any(self.get_location(name).access_rule(state) for name in MULTIPLIER_LOCATIONS)

    def gold_brick_count(self, state) -> int:
        """Gold Bricks logic can count on: Story, plus Minikits and (with a multiplier) True Jedi in Free Play, per chapter.
        Challenge and bonus-level bricks are left out, which only makes doors open later in logic."""
        free_play_bricks = 2 if self.has_multiplier(state) else 1
        return sum(
            (1 if self.has_counted_story_completion(state, index) else 0)
            + (free_play_bricks if self.can_play_mode(state, index, FREE_PLAY_UNLOCK_NAMES[index]) else 0)
            for index in range(len(CHAPTER_ENTRIES)))

    def has_all_abilities(self, state, include_vehicles: bool = False) -> bool:
        player = self.player
        abilities = CHARACTER_ABILITY_REQUIREMENTS + (VEHICLE_ABILITY_REQUIREMENTS if include_vehicles else ())
        return all(state.has_any(ABILITY_PROVIDERS[ability], player) for ability in abilities)

    def set_bonus_rules(self) -> None:
        if self.options.bonus_levels:
            for name, _area, bricks, needs_abilities in BONUS_LEVELS:
                self.get_location(f"Bonus Level - {name} Completion").access_rule = \
                    lambda state, b=bricks, a=needs_abilities: (
                        self.gold_brick_count(state) >= b and (not a or self.has_all_abilities(state)))
        if self.options.episode_bonuses:
            # An episode's bonus door opens once all six of its chapters are complete in Story. The
            # Character Bonus gives a Free Play set of characters, so it needs every character ability.
            # The Minikit Bonus is played in Minikit vehicles and needs at least one built, so one
            # chapter of the episode with all its Minikits reachable in Free Play.
            for episode_index, episode in enumerate(CHAPTERS):
                chapters = range(episode_index * 6, episode_index * 6 + 6)
                self.get_location(f"{episode} - Character Bonus Completion").access_rule = \
                    lambda state, c=chapters: all(self.has_counted_story_completion(state, i) for i in c) \
                    and self.has_all_abilities(state)
                self.get_location(f"{episode} - Minikit Bonus Completion").access_rule = \
                    lambda state, c=chapters: all(self.has_counted_story_completion(state, i) for i in c) \
                    and any(self.can_play_mode(state, i, FREE_PLAY_UNLOCK_NAMES[i]) for i in c)

    def set_super_story_and_mission_rules(self) -> None:
        if self.options.super_stories:
            # The door opens once all six of the episode's chapters are complete. Super Story then replays
            # them, and the client blocks a chapter whose Free Play or Challenge mode is still locked if the
            # hub's mode choice is left on it, so logic waits for both modes of all six.
            for episode_index, episode in enumerate(CHAPTERS):
                chapters = range(episode_index * 6, episode_index * 6 + 6)
                self.get_location(f"{episode} - Super Story Completion").access_rule = \
                    lambda state, c=chapters: all(
                        self.can_play_mode(state, i, FREE_PLAY_UNLOCK_NAMES[i])
                        and self.can_play_mode(state, i, CHALLENGE_UNLOCK_NAMES[i]) for i in c)
        if self.options.bounty_missions:
            for name in BOUNTY_MISSION_LOCATION_TABLE:
                self.get_location(name).access_rule = \
                    lambda state: state.has_all(BOUNTY_HUNTER_PARTY, self.player)

    def set_rules(self) -> None:
        player = self.player
        self.set_bonus_rules()
        self.set_super_story_and_mission_rules()
        for index, chapter_unlock in enumerate(CHAPTER_UNLOCK_NAMES):
            self.get_location(f"{chapter_label(index)} - Story Completion").access_rule = \
                lambda state, item=chapter_unlock: state.has(item, player)
            for suffix in (*[f"Minikit {minikit}" for minikit in range(1, 11)], "Power Brick"):
                self.get_location(f"{chapter_label(index)} - {suffix}").access_rule = \
                    lambda state, i=index: self.can_play_mode(state, i, FREE_PLAY_UNLOCK_NAMES[i])
            self.get_location(f"{chapter_label(index)} - True Jedi").access_rule = \
                lambda state, i=index: self.can_play_mode(state, i, FREE_PLAY_UNLOCK_NAMES[i]) \
                and self.has_multiplier(state)
            self.get_location(f"{chapter_label(index)} - Challenge Completion").access_rule = \
                lambda state, i=index: self.can_play_mode(state, i, CHALLENGE_UNLOCK_NAMES[i])

        # Characters shop entries appear once their chapter is complete (CHARS/COLLECTION.TXT), or once
        # every chapter is: the client sets all completion bytes in the Characters shop after all 36
        # Story chapters are done. Indiana Jones has no entry; he appears after the trailer.
        for item_id, _slot in CHARACTER_SHOP_SLOTS:
            requirement = CHARACTER_SHOP_REQUIREMENTS.get(item_id)
            location_name = f"Purchase {vehicle_name(item_id) if item_id in VEHICLE_SAVE_INDICES else character_name(item_id)}"
            if requirement == "all_episodes":
                self.get_location(location_name).access_rule = \
                    lambda state: state.has_all(CHAPTER_UNLOCK_NAMES, player)
            elif requirement is not None:
                self.get_location(location_name).access_rule = \
                    lambda state, i=requirement: self.has_counted_story_completion(state, i)

        # A level's Power Brick Extra only appears in the Extras shop after that Power Brick is found.
        for name, slot, chapter in EXTRA_SHOP_PURCHASES:
            if chapter is None:
                continue
            index = power_brick_extra_chapter_index(chapter)
            location_name = f"Purchase {name} ({chapter})"
            assert EXTRA_SHOP_PURCHASE_LOCATION_TABLE[location_name] == BASE_ID + 5_000 + slot
            self.get_location(location_name).access_rule = \
                lambda state, i=index: self.can_play_mode(state, i, FREE_PLAY_UNLOCK_NAMES[i])

        for check_index, item_id in enumerate(STORY_UNLOCK_CHECKS):
            name = f"Level Completion - Unlock {vehicle_name(item_id) if item_id in VEHICLE_SAVE_INDICES else character_name(item_id)}"
            location = self.get_location(name)
            if item_id == "naboostarfighter":
                # Anakin's Flight is behind the 30 Gold Brick door in the Cantina Bonus room. Each chapter
                # gives one Gold Brick for Story and two more (True Jedi, Minikits) in Free Play (see gold_brick_count). The client
                # clears a chapter's completion byte until its Free Play or Challenge Unlock arrives, so the
                # Story brick may not count in game before then; only count it once either unlock is held.
                location.access_rule = lambda state: self.gold_brick_count(state) >= 30
                continue
            eligible_chapters = [chapter for chapter, check_indices in CHAPTER_STORY_UNLOCK_CHECKS.items()
                                 if check_index in check_indices]
            assert eligible_chapters, f"Missing eligible chapter mapping for {name}"
            location.access_rule = lambda state, items=tuple(CHAPTER_UNLOCK_NAMES[c] for c in eligible_chapters): \
                state.has_any(items, player)
        self.get_location("All Minikits - Unlock Slave I").access_rule = lambda state: all(
            self.can_play_mode(state, index, FREE_PLAY_UNLOCK_NAMES[index]) for index in range(len(CHAPTER_ENTRIES)))
        # Archipelago has no completion-condition hook; worlds set it here. Without this call the goal
        # stays at its default of "always complete".
        self.set_completion_condition()

    def create_item(self, name: str) -> TCSItem:
        if name in STORY_UNLOCK_ITEM_TABLE:
            return TCSItem(name, ItemClassification.progression, STORY_UNLOCK_ITEM_TABLE[name], self.player)
        if name in FREE_PLAY_UNLOCK_ITEM_TABLE:
            return TCSItem(name, ItemClassification.progression, FREE_PLAY_UNLOCK_ITEM_TABLE[name], self.player)
        if name in CHALLENGE_UNLOCK_ITEM_TABLE:
            return TCSItem(name, ItemClassification.progression, CHALLENGE_UNLOCK_ITEM_TABLE[name], self.player)
        if name in CHARACTER_UNLOCK_ITEM_TABLE:
            return TCSItem(name, ItemClassification.progression, CHARACTER_UNLOCK_ITEM_TABLE[name], self.player)
        if name in VEHICLE_UNLOCK_ITEM_TABLE:
            return TCSItem(name, ItemClassification.progression, VEHICLE_UNLOCK_ITEM_TABLE[name], self.player)
        if name in EXTRA_ITEM_TABLE:
            # Only the multipliers are in any rule.
            return TCSItem(name, ItemClassification.progression if name in MULTIPLIER_ITEMS else ItemClassification.useful, EXTRA_ITEM_TABLE[name], self.player)
        try:
            code, classification = ITEM_TABLE[name]
        except KeyError as error:
            raise KeyError(f"Unknown {GAME_NAME} item: {name}") from error
        return TCSItem(name, classification, code, self.player)

    def fill_slot_data(self):
        return {"chapter_count": len(CHAPTER_ENTRIES), "collectible_checks": True,
                "story_completion_checks": True, "character_unlocks": True, "vehicle_unlocks": True,
                "free_play_unlocks": True, "challenge_unlocks": True, "challenge_completions": True,
                "character_count": len(CHARACTER_UNLOCK_ITEM_TABLE),
                "vehicle_count": len(VEHICLE_UNLOCK_ITEM_TABLE), "randomized_chapter_unlocks": True,
                "goal": self.options.goal.current_key, "level_unlock_checks": len(STORY_UNLOCK_CHECKS),
                "minikit_percentage": self.options.minikit_percentage.value,
                "challenge_percentage": self.options.challenge_percentage.value,
                "characters_shop_percentage": self.options.characters_shop_percentage.value,
                "extras_shop_percentage": self.options.extras_shop_percentage.value,
                "bundle_mode_unlocks": bool(self.options.bundle_mode_unlocks),
                "open_levels": bool(self.options.open_levels),
                "bonus_levels": bool(self.options.bonus_levels),
                "episode_bonuses": bool(self.options.episode_bonuses),
                "randomize_extras": bool(self.options.randomize_extras),
                "hint_purchases": bool(self.options.hint_purchases),
                "super_stories": bool(self.options.super_stories),
                "bounty_missions": bool(self.options.bounty_missions),
                "gold_brick_purchases": bool(self.options.gold_brick_purchases),
                "total_checks": len(self.enabled_location_table()), "logic_version": 25}

    def set_completion_condition(self) -> None:
        player = self.player
        goal = self.options.goal.value
        if goal == Goal.option_story_chapters:
            # Story Completion needs only the Chapter Unlock.
            self.multiworld.completion_condition[player] = \
                lambda state: state.has_all(CHAPTER_UNLOCK_NAMES, player)
            return
        if goal == Goal.option_percentages:
            self.set_percentage_completion_condition()
            return
        # Every check. Every access rule needs only chapter and mode unlocks, ability providers, a multiplier and (for
        # bounty missions) the six bounty hunters, so holding all of them reaches every location. Checking the items directly avoids hundreds of
        # reachability checks on each sweep.
        required = CHAPTER_UNLOCK_NAMES
        if not self.options.bundle_mode_unlocks:
            required = (*required, *FREE_PLAY_UNLOCK_NAMES, *CHALLENGE_UNLOCK_NAMES)
        if self.options.bounty_missions:
            required = (*required, *BOUNTY_HUNTER_PARTY)
        self.multiworld.completion_condition[player] = lambda state: state.has_all(required, player) and self.has_multiplier(state) and all(
            state.has_any(providers, player) for providers in ALL_ABILITY_PROVIDERS)

    def set_percentage_completion_condition(self) -> None:
        """Each group needs ceil(percentage x size / 100) of its checks; the client counts the same way."""
        def needed(percentage: int, size: int) -> int:
            return math.ceil(percentage * size / 100)

        chapters = range(len(CHAPTER_ENTRIES))
        minikits_needed = needed(self.options.minikit_percentage.value, 10 * len(CHAPTER_ENTRIES))
        challenges_needed = needed(self.options.challenge_percentage.value, len(CHAPTER_ENTRIES))
        shop_groups = [
            ([self.get_location(name) for name in table], needed(percentage, len(table)))
            for table, percentage in (
                (SHOP_PURCHASE_LOCATION_TABLE, self.options.characters_shop_percentage.value),
                (EXTRA_SHOP_PURCHASE_LOCATION_TABLE, self.options.extras_shop_percentage.value))
            if needed(percentage, len(table)) > 0
        ]

        def goal_reached(state) -> bool:
            # All ten Minikit checks of a chapter share one rule, so count open chapters.
            if minikits_needed and 10 * sum(
                    self.can_play_mode(state, i, FREE_PLAY_UNLOCK_NAMES[i]) for i in chapters) < minikits_needed:
                return False
            if challenges_needed and sum(
                    self.can_play_mode(state, i, CHALLENGE_UNLOCK_NAMES[i]) for i in chapters) < challenges_needed:
                return False
            return all(sum(location.can_reach(state) for location in locations) >= count
                       for locations, count in shop_groups)

        self.multiworld.completion_condition[self.player] = goal_reached

from BaseClasses import Item, ItemClassification, Location, Region
from worlds.AutoWorld import World
from .character_data import CHARACTER_SAVE_INDICES
from .vehicle_data import VEHICLE_SAVE_INDICES
from .shop_data import CHARACTER_SHOP_SLOTS
from .shop_requirement_data import CHARACTER_SHOP_REQUIREMENTS
from .extra_shop_data import EXTRA_SHOP_PURCHASES
from .story_unlock_check_data import STORY_UNLOCK_CHECKS, CHAPTER_STORY_UNLOCK_CHECKS
from .ability_data import ITEM_ABILITIES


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
LEVEL_COMPLETION_UNLOCK_LOCATION_TABLE = {
    f"Level Completion - Unlock {vehicle_name(item_id) if item_id in VEHICLE_SAVE_INDICES else character_name(item_id)}":
        BASE_ID + 6_000 + location_index
    for location_index, item_id in enumerate(STORY_UNLOCK_CHECKS)
}
SPECIAL_UNLOCK_LOCATION_TABLE = {
    "All Minikits - Unlock Slave I": BASE_ID + 7_000,
    "Indiana Jones Trailer": BASE_ID + 7_001,
}
ALL_LOCATION_TABLE = {
    **STORY_LOCATION_TABLE, **LOCATION_TABLE, **CHALLENGE_LOCATION_TABLE,
    **SHOP_PURCHASE_LOCATION_TABLE, **EXTRA_SHOP_PURCHASE_LOCATION_TABLE,
    **LEVEL_COMPLETION_UNLOCK_LOCATION_TABLE, **SPECIAL_UNLOCK_LOCATION_TABLE,
}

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


class TCSItem(Item):
    game = GAME_NAME


class TCSLocation(Location):
    game = GAME_NAME


class TCSWorld(World):
    """Early Archipelago world scaffold for LEGO Star Wars: The Complete Saga."""

    game = GAME_NAME
    topology_present = True

    item_name_to_id = ITEM_NAME_TO_ID
    location_name_to_id = ALL_LOCATION_TABLE

    def create_regions(self) -> None:
        """Add Story, Free Play collectible, and Challenge Completion checks."""
        menu = Region("Menu", self.player, self.multiworld)
        levels = Region("Chapter Checks", self.player, self.multiworld)
        levels.add_locations(ALL_LOCATION_TABLE, TCSLocation)
        menu.connect(levels, "Enter Chapters")
        self.multiworld.regions.extend([menu, levels])

    def create_items(self) -> None:
        """Start at Episode I Chapter 1; shuffle all other level and mode unlocks."""
        starting_unlock = f"Chapter Unlock: {chapter_label(STARTING_CHAPTER_INDEX)}"
        self.multiworld.push_precollected(self.create_item(starting_unlock))
        self.multiworld.itempool.extend(
            self.create_item(item_name) for item_name in STORY_UNLOCK_ITEM_TABLE if item_name != starting_unlock)
        self.multiworld.itempool.extend(self.create_item(item_name) for item_name in FREE_PLAY_UNLOCK_ITEM_TABLE)
        self.multiworld.itempool.extend(self.create_item(item_name) for item_name in CHALLENGE_UNLOCK_ITEM_TABLE)
        self.multiworld.itempool.extend(self.create_item(item_name) for item_name in CHARACTER_UNLOCK_ITEM_TABLE)
        self.multiworld.itempool.extend(self.create_item(item_name) for item_name in VEHICLE_UNLOCK_ITEM_TABLE)
        filler_count = (len(ALL_LOCATION_TABLE) - (len(STORY_UNLOCK_ITEM_TABLE) - 1)
                        - len(FREE_PLAY_UNLOCK_ITEM_TABLE) - len(CHALLENGE_UNLOCK_ITEM_TABLE)
                        - len(CHARACTER_UNLOCK_ITEM_TABLE) - len(VEHICLE_UNLOCK_ITEM_TABLE))
        self.multiworld.itempool.extend(
            self.create_item(self.get_filler_item_name()) for _ in range(filler_count))

    def get_filler_item_name(self) -> str:
        return self.random.choice(STUD_FILLER_ITEMS)

    def can_play_mode(self, state, chapter_index: int, mode_unlock: str) -> bool:
        """True when a chapter's Free Play or Challenge mode is open and its ability needs are met."""
        player = self.player
        return (state.has(CHAPTER_UNLOCK_NAMES[chapter_index], player) and state.has(mode_unlock, player)
                and all(state.has_any(providers, player) for providers in CHAPTER_ABILITY_PROVIDERS[chapter_index]))

    def has_counted_story_completion(self, state, chapter_index: int) -> bool:
        """True when a chapter's Story completion is visible to the game outside the level.

        The client clears a chapter's completion byte until its Free Play or Challenge Unlock arrives
        (so vanilla mode access stays shut), which also hides the completion from Gold Brick counts
        and the Characters shop's area_complete entries.
        """
        player = self.player
        return state.has(CHAPTER_UNLOCK_NAMES[chapter_index], player) and state.has_any(
            (FREE_PLAY_UNLOCK_NAMES[chapter_index], CHALLENGE_UNLOCK_NAMES[chapter_index]), player)

    def set_rules(self) -> None:
        player = self.player
        for index, chapter_unlock in enumerate(CHAPTER_UNLOCK_NAMES):
            self.get_location(f"{chapter_label(index)} - Story Completion").access_rule = \
                lambda state, item=chapter_unlock: state.has(item, player)
            for suffix in (*[f"Minikit {minikit}" for minikit in range(1, 11)], "True Jedi", "Power Brick"):
                self.get_location(f"{chapter_label(index)} - {suffix}").access_rule = \
                    lambda state, i=index: self.can_play_mode(state, i, FREE_PLAY_UNLOCK_NAMES[i])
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
                # gives one Gold Brick for Story and two more (True Jedi, Minikits) in Free Play. The client
                # clears a chapter's completion byte until its Free Play or Challenge Unlock arrives, so the
                # Story brick may not count in game before then; only count it once either unlock is held.
                location.access_rule = lambda state: sum(
                    (1 if self.has_counted_story_completion(state, index) else 0)
                    + (2 if self.can_play_mode(state, index, FREE_PLAY_UNLOCK_NAMES[index]) else 0)
                    for index in range(len(CHAPTER_ENTRIES))
                ) >= 30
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
                "goal": "all_checks", "level_unlock_checks": len(STORY_UNLOCK_CHECKS),
                "total_checks": len(ALL_LOCATION_TABLE), "logic_version": 17}

    def set_completion_condition(self) -> None:
        # The goal is every location. Every access rule above needs only chapter, Free Play and Challenge
        # unlocks plus ability providers, so holding all of them reaches every location. Checking the
        # items directly avoids 694 reachability checks on each sweep.
        required = (*CHAPTER_UNLOCK_NAMES, *FREE_PLAY_UNLOCK_NAMES, *CHALLENGE_UNLOCK_NAMES)
        player = self.player
        self.multiworld.completion_condition[player] = lambda state: state.has_all(required, player) and all(
            state.has_any(providers, player) for providers in ALL_ABILITY_PROVIDERS)

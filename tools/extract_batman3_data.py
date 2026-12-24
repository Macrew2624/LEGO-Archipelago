"""Generates the LEGO Batman 3: Beyond Gotham world's data modules from the game's extracted files.

Usage: python tools/extract_batman3_data.py "<game folder>" [<a save slot's folder, savedgames/slot1>]

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, COLLECTABLES/, STUFF/) next to LEGOBatman3.exe.
Writes worlds/lego_batman_3/level_data.py, character_data.py, extra_data.py and hub_data.py. With a save, every name the
client looks things up by is compared with it, those of the DLC levels only if the slot has saves of the DLC packs.

Sources:
- LEVELS/AREAS.TXT: the levels and their text labels. __DLC<n>__/LEVELS/AREAS.TXT: the DLC levels.
- LEVELS/HUB/VRUNLOCKCONDITIONS.BINARY: the VR Missions and the level that opens each.
- CHARS/COLLECTION.TXT: the characters, which ones are sold and for how much. The game numbers its collection table in this
  file's order.
- CHARS/<dir>/<file>.TXT and ABILITIES/: each character's text label and abilities.
- COLLECTABLES/CHEATS.TXT: the Extras.
- STUFF/TEXT/TEXT.CSV: English names.

The game finds a collectable by a hash of "<area or room>_<name>". The names below were read from the level files and
checked against the hashes in a save.
"""

import pathlib
import re
import struct
import sys

from extract_batman_data import unique_names, write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import strip, value
from extract_movie_data import Characters
from extract_pirates_data import read_english

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_batman_3"
SCRIPT = "extract_batman3_data.py"

STARTING = ("batman", "robin")  # The first level gives these two and is played as them.
LEVEL_COUNT, COLLECTION_SIZE = 16, 232
DLC_PACKS = (1, 2, 3, 6, 7, 8)  # The packs with a level. The others only add characters.

# Abilities that Batman and Robin lack without counting on suits other than their first, by the game's own keyword. The files
# list which abilities a level's Free Play uses, but not which collectible needs which.
ABILITIES = {
    "destroygoldlego": "laser", "magno": "magnetism", "swampaccess": "swamp", "supermanfreezeconeattack": "freeze",
    "super_sense": "detective", "basicelectriccharge": "electricity", "genericsonarattack": "sonar",
    "portalslurp": "martian_portal", "canuseteleports": "small_access", "scaleblack": "shrink_ray", "vinesslurp": "vines",
    "mechdiveability": "underwater", "fireflybeam": "fire", "mindcontrol": "mind_control",
    "invisibility": "invisibility", "shapetransform": "shape_shift", "atomscalecharacter": "shrink", "lanternbase": "lantern",
    "xray": "x_ray", "deflect": "deflect", "dig": "dig", "techno": "techno", "canusetreadmill": "super_speed",
    "super_strength": "strength", "flying": "flying", "high_jump": "high_jump",
}

# Characters that something other than a level or the shop gives: what gives it, and for the story, the LEVELS index of the
# level that needs the character, so it has been given once that level is complete.
OTHER_SOURCES = {"greenlantern": ("story", 2), "martianmanhunter": ("story", 2), "plasticman": ("story", 5),
                 "adamwest": ("perils", -1), "batmite": ("quests", -1), "batmanasjoker": ("quests", -1),
                 "robinaslexluthor": ("quests", -1), "wonderwomanascheetah": ("quests", -1)}

RED_BRICKS = ("1SewersA_SewersRedBrick", "2BatcaveFightA_RB_BatcaveFight", "3SpaceC1_RB_SpaceC1", "4WatchtowerC_RB_Watchtower",
              "5BrainiacAttackC_RB_Attack", "6BrainiacShipA1_RB_BrainiacShip", "7LEGOEuropeB_RB_Europe",
              "8BrainiacGothamB_RB_BrainiacGotham", "9ZamaronB_ZamaronRedBrick", "10OdymB1_OdymRedBrick", "11NokB3_RB_Nok",
              "12YsmaultB_YsmaultRedBrick", "13OkaaraC_OkaaraRedBrick", "14QwardB_RB_Qward", "15FortressB_RB_Fortress",
              "Bonus_60sBatmanC_RB_60sBatman")

# Character tokens by the room they are in. The token has the character's name, except Arkillo's.
CHARACTER_TOKENS = {
    "HUB": "AceTheBathound B66Alfred Batgirl DarkestKnight BatmanZurEnArrh BlackAdam BlackCanary BoosterGold BruceWayne "
           "CatwomanNew Catwoman CondimentKing DetectiveChimp Doomsday Etrigan Firestorm Frankenstein GrayGhost Grayson "
           "GreenLoontern HarleyQuinn Hawkman GoonJokerClown GoonJokerMime GoonJokerSpace KevinSmith KidFlash KillerMoth "
           "LexBotGoon LexLuthorAsHawkman Metallo MrMxyzptlk MusicMeister Nightwing Penguin Platinum PoisonIvy Polkadotman "
           "Question RedTornado Riddler Superboy SwampThing GoonThunderer TimDrake Toyman Trickster WonderGirl "
           "Batmobile_DarkKnight_HUB",
    "OA": "CheetahAsRobin JokerAsBatman LexLuthorAsWonderWoman BaneTumbler_HUB MiniBlackSportsCar",
    "NOK": "AmbushBug BronzeTiger Kalibak Supergirl 66Batmobile_HUB",
    "ODYM": "Aquaman Giganta GorillaGrodd N52SwampThing BatMobile_HUB CatwomanMotorcycle_HUB TheBat_HUB",
    "OKAARA": "Batcow TheFierceFlame CyborgCar_HUB OrangeLanternSpacecraft_HUB RobinRedBird_HUB",
    "QWARD": "Firefly MrFreeze zatanna Batwing_HUB",
    "YSMAULT": "DexStarr HeatWave BatCopter_HUB BrainiacSkullShip_HUB",
    "ZAMARON": "Krypto BatRocket_RobinPod_HUB GreenLanternJet_HUB Jokerhelicopter_HUB",
    "1SEWERSA": "GoonCroc",
    "1SEWERSB": "Bane BlackManta",
    "2BATCAVEFIGHTA": "ManBat",
    "2BATCAVEFIGHTB": "Hush RedHood",
    "3SPACEA": "HawkGirl Shazam",
    "3SPACEC1": "MissMartian",
    "4WATCHTOWERA": "JohnStewart",
    "4WATCHTOWERB": "GreenArrow ReverseFlash",
    "5BRAINIACATTACKA": "Atom BeastBoy",
    "5BRAINIACATTACKC": "Stargirl",
    "6BRAINIACSHIPA1": "GoonBrainiac",
    "6BRAINIACSHIPA2": "Orion",
    "6BRAINIACSHIPB": "DoctorFate",
    "7LEGOEUROPEA": "Cheshire",
    "7LEGOEUROPEB": "Lobo",
    "7LEGOEUROPEC": "ManchesterBlack",
    "8BRAINIACGOTHAM": "Deathstroke",
    "8BRAINIACGOTHAMA": "Deadshot MadHatter",
    "9ZAMARONA": "Parasite",
    "9ZAMARONA1": "GoonZamaron",
    "9ZAMARONB": "Vibe",
    "10ODYMB1": "BlueBeetle CaptainCold GoonReach",
    "11NOKB1": "GoonIndigo",
    "11NOKB2": "BlackHand UltraHumanite",
    "12YSMAULTA": "Bleez",
    "12YSMAULTB": "Atrocitus GoonRed",
    "13OKAARAB": "Kilowog GoonOrange",
    "13OKAARAC": "Larfleeze",
    "14QWARDB": "Sinestro GoonSinestro Arkillo",
    "15FORTRESSB": "CompositeSuperman CyborgSuperman SolarSuitSuperman",
    "BONUS_60SBATMANA": "B66Catwoman B66Penguin",
    "BONUS_60SBATMANC": "B66Riddler",
}  # The VR Missions' come from their own file.
TOKEN_NAMES = {"arkillo": "Arkillo1"}
SUIT_TOKENS = {
    "HUB": "BatmanPower RobinTechno Cyborg_Bigfig RobinZorb", "1SEWERSA": "RobinHazmat BatmanSensor",
    "2BATCAVEFIGHTA": "RobinIllumination", "3SPACEA": "BatmanSpace BatmanSonar", "3SPACEC": "CyborgMagno",
    "4WATCHTOWERC": "BatmanElectricity", "5BRAINIACATTACKC": "BatmanArctic JokerFlower",
    "6BRAINIACSHIPA1": "LexLuthorShield", "7LEGOEUROPEA": "BatmanScuba", "8BRAINIACGOTHAMA": "RobinDive",
}

# The Gold Bricks of the hubs, numbered as in the game's files. The first part is the place.
QUESTS = """
HUB_BC_QB_QUEST00 HUB_BC_QB_QUEST01 NOK_NO_QB_QUEST02 NOK_NO_QB_QUEST03 HUB_Q04GB HUB_BC_QB_QUEST05 ODYM_OD_QB_QUEST06
HUB_BC_QB_QUEST07 HUB_BC_QB_QUEST08 OKAARA_OK_QB_QUEST09 HUB_HD_QB_QUEST10 HUB_Q11GB HUB_Q12GB HUB_Q13GB HUB_Q14GB HUB_Q15GB
HUB_Q16GB HUB_Q17GB YSMAULT_YS_QB_QUEST18 ODYM_OD_QB_QUEST19 ODYM_OD_QB_QUEST20 ODYM_OD_QB_QUEST21 HUB_HD_QB_QUEST22
HUB_HD_QB_QUEST23 HUB_BC_QB_QUEST24 HUB_BC_QB_QUEST25 HUB_BC_QB_QUEST26 HUB_Q27GB HUB_Q28GB HUB_Q29GB HUB_QUEST30WORKDARNYOU
HUB_Q31GB ZAMARON_Q32GB HUB_Q33GB QWARD_QW_QB_QUEST34 HUB_BC_QB_QUEST35 HUB_Q36GB HUB_BC_QB_QUEST37 HUB_HD_QB_QUEST38 HUB_Q39GB
HUB_BC_QB_QUEST40 HUB_Q41GB HUB_HD_QB_QUEST42 HUB_Q43GB HUB_HD_QB_QUEST44 HUB_HD_QB_QUEST45 HUB_Q46GB HUB_Q47GB
NOK_NO_QB_QUEST48 HUB_Q49GB HUB_WT_QB_QUEST50 NOK_NO_QB_QUEST51 NOK_NO_QB_QUEST52 ODYM_OD_QB_QUEST53 OKAARA_OK_QB_QUEST54
OKAARA_OK_QB_QUEST55 OKAARA_OK_QB_QUEST56 OKAARA_OK_QB_QUEST57 QWARD_QW_QB_QUEST58 QWARD_QW_QB_QUEST59 QWARD_QW_QB_QUEST60
QWARD_QW_QB_QUEST61 YSMAULT_YS_QB_QUEST62 YSMAULT_YS_QB_QUEST63 YSMAULT_YS_QB_QUEST64 YSMAULT_YS_QB_QUEST65
ZAMARON_ZA_QB_QUEST66 ZAMARON_ZA_QB_QUEST67 ZAMARON_ZA_QB_QUEST68 ZAMARON_ZA_QB_QUEST69""".split()
PERILS = """
NOK_NO_PB_PERIL00 ODYM_OD_PB_PERIL01 OKAARA_OK_PB_PERIL02 QWARD_QW_PB_PERIL03 YSMAULT_YS_PB_PERIL04 ZAMARON_ZA_PB_PERIL05
HUB_P06_PICKUP HUB_P07_PICKUP HUB_PERIL08_MALE HUB_PERIL09_MALE HUB_PERIL10_MALE HUB_PERIL11_MALE HUB_P12_PICKUP
HUB_P13_PICKUP""".split()
PUZZLES = """
NOK_NO_GB_PUZZLE00 NOK_NO_GB_PUZZLE01 NOK_NO_GB_PUZZLE02 NOK_NO_GB_PUZZLE03 ODYM_OD_GB_PUZZLE04 ODYM_OD_GB_PUZZLE05
ODYM_OD_GB_PUZZLE06 ODYM_OD_GB_PUZZLE07 OKAARA_OK_GB_PUZZLE08 OKAARA_OK_GB_PUZZLE09 OKAARA_OK_GB_PUZZLE10 OKAARA_OK_GB_PUZZLE11
QWARD_QW_GB_PUZZLE12 QWARD_QW_GB_PUZZLE13 QWARD_QW_GB_PUZZLE14 QWARD_QW_GB_PUZZLE15 YSMAULT_YS_GB_PUZZLE16
YSMAULT_YS_GB_PUZZLE17 YSMAULT_YS_GB_PUZZLE18 YSMAULT_YS_GB_PUZZLE19 ZAMARON_ZA_GB_PUZZLE20 ZAMARON_ZA_GB_PUZZLE21
ZAMARON_ZA_GB_PUZZLE22 ZAMARON_ZA_GB_PUZZLE23 HUB_BC_GB_PUZZLE24 HUB_BC_GB_PUZZLE25 HUB_BC_GB_PUZZLE26 HUB_PUZZLE27PLEASEWORK
HUB_P28GB HUB_P29GB HUB_P30_GB HUB_PUZZLE31GB HUB_HD_GB_PUZZLE32 HUB_HD_GB_PUZZLE33 OA_OA_GB_PUZZLE34 OA_OA_GB_PUZZLE35
OA_OA_GB_PUZZLE36 OA_OA_GB_PUZZLE37 OA_OA_GB_PUZZLE38""".split()
RACES = """
NOK_NO_RB_RACE00 NOK_NO_RB_RACE01 NOK_NO_RB_RACE02 OA_OA_RB_RACE03 OA_OA_RB_RACE04 ODYM_OD_RB_RACE05 ODYM_OD_RB_RACE06
ODYM_OD_RB_RACE07 OA_OA_RB_RACE08 OA_OA_RB_RACE09 OKAARA_OK_RB_RACE10 OKAARA_OK_RB_RACE11 OKAARA_OK_RB_RACE12 OA_OA_RB_RACE13
OA_OA_RB_RACE14 QWARD_QW_RB_RACE15 QWARD_QW_RB_RACE16 QWARD_QW_RB_RACE17 OA_OA_RB_RACE18 OA_OA_RB_RACE19 YSMAULT_YS_RB_RACE20
YSMAULT_YS_RB_RACE21 YSMAULT_YS_RB_RACE22 OA_OA_RB_RACE23 OA_OA_RB_RACE24 ZAMARON_ZA_RB_RACE25 ZAMARON_ZA_RB_RACE26
ZAMARON_ZA_RB_RACE27 OA_OA_RB_RACE28 OA_OC_RB_RACE29""".split()
# "Earth Hubs" is our own name for the Batcave, Watchtower, Hall of Justice, Hall of Doom and Moon Base together: the game
# keeps them in one area and does not say where in it something is.
PLACES = {"HUB": None, "OA": "LOC_OA", "NOK": "LOC_NOK", "ODYM": "LOC_ODYM", "OKAARA": "LOC_OKAARA",
          "QWARD": "LOC_QWARD", "YSMAULT": "LOC_YSMAULT", "ZAMARON": "LOC_ZAMARON"}
HUB_NAME = "Earth Hubs"

TYPES = {"story": 0x78F9372C, "true_hero": 0x29E375B0, "red_brick": 0xD972FD2F, "character_token": 0x490C9193,
         "suit_token": 0x9885A11B, "gold_brick": 0xE96E881C, "peril": 0xADF84DDB, "character": 0x33AC8DF0,
         "extra": 0x410DA9A0, "minikit": 0x93880646}


def clean(text: str) -> str:
    """English text without the game's formatting codes."""
    return re.sub(r"\s+", " ", re.sub(r"~.", "", text)).strip()


def name_hash(name: str) -> int:
    result = 0x811C9DC5
    for char in name.upper().encode("latin-1"):
        result = (result * 0x1000193 & 0xFFFFFFFF) ^ char
    return result


def read_ability_parts(game: pathlib.Path) -> dict[str, set[str]]:
    """The abilities each ability includes."""
    parts: dict[str, set[str]] = {}
    for path in sorted((game / "ABILITIES").rglob("*")):
        if path.suffix.lower() != ".txt":
            continue
        stack = []
        for raw in path.read_text("latin-1").splitlines():
            match = re.match(r'(subability_start|subability_end|subability|ability_start|ability_end)\b\s*"?(\w*)',
                             strip(raw), re.I)
            if not match:
                continue
            keyword, name = match.group(1).lower(), match.group(2).lower()
            if keyword == "ability_start":
                stack = [name]
            elif keyword == "ability_end":
                stack = []
            elif keyword == "subability_end":
                stack = stack[:1] + stack[1:-1]
            else:
                if stack:
                    parts.setdefault(stack[-1], set()).add(name)
                if keyword == "subability_start":
                    stack.append(name)
    return parts


def abilities_of(character: dict, parts: dict[str, set[str]]) -> tuple[str, ...]:
    found, todo = set(), list(character["abilities"])
    while todo:
        if (ability := todo.pop()) not in found:
            found.add(ability)
            todo += parts.get(ability, ())
    return tuple(ours for keyword, ours in ABILITIES.items() if keyword in found)


def check_save(slot: pathlib.Path, wanted: list[str], dlc_wanted: list[str]) -> None:
    """Every name must be in the save as a collectable. The game and each DLC pack have a file, with 16-byte entries that
    start with the name's hash."""
    def words(pattern: str) -> set[int]:
        found = set()
        for data in (path.read_bytes() for path in slot.glob(pattern)):
            for start in range(4):
                found.update(struct.unpack_from(f"<{(len(data) - start) // 4}I", data, start))
        return found

    dlc = words("dlc*.savegamedata")
    missing = [name for found, names in ((words("game1.savegamedata"), wanted), (dlc, dlc_wanted if dlc else []))
               for name in names if name_hash(name) not in found]
    assert not missing, missing
    print(f"All {len(wanted)} names are in the save" + (f", and {len(dlc_wanted)} DLC names." if dlc else "; it has no DLC."))


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = {label: clean(text) for label, text in read_english(game).items()}
    characters, parts = Characters(game), read_ability_parts(game)

    # The story levels are the only areas with a True Hero target.
    levels, free_play = [], []
    for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area"):
        if "true_hero" not in [line.strip().lower() for line in lines]:
            continue
        number = len(levels) + 1
        label = f"Level {number}" if number < LEVEL_COUNT else "Bonus Level"
        name = value(lines, "name").split()[0].strip('"')
        levels.append((label, english[name.upper()], value(lines, "file")))
        listed = next(line for line in lines if line.lower().startswith("freeplayonly_abilities"))
        free_play.append((levels[-1][1], tuple(sorted({word.lower() for word in listed.replace('"', " ").split()[1:]}))))
    assert len(levels) == LEVEL_COUNT and levels[-1][2] == "Bonus_60sBatman", levels
    assert all(re.match(rf"{index}\D", level[2]) for index, level in enumerate(levels[:-1], 1)), levels
    level_index = {level[2].lower(): index for index, level in enumerate(levels)}

    dlc_levels = []
    for pack in DLC_PACKS:
        [lines] = [lines for lines in read_marked(game / f"__DLC{pack}__" / "LEVELS" / "AREAS.TXT", "area")
                   if "true_hero" in [line.strip().lower() for line in lines]]
        dlc_levels.append((english[value(lines, "name").upper()], value(lines, "file")))

    def level_of(room: str) -> int:
        """The level a room belongs to, or -1 for the hubs."""
        return next((index for file, index in level_index.items() if room.lower().startswith(file)), -1)

    vr_rooms, vr_tokens = [], {}
    for line in (game / "LEVELS" / "HUB" / "VRUNLOCKCONDITIONS.BINARY").read_text("latin-1").splitlines():
        fields = dict(re.findall(r"(\w+)='([^']*)'", line))
        if "VRRoom" in fields:
            vr_rooms.append((english[fields["VRRoom"].upper()], fields["VRRoom"], level_index[fields["NeedsArea"].lower()]))
            if "CharToken" in fields:
                vr_tokens[fields["CharToken"].lower()] = len(vr_rooms) - 1
    assert len(vr_rooms) == 21

    # Where each sold character's token is: (room, level or -1, VR Mission or -1).
    tokens = {char.lower(): (room, level_of(room), -1) for room, chars in CHARACTER_TOKENS.items() for char in chars.split()}
    tokens |= {char: (vr_rooms[index][1], -1, index) for char, index in vr_tokens.items()}

    entries, linked, position, vehicles = [], [], -1, False
    for raw in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        # The comments mark the file's parts.
        if re.match(r"//\s+Vehicles\b", raw):
            vehicles = True
        elif re.match(r"//\s+Locked Suit Tokens\b", raw):
            vehicles = False
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(raw), re.I)):
            continue
        position += 1  # In the game's own table.
        char_id, terms = match.group(1).lower(), match.group(2)
        if link := re.search(r'LinkedToChar\s+"([^"]+)"', terms, re.I):
            linked.append((char_id, position, link.group(1).lower()))
        if re.search(r"Do_Not_Show|no_progress", terms, re.I) or char_id.startswith("custom_"):
            continue  # Suits, other forms, VR Mission bodies and the player's own characters.
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        area = re.search(r'after_story_area\s+"([^"]+)"', terms, re.I)
        assert (price is not None) + (area is not None) + (char_id in OTHER_SOURCES) == 1, (char_id, terms)
        character = characters.read(char_id)
        room, level, mission = tokens.pop(char_id) if price else ("", -1, -1)
        if area:
            source, level = "level", level_index[area.group(1).lower()]
        elif not price:
            source, level = OTHER_SOURCES[char_id]
        else:
            source = "token"
        entries.append((char_id, position, english[character["name"] or char_id.upper()], abilities_of(character, parts), vehicles,
                        int(price.group(1)) if price else 0, source, level, mission,
                        f"{room}_{TOKEN_NAMES.get(char_id, char_id)}" if price else ""))
    assert not tokens, tokens
    assert position + 1 == COLLECTION_SIZE, position
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    positions = {entry[0]: entry[1] for entry in entries}
    assert set(STARTING) < set(positions) and set(OTHER_SOURCES) < set(positions)
    linked_rows = tuple((char_id, index, positions[target]) for char_id, index, target in linked
                        if target in positions and target not in STARTING)

    suits = [(english[characters.read(suit.lower())["name"]], level_of(room), f"{room}_{suit}")
             for room, found in SUIT_TOKENS.items() for suit in found.split()]
    extras = []
    for raw in (game / "COLLECTABLES" / "CHEATS.TXT").read_text("latin-1").splitlines():
        if match := re.match(r'\s*Cheat\s+"([^"]+)"\s+Cost\s+(\d+)(.*)', strip(raw), re.I):
            brick = re.search(r'UnlockOnRedBrick\s+"([^"]+)"', match.group(3), re.I)
            level = -1 if brick is None else next(
                index for index, name in enumerate(RED_BRICKS) if name.upper().endswith("_" + brick.group(1).upper()))
            extras.append((english[match.group(1).upper()], match.group(1), len(extras), int(match.group(2)), level))
    assert len(extras) == 20 and sorted(extra[4] for extra in extras) == [-1] * 4 + list(range(LEVEL_COUNT)), extras

    places = {key: english[label] if label else HUB_NAME for key, label in PLACES.items()}

    def numbered(kind: str, bricks: list[str]) -> list[tuple[str, str]]:
        counts, rows = {}, []
        for brick in bricks:
            place = places[brick.partition("_")[0]]
            counts[place] = counts.get(place, 0) + 1
            rows.append((place, counts[place], brick))
        return [(f"{place} - {kind}" + (f" {number}" if counts[place] > 1 else ""), brick) for place, number, brick in rows]

    quests = [(english[f"QUEST{number:02}"], brick) for number, brick in enumerate(QUESTS)]
    perils, puzzles, races = (numbered(kind, bricks) for kind, bricks in
                              (("Adam West in Peril", PERILS), ("Gold Brick", PUZZLES), ("Race", RACES)))
    assert (len(quests), len(perils), len(puzzles), len(races)) == (70, 14, 39, 30)
    token_places = tuple((room, places[room]) for room in CHARACTER_TOKENS if room in places)

    if len(sys.argv) > 2:
        wanted = [f"{file}_{kind}" for _label, _name, file in levels for kind in ("StoryComplete", "TrueHero")]
        wanted += [f"{room[1]}_StoryComplete" for room in vr_rooms]
        wanted += [*RED_BRICKS, *(suit[2] for suit in suits), *(entry[9] for entry in entries if entry[9])]
        wanted += [*(entry[0] for entry in (*entries, *linked_rows)), *(extra[1] for extra in extras)]
        wanted += [row[1] for table in (quests, perils, puzzles, races) for row in table]
        check_save(pathlib.Path(sys.argv[2]), wanted,
                   [f"{file}_{kind}" for _name, file in dlc_levels for kind in ("StoryComplete", "TrueHero")])

    WORLD.mkdir(exist_ok=True)
    write_module(WORLD / "level_data.py",
                 "LEGO Batman 3 levels, from LEVELS/AREAS.TXT and the DLC packs' own.\n\n"
                 "LEVELS: (number, English name, area file). The last one is the bonus level.\n"
                 "DLC_LEVELS: (English name, area file).\n"
                 "RED_BRICKS: the name of each level's red brick, in the order of LEVELS.\n"
                 "FREE_PLAY_ABILITIES: (level, the abilities the game lists as only needed in its Free Play). Not used by the logic.",
                 [("LEVELS", tuple(levels)), ("DLC_LEVELS", tuple(dlc_levels)), ("RED_BRICKS", RED_BRICKS),
                  ("FREE_PLAY_ABILITIES", tuple(free_play))], SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Batman 3 characters and vehicles, from CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: the ones that count towards 100%: (id, position in the game's collection table, unique English name,\n"
                 "abilities Batman and Robin lack, whether it is a vehicle, shop price or 0, where it comes from, LEVELS index or -1,\n"
                 "VR_ROOMS index or -1, the name of its character token). It comes from a \"token\", which puts it on sale, a \"level\",\n"
                 "the \"story\" (then the level is the first that needs it), or all \"perils\" or \"quests\".\n"
                 "LINKED: other forms that come with a character: (id, position, position of that character).\n"
                 "SUITS: the suit tokens: (English name, LEVELS index or -1, name).\n"
                 "TOKEN_PLACES: (room, English name) of the hubs that have character tokens.\n"
                 "COLLECTION_SIZE: the entries of COLLECTION.TXT, all of which are in the game's table.",
                 [("CHARACTERS", character_rows), ("LINKED", linked_rows), ("SUITS", tuple(suits)),
                  ("ABILITIES", tuple(ABILITIES.values())), ("STARTING", STARTING), ("TOKEN_PLACES", token_places),
                  ("COLLECTION_SIZE", position + 1)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Batman 3 Extras, from COLLECTABLES/CHEATS.TXT.\n\n"
                 "EXTRAS: (English name, name, number, price, LEVELS index of its red brick, or -1 if it is on sale from the start).",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    write_module(WORLD / "hub_data.py",
                 "What LEGO Batman 3's hubs hold.\n\n"
                 "VR_ROOMS: the VR Missions: (English name, room, LEVELS index of the level that opens it).\n"
                 "QUESTS, PERILS, PUZZLES, RACES: (English name, name of its Gold Brick). The game only names the quests; the rest are\n"
                 "numbered in the order of its files.",
                 [("VR_ROOMS", tuple(vr_rooms)), ("QUESTS", tuple(quests)), ("PERILS", tuple(perils)),
                  ("PUZZLES", tuple(puzzles)), ("RACES", tuple(races))], SCRIPT)
    sold = sum(entry[5] > 0 for entry in entries)
    print(f"{len(levels)} levels, {len(dlc_levels)} DLC levels, {len(entries)} characters ({sold} sold), {len(extras)} Extras")


if __name__ == "__main__":
    main()

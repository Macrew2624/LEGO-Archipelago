"""Generates the LEGO Jurassic World world's data modules from the game's extracted files.

Usage: python tools/extract_jurassic_data.py "<game folder>" [<a save slot's folder, savedgames/slot1>]

The game folder must hold the extracted .DAT contents (LEVELS/, CHARS/, COLLECTABLES/, STUFF/) next to LEGOJurassicWorld.exe.
Writes worlds/lego_jurassic_world/level_data.py, character_data.py, extra_data.py and hub_data.py. With a save, every name
the client looks things up by is compared with it.

Sources:
- LEVELS/AREAS.TXT: the levels and bonus levels.
- CHARS/COLLECTION.TXT: the characters, which ones are sold and for how much, and what gives them. The game numbers its
  collection table in this file's order.
- CHARS/<dir>/<file>.TXT, CHARS/ITEMS_TXT/ and ABILITIES/: each character's abilities. Many come with a tool.
- ABILITIES/CUSTOMISER/: the forms that come with a dinosaur's Amber Brick besides the usual three.
- COLLECTABLES/CHEATS.TXT and LEGOJurassicWorld.exe: the Extras, and the game's number for each.
- STUFF/TEXT/TEXT.CSV: English names.

The game finds a collectable by a hash of "<area or room>_<name>". The names below were read from the level files, or found by
trying names in the same style, and checked against the hashes in a save.
"""

import pathlib
import re
import struct
import sys

from extract_batman3_data import clean, name_hash, read_ability_parts
from extract_batman_data import unique_names, write_module
from extract_clone_wars_data import read_marked
from extract_hp_data import strip, value
from extract_pirates_data import read_english

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORLD = ROOT / "worlds" / "lego_jurassic_world"
SCRIPT = "extract_jurassic_data.py"

STARTING = ("dr_alan_grantdigsite", "elliedigsite")  # The first level is played as them once the raptor is in its pen.
LEVEL_COUNT, COLLECTION_SIZE = 20, 247

# Abilities that the starting pair lacks, by the game's own keywords. The files list which abilities a level's Free Play uses,
# but not which collectible needs which.
ABILITIES = {
    "ambertrackingcharacter": "tracking", "canlightupdarkareas": "light", "gogglenightvision": "night_vision",
    "canuseboltcutterimplied": "bolt_cutter", "canusecrowbarimplied": "crowbar", "canuseelectricchargeimplied": "jump_start",
    "canuseingenswitch": "ingen_access", "canusejwaccessswitch": "jurassic_world_access", "canuseteleports": "hatch",
    "chargeabilityaddon": "charge", "generictargeting": "shooting", "electricrifle": "electric_rifle",
    "canusecompymaze": "compy_tubes", "scanner": "scanner", "sonicattack": "scream", "lex_sonicattack": "scream",
    "kelly_sonicattack": "scream", "scenttrackingcharacter": "scent_trails", "raptorpounceability": "pounce",
    "canusephotoswitchimplied": "photographs", "canusefixit": "repair", "canusepuzzles": "equations",
    "goospitgunability": "black_lego", "canuseblacklego": "black_lego", "trexpeetargeting": "compy_herds",
    "canthrowropeimplied": "grapple", "canuseremotehacking": "hacking", "wall_climbing": "wall_climbing",
    "parachute": "gliding", "bushcamouflage": "camouflage", "scentcamouflage": "scent_camouflage",
    "roarattack": "amber_lego", "dinohyperstrengthability": "dinosaur_strength", "canusequakelegoimplied": "quake",
    "isswimmingdinosaur": "swimming", "isflyingdinosaur": "flying", "canusepteranodonholdsw": "hovering",
    "canusezorbremote": "gyrosphere",
}

# Where each level's Amber Brick is, and the dinosaur in it: the name of its folder in CHARS/CREATURE.
AMBER_BRICKS = (
    ("01_02_A_DigSite_AB_GALLI", "GALLIMIMUS"), ("02_02_A_TriceratopsRecovery_AB_TRIC", "TRICERATOPS"),
    ("03_03_A_TRexChase_AB_DILO", "DILOPHOSAURUS"), ("04_02_A_MaintenanceShed_AB_RAPTOR", "RAPTOR"),
    ("05_02_A_ControlRoom_AB_TREX", "TREX"), ("06_IslaSorna_AB_STEG", "STEGOSAURUS"),
    ("07_03_A_MobileLab_AB_COMPY", "COMPSOGNATHUS"), ("08_TheHunted_AB_PARA", "PARASAUROLOPHUS"),
    ("09_01_A_Compound_AB_APATO", "APATOSAURUS"), ("10_01_A_TheDocks_AB_BRACHIO", "BRACHIOSAURUS"),
    ("11_01_A_Runway_AB_CORY", "CORYTHOSAURUS"), ("12_02_A_CrashSite_AB_BARY", "BARYONYX"),
    ("13_01_A_BreedingFacility_AB_TROO", "TROODON"), ("14_02_A_TheCoast_AB_PTERA", "PTERANODON"),
    ("15_01_A_PteranodonNest_AB_SPINO", "SPINOSAURUS"), ("16_03_A_IndominusPaddock_AB_PACHY", "PACHYCEPHALOSAURUS"),
    ("17_01_A_GyrosphereEscape_AB_ANKYLO", "ANKYLOSAURUS"), ("18_OutOfBounds_AB_IREX", "IREX"),
    ("19_01_A_MainStreet_AB_DIMORPH", "DIMORPHODON"), ("20_01_A_InnovationCentre_AB_MOSA", "MOSASAURUS"),
)

HUBS = ("HUB_01_IslaNublar", "HUB_02_IslaSorna", "HUB_03_IslaSorna", "HUB_04_IslaNublar")
# The game calls the second and third hub the same.
HUB_FILMS = ("", " (The Lost World)", " (Jurassic Park III)", "")

# The red brick of each Extra, by hub. Two are listed under their hub's area.
RED_BRICKS = (
    "RB_SCOREX2 RB_RAPTORHEAD RB_8BITMUSIC RB_HAWAIIANSHIRTS RB_POWERBRICKDETECTOR RB_SCOREX8 RB_STUDMAGNET",
    "RB_GOLDBRICKDETECTOR RB_SCOREX4 RB_HELIUMVOICE", "RB_SCOREX6 RB_FASTBUILD RB_AMBERBRICKDETECTOR",
    "RB_GHOSTSTUDS RB_INVINCIBILITY RB_DESTROYONCONTACT RB_SCOREX10 RB_FASTINTERACT "
    "AREA_RB_MINIMIZECHARACTERS AREA_RB_MINIKITDETECTOR")

# The Gold Bricks of the hubs, numbered as in the game's files.
NUMBERED_BRICKS = {"PERIL": ((1, 2, 3, 4, 5, 6, 7, 9, 10), (11, 14, 15), (17, 18, 19), (8, 12, 13, 16, 20)),
                   "RACE": (range(1, 7), (7, 10, 11), (8, 9), range(12, 21)),
                   "PHOTO": ((1, 2, 3, 4, 5, 6, 9), (7,), (8,), range(10, 21)),
                   "DINOHEAL": ((1, 2, 3), (4, 7), (8,), (5, 6, 9, 10)),
                   "BRAWL": ((1, 3), (4,), (2, 6, 7), (5, 8, 9, 10, 11)),
                   "QUEST": ((1, 3), (), (9,), (6, 7))}
OTHER_BRICKS = (
    ("NUBLAR1", "A1 B1 B2 D1 D2 D3 F1 F2 F3 H1 T1 J1 J2 J3 P1_1 P3_1 P3_3 P4_1 P4_2 P4_3 P4_4 P5_1 P6_1 P7_1 P7_2 P7_3 P8_1 P9_1 "
                "P10_1 P10_2 P11_1 R1 R2 TS1_1 TS1_2 TS1_3 TS2_1 TS2_2 JK2_1 K1 L1 LM_02 M1 M2 N1 U_01 U_02 U_03 UQ_01",
     "AREA_GB_NUBLAR1_P1_2 AREA_GB_NUBLAR1_P1_4 AREA_GB_NUBLAR1_P3_2 AREA_GB_NUBLAR1_QUEST2_1 AREA_GB_NUBLAR1_LM_01"),
    ("SORNA1", "K1 K2 K3 K6 K7 L1 L2 L3 M1 M2 M3 T1 T2 T3 U1 U2 U3", "AREA_GB_SORNA1_P1"),
    ("SORNA2", "B3 C1 C2 C3 D2 D3 D4 EF1 F1 F2 F3 H2 H3 J1 J2 J4",
     "AREA_GB_SORNA2_B1 AREA_GB_SORNA2_D1 AREA_GB_SORNA2_EF2 AREA_GB_SORNA_H1 AREA_GB_SORNA2_J3"),
    ("NUBLAR4", "C_1 D E_3 KL_1 M_3 O2 O3 PQ3 Q_1 Q_2 S1 S3 W1 X2 X7",
     "AREA_GB_NUBLAR4_E1 AREA_GB_NUBLAR4_J1 AREA_GB_NUBLAR4_O1 AREA_GB_NUBLAR4_S2 AREA_GB_NUBLAR4_X4 GB_TREX_01 GB_TREX_02 "
     "GB_TREX_03 AREA_GB_TREX_04"))

TYPES = {"story": 0x60AD7021, "true_hero": 0x1BBDBDF5, "minikit": 0x331B6C77, "red_brick": 0xCA088DCC,
         "gold_brick": 0x646F2CD1, "amber_brick": 0xD9C8511C, "character": 0x774D4F35, "extra": 0xEF3A5C65}

# The game's list of cheats: the address of the name, 0, and the flags that the cheat sets while it is on.
CHEAT_TABLE, CHEAT_COUNT, EXE_SECTIONS = 0x1BB7850, 160, 0x400000


class Characters:
    """The abilities in the character files. Unlike in the older games, several folders have a file of the same name."""

    def __init__(self, game: pathlib.Path, table: dict[str, str] = ABILITIES):
        self.table = table  # The abilities to look for: the game's keyword and our name.
        self.paths, self.stems = {}, {}
        for path in sorted((game / "CHARS").rglob("*")):
            if path.suffix.lower() == ".txt":
                self.paths[path.relative_to(game).as_posix().lower()] = path
                self.stems.setdefault(path.stem.lower(), path)
        self.items = self.read_items(game / "CHARS" / "ITEMS_TXT")
        self.parts = read_ability_parts(game)

    @staticmethod
    def read_items(folder: pathlib.Path) -> dict[str, set[str]]:
        """What each tool lets its owner do, with what the tool it is based on does."""
        items: dict[str, set[str]] = {}
        bases: dict[str, str] = {}
        for path in sorted(folder.iterdir()):
            item = ""
            for raw in path.read_text("latin-1").splitlines():
                words = strip(raw).replace('"', " ").lower().split()
                if words[:1] == ["item_type"]:
                    item = words[1]
                    items.setdefault(item, set())
                elif words[:1] == ["reference"]:
                    bases[item] = words[1]
                elif words[:1] == ["ownerability"]:
                    items[item].add(words[2])
        for item in items:
            base = bases.get(item)
            while base:
                items[item] |= items[base]
                base = bases.get(base)
        return items

    def read(self, path: pathlib.Path) -> tuple[set[str], set[str]]:
        """A file's abilities and tools: later lines override earlier ones and the inherited file."""
        abilities, tools = set(), set()
        for raw in path.read_text("latin-1").splitlines():
            if not (match := re.match(r"([A-Za-z_]+)\s*(?:=\s*)?(.*)", strip(raw))):
                continue
            key, words = match.group(1).lower(), match.group(2).replace('"', " ").lower().split()
            if key == "txt_file":
                name = words[0].replace("\\", "/")
                name = name if name.endswith(".txt") else name + ".txt"
                found = self.read(self.paths[name] if "/" in name else path.with_name(name.upper()))
                abilities |= found[0]
                tools |= found[1]
            elif key == "clear_default_items":
                tools.clear()
            elif key == "default_item":
                tools.add(words[0])
            elif key == "ability":
                (abilities.discard if words[-1] in ("off", "suppress") else abilities.add)(words[0])
        return abilities, tools

    def folder(self, char_id: str) -> str:
        return self.stems[char_id].parent.name

    def abilities_of(self, char_id: str) -> tuple[str, ...]:
        abilities, tools = self.read(self.stems[char_id])
        found, todo = set(), [*abilities, *(ability for tool in tools for ability in self.items[tool])]
        while todo:
            if (ability := todo.pop()) not in found:
                found.add(ability)
                todo += self.parts.get(ability, ())
        return tuple(dict.fromkeys(ours for keyword, ours in self.table.items() if keyword in found))


def read_cheat_numbers(exe: bytes, table: int = CHEAT_TABLE) -> dict[str, tuple[int, int]]:
    """Each cheat's place in the executable's list, and its flags."""
    start = struct.unpack_from("<I", exe, 0x3C)[0]
    sections = [struct.unpack_from("<4I", exe, start + 24 + struct.unpack_from("<H", exe, start + 20)[0] + index * 40 + 8)
                for index in range(struct.unpack_from("<H", exe, start + 6)[0])]

    def offset(address: int) -> int:
        address -= EXE_SECTIONS
        return next((address - first + raw for _size, first, size, raw in sections if first <= address < first + size), -1)

    found = {}
    for index in range(CHEAT_COUNT):
        name, zero, flags = struct.unpack_from("<IIQ", exe, offset(table) + index * 16)
        if name and zero == 0 and (at := offset(name)) > 0:
            found[exe[at:exe.index(b"\0", at)].decode("latin-1").upper()] = (index, flags)
    return found


def check_save(slot: pathlib.Path, wanted: list[str]) -> None:
    """Every name must be in the save, in which each collectable starts with its name's hash."""
    data, found = (slot / "game1.savegamedata").read_bytes(), set()
    for start in range(4):
        found.update(struct.unpack_from(f"<{(len(data) - start) // 4}I", data, start))
    missing = [name for name in wanted if name_hash(name) not in found]
    assert not missing, missing
    print(f"All {len(wanted)} names are in the save.")


def main() -> None:
    game = pathlib.Path(sys.argv[1])
    english = {label: clean(text) for label, text in read_english(game).items()}
    # The list has this one twice, the second time with the name from an older game.
    english["CHEAT_SCOREX2"] = "Score x2"
    characters = Characters(game)

    # The areas with a True Survivor target are the levels and, before the hubs, the bonus levels.
    levels, bonus_levels, free_play = [], [], []
    for lines in read_marked(game / "LEVELS" / "AREAS.TXT", "area"):
        if "true_hero" not in [line.strip().lower() for line in lines]:
            continue
        file = value(lines, "file")
        name = english[value(lines, "name").split()[0].strip('"').upper()]
        if "amber_bonus_area" in [line.strip().lower() for line in lines]:
            bonus_levels.append((name, file))
            continue
        levels.append((f"Level {len(levels) + 1}", name, file))
        if listed := [line for line in lines if line.lower().startswith("freeplayonly_abilities")]:
            free_play.append((name, tuple(sorted({word.lower() for word in listed[0].replace('"', " ").split()[1:]}))))
    assert len(levels) == LEVEL_COUNT and len(bonus_levels) == 6, (levels, bonus_levels)
    assert all(level[2].startswith(f"{index:02}_") for index, level in enumerate(levels, 1)), levels
    level_index = {level[2].lower(): index for index, level in enumerate(levels)}
    assert all(name[:2] == f"{index:02}" for index, (name, _dino) in enumerate(AMBER_BRICKS, 1))

    entries, position, vehicles, order, shown = [], -1, False, {}, set()
    for raw in (game / "CHARS" / "COLLECTION.TXT").read_text("latin-1").splitlines():
        if re.match(r"//\s+Vehicles\b", raw):
            vehicles = True
        elif re.match(r"//\s+Custom Minifigs\b", raw):
            vehicles = False
        if not (match := re.match(r'\s*collect\s+"([^"]+)"(.*)', strip(raw), re.I)):
            continue
        position += 1  # In the game's own table.
        char_id, terms = match.group(1).lower(), match.group(2)
        order[char_id] = position
        if not re.search(r"no_progress", terms, re.I):
            shown.add(char_id)
        price = re.search(r"buy_in_shop\s+(\d+)", terms, re.I)
        area = re.search(r'(collect|unlock)_after_story_area\s+"([^"]+)"', terms, re.I)
        if not price and not area:
            continue  # Dinosaurs, bodies that levels need, and the player's own characters.
        assert (area is not None and area.group(1).lower() == "collect") == (price is None), (char_id, terms)
        level = level_index[area.group(2).lower()] if area else -1
        if price is None:
            source = "story"
        elif area:
            source = "level"
        else:
            source = "films" if char_id in ("mrdna", "spielberg") else "hub"
        entries.append((char_id, position, english[char_id.upper()], characters.abilities_of(char_id), vehicles,
                        int(price.group(1)) if price else 0, source, level))
    assert position + 1 == COLLECTION_SIZE, position
    names = unique_names([(entry[0], entry[2]) for entry in entries])
    character_rows = tuple((*entry[:2], names[entry[0]], *entry[3:]) for entry in entries)
    assert not any(characters.abilities_of(char_id) for char_id in STARTING)

    # A dinosaur's Amber Brick gives its usual form, the skeleton's look and the one to customise, and what its own file adds.
    dinosaurs, seen = [], set()
    for level, (amber, dinosaur) in enumerate(AMBER_BRICKS):
        forms = [dinosaur, f"{dinosaur}_SKELETON", f"CUSTOM_{dinosaur}"]
        customiser = game / "ABILITIES" / "CUSTOMISER" / f"CUSTOM_DINO_{dinosaur}.TXT"
        if customiser.exists():
            forms += re.findall(r'^\s*unlock_char\s*=\s*"([^"]+)"', customiser.read_text("latin-1"), re.M | re.I)
        forms = sorted({form.lower() for form in forms if form.lower() in shown}, key=order.__getitem__)
        assert len(forms) >= 3, forms
        # The babies do less, the skeletons the same, and one skeleton has no file.
        abilities = {ability for form in forms if not re.match("baby|.*_skeleton$", form)
                     for ability in characters.abilities_of(form)}
        # The plain raptor is not one the player gets.
        main_form = dinosaur.lower() if dinosaur.lower() in shown else forms[0]
        dinosaurs.append((main_form, order[main_form], english[main_form.upper()],
                          tuple(ability for ability in dict.fromkeys(ABILITIES.values()) if ability in abilities), level, amber,
                          tuple(forms)))
        seen.update(forms)
    # Everything else that counts: what is on sale or given, the level bodies and the custom characters.
    left = shown - seen - {entry[0] for entry in entries}
    assert left == {"ellieheadset_hairup", "steer", *(f"custom_{number:02}" for number in range(1, 11))}, left

    red_bricks = {name.rpartition("RB_")[2]: (hub, f"{HUBS[hub]}_{name}")
                  for hub, found in enumerate(RED_BRICKS) for name in found.split()}
    numbers, extras = read_cheat_numbers((game / "LEGOJurassicWorld.exe").read_bytes()), []
    for raw in (game / "COLLECTABLES" / "CHEATS.TXT").read_text("latin-1").splitlines():
        if match := re.match(r'\s*Cheat\s+"([^"]+)"\s+Cost\s+(\d+)(.*)', strip(raw), re.I):
            brick = re.search(r'UnlockOnRedBrick\s+"RB_([^"]+)"', match.group(3), re.I)
            hub, red_brick = red_bricks.pop(brick.group(1).upper())
            index, flags = numbers[match.group(1).upper()]
            extras.append((english[match.group(1).upper()], match.group(1), len(extras), int(match.group(2)), hub, red_brick,
                           index, flags))
    assert len(extras) == 20 and not red_bricks, (extras, red_bricks)

    hub_names = tuple(english[hub.upper()] + film for hub, film in zip(HUBS, HUB_FILMS))
    bricks = {kind: [(hub, number, f"{HUBS[hub]}_GB_{kind}_{number:02}") for hub, found in enumerate(rows) for number in found]
              for kind, rows in NUMBERED_BRICKS.items()}
    free = []
    for hub, (place, found, others) in enumerate(OTHER_BRICKS):
        listed = [f"GB_{place}_{name}" for name in found.split()] + others.split()
        free += [(hub, number, f"{HUBS[hub]}_{name}") for number, name in enumerate(listed, 1)]
    assert [len(bricks[kind]) for kind in NUMBERED_BRICKS] == [20, 20, 20, 10, 11, 5] and len(free) == 117, len(free)

    if len(sys.argv) > 2:
        wanted = [f"{file}_{kind}" for file in (*(level[2] for level in levels), *(bonus[1] for bonus in bonus_levels))
                  for kind in ("StoryComplete", "TrueHero")]
        wanted += [amber for amber, _dinosaur in AMBER_BRICKS] + [form for dinosaur in dinosaurs for form in dinosaur[6]]
        wanted += [entry[0] for entry in entries] + [name for extra in extras for name in (extra[1], extra[5])]
        wanted += [row[2] for table in (*bricks.values(), free) for row in table]
        assert len({name_hash(name) for name in wanted}) == len(wanted)
        check_save(pathlib.Path(sys.argv[2]), wanted)

    WORLD.mkdir(exist_ok=True)
    write_module(WORLD / "level_data.py",
                 "LEGO Jurassic World levels, from LEVELS/AREAS.TXT.\n\n"
                 "LEVELS: (number, English name, area file).\n"
                 "BONUS_LEVELS: (English name, area file).\n"
                 "FREE_PLAY_ABILITIES: (level, the abilities the game lists as only needed in its Free Play). Not used by the logic.",
                 [("LEVELS", tuple(levels)), ("BONUS_LEVELS", tuple(bonus_levels)), ("FREE_PLAY_ABILITIES", tuple(free_play))],
                 SCRIPT)
    write_module(WORLD / "character_data.py",
                 "LEGO Jurassic World characters, vehicles and dinosaurs, from CHARS/COLLECTION.TXT and the character files.\n\n"
                 "CHARACTERS: (id, position in the game's collection table, unique English name, abilities the starting pair\n"
                 "lacks, whether it is a vehicle, shop price or 0, where it comes from, LEVELS index or -1). A \"story\" character is\n"
                 "given by that level. The others are sold: once a \"level\" is complete, once something in a \"hub\" is done\n"
                 "(mostly rescuing the character), or once all the \"films\" are complete.\n"
                 "DINOSAURS: (id of the usual form, its position, English name, abilities, LEVELS index of the Amber Brick, the Amber\n"
                 "Brick's name, ids of every form).\n"
                 "COLLECTION_SIZE: the entries of COLLECTION.TXT, all of which are in the game's table.",
                 [("CHARACTERS", character_rows), ("DINOSAURS", tuple(dinosaurs)),
                  ("ABILITIES", tuple(dict.fromkeys(ABILITIES.values()))), ("STARTING", STARTING),
                  ("COLLECTION_SIZE", position + 1)], SCRIPT)
    write_module(WORLD / "extra_data.py",
                 "LEGO Jurassic World Extras, from COLLECTABLES/CHEATS.TXT and the executable.\n\n"
                 "EXTRAS: (English name, name, number, price, HUBS index of its red brick, the red brick's name, its place in the\n"
                 "executable's list of cheats, the flags it sets while it is on).",
                 [("EXTRAS", tuple(extras))], SCRIPT)
    write_module(WORLD / "hub_data.py",
                 "What LEGO Jurassic World's hubs hold.\n\n"
                 "HUBS: English names. The game calls the second and third the same.\n"
                 "PERILS, RACES, PHOTOS, SICK_DINOSAURS, BRAWLS, QUESTS: (HUBS index, the game's number, name of its Gold Brick).\n"
                 "GOLD_BRICKS: the other ones, numbered in the order of this list.",
                 [("HUBS", hub_names), ("PERILS", tuple(bricks["PERIL"])), ("RACES", tuple(bricks["RACE"])),
                  ("PHOTOS", tuple(bricks["PHOTO"])), ("SICK_DINOSAURS", tuple(bricks["DINOHEAL"])),
                  ("BRAWLS", tuple(bricks["BRAWL"])), ("QUESTS", tuple(bricks["QUEST"])), ("GOLD_BRICKS", tuple(free))], SCRIPT)
    sold = sum(entry[5] > 0 for entry in entries)
    print(f"{len(levels)} levels, {len(bonus_levels)} bonus levels, {len(entries)} characters ({sold} sold), "
          f"{len(dinosaurs)} dinosaurs, {len(extras)} Extras, {sum(map(len, bricks.values())) + len(free)} Gold Bricks in hubs")


if __name__ == "__main__":
    main()

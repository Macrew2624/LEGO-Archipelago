"""Story characters and vehicles playable in each chapter's Story scripts.

Derived from the Steam extraction's CHARS/COLLECTION.TXT ``story`` entries and
the chapter scripts' ``character ... player`` declarations. IDs in the lists
refer to STORY_UNLOCK_CHECKS below.
"""

STORY_UNLOCK_CHECKS = (
    "tc14", "jarjarbinks", "amidala", "captainpanaka", "newanakinspod", "padmebattle", "r2d2", "anakin_boy",
    "anakinsspeeder", "obiwankenobi_jedimaster", "r4_p17", "anakin_padawan", "padmegeo", "c3po", "macewindu",
    "padmeclawed", "yoda", "jedistarfighter_yellow_ep3", "jedistarfighter_red_ep3", "obiwankenobi_ep3",
    "anakin_jedi", "palpatine", "clone_ep3_sand", "chewbacca", "princessleia", "captainantilles", "rebelfriend",
    "lukeskywalker_tatooine", "benkenobi", "hansolo", "hansolo_stormtrooper", "lukeskywalker_stormtrooper",
    "xwing", "ywing", "snowspeeder", "hansolo_hoth", "princessleia_hoth", "millenniumfalcon",
    "lukeskywalker_pilot", "lukeskywalker_dagobah", "lukeskywalker_bespin", "landocalrissian",
    "princessleia_bespin", "princessleia_boushh", "lukeskywalker_jedi", "hansolo_skiff", "lando_palaceguard",
    "princessleia_slave", "princessleia_endor", "lukeskywalker_endor", "hansolo_endor", "wicket", "darthvader",
    "newrepublicgunship", "naboostarfighter",
)

# Chapter index -> indices in STORY_UNLOCK_CHECKS, following the 36 mapped
# chapter scripts in CHAPTER_ENTRIES. The original Gunship Cavalry bonus level
# is separate from the Story chapter.
CHAPTER_STORY_UNLOCK_CHECKS = {
    0: (0,), 1: (1,), 2: (2, 3), 3: (4,), 4: (3, 5, 6, 7), 5: (),
    6: (8,), 7: (9, 10), 8: (11, 12, 6, 13), 9: (14, 6, 9, 11, 15),
    10: (53,), 11: (9, 11, 16), 12: (17, 18, 19, 20), 13: (19, 20, 6, 21),
    14: (19, 22), 15: (16, 23), 16: (19, 16), 17: (19, 20),
    18: (24, 25, 26, 13, 6), 19: (27, 28, 13, 6), 20: (27, 28, 6, 13, 29, 23),
    21: (30, 31, 23, 6, 13, 28), 22: (29, 23, 24, 27, 6, 13),
    23: (32, 33), 24: (34,), 25: (35, 36, 13, 23), 26: (37, 32),
    27: (38, 6, 39, 16), 28: (40, 6), 29: (41, 42, 23, 6, 13),
    30: (43, 23, 44, 13, 6, 45), 31: (46, 44, 23, 45, 13, 6, 47),
    32: (48, 49), 33: (50, 48, 6, 23, 13, 51), 34: (44, 52), 35: (37, 32),
}

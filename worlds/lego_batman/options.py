from dataclasses import dataclass

from Options import PerGameCommonOptions


@dataclass
class LegoBatmanOptions(PerGameCommonOptions):
    """Player options. Add them as the world grows; mirror each one in slot_data so the client can follow it
    (see worlds/lego_star_wars_tcs/options.py and client/LegoStarWarsTCS/SlotOptions.cs for the pattern)."""

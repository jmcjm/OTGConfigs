OTGConfigs
==========
BetterTerrainEngine (BTE) configurations for Minecraft 26.4.1. They were written for OpenTerrainGenerator (OTG), its predecessor,
on Minecraft 1.12.2; `CHANGES.md` says how to install them and what changed. Needs BTE alpha-1.0 or newer.

The Nether configuration is derived (with permission) from that created by 
YakaryBovine, as discussed on reddit [here](https://www.reddit.com/r/Minecraft/comments/20pckp/the_nether_as_youve_nether_seen_it_before/).


Chest Loot Tables
-----------------
Custom structures derived from vanilla Minecraft designs use the vanilla
Minecraft loot table for their chests.

To generate chest loot, you must provide a datapack that supplies those loot
tables. You may find the following links helpful:

 * https://github.com/skylinerw/guides/blob/master/java/loot%20tables.md
 * https://minecraft.gamepedia.com/Loot_table
 * https://minecraft.gamepedia.com/Data_pack

The chest loot table IDs used in all custom structures are tabulated below.

| World   | Structure              | Loot table                                  |
| :---    | :---                   | :---                                        |
| The End | `EndEggEndermite`      | `otgconfigs:chests/end_egg_endermite`       |
| The End | `EndEggEnderman`       | `otgconfigs:chests/end_egg_enderman`        |
| The End | `EndSpikeSilverfish`   | `otgconfigs:chests/end_spike_silverfish`    |
| The End | `EndTempleCoral`       | `otgconfigs:chests/end_temple_coral`        |
| The End | `EndTempleSmall`       | `otgconfigs:chests/end_temple_small`        |
| The End | `EndTempleSmallFrosty` | `otgconfigs:chests/end_temple_small_frosty` |
| The End | `EndVillagerPod`       | `otgconfigs:chests/end_villager_pod`        |

The `EndVillagerPod` structure has two chests, but only one of them has loot.



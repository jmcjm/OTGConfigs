# Port to OpenTerrainGenerator 0.6 / Minecraft 26.4.1

`world_nether` and `world_the_end` were written for OTG 1.12.2 v6 on Spigot. They are now the DimensionPresets
`OTGConfigs Nether` and `OTGConfigs The End`, and the WorldPreset `OTGConfigs World` puts them behind the Nether and End
portals of a vanilla overworld. The originals are in the history (branch `master`).

**Install:** copy `DimensionPresets/` and `WorldPresets/` into `config/OpenTerrainGenerator/` and create a world of the type
"OTGConfigs World" (server: `level-type=otg\:otgconfigs_world`). The loot tables `otgconfigs:chests/...` of the README are
still up to a data pack of your own; without it those chests are empty, as before.

**Regenerate:** `scripts/Nbt.java` (compile and run with the 26.4.1 server jar and its libraries) upgrades the tile entity and
villager files of both `WorldObjects` folders, `scripts/convert.py <original> <converted nbt> <output>` writes the rest.

## Translated without a change of meaning

- **Terrain:** volatility, weights, average heights and fractures by the formulas of 1.12, with the 1.12 column formula
  (`ContinentalCurve: Legacy`). Both worlds keep Y 0 to 255: they are dimensions of their own, 1.12 gave them that height and
  the heights, stripes and ore ranges are made for it. The bedrock floor of the End stays too.
- **Biome layout:** `BiomeMode: BeforeGroups` is gone; one biome group with the same rarities gives the same odds. That mode
  placed isles and borders by `BiomeSize` and `BiomeRarity` and ignored the `...WhenIsle` keys. So SkyOasis fills the inside
  of every larger SkyDesert, which its `BiomeRarityWhenIsle: 1` does not suggest.
- **Inheritance:** `BiomeExtends` is written out: the resources of the parent follow the child's own, without those the child
  has itself. The three parent biomes are kept and never placed.
- **Liquids:** `UseWorldWaterLevel: true` took the liquid of the world as well as its level (lava in the Nether, air in the
  End). 26.4 takes the level only, so every biome now names both.
- **Caves:** OTG's own carvers, as in 1.12, no noise caves and no ore veins.
- **Blocks, items, tile entities, villager trades:** Minecraft's own flattening table and data fixers, after reading each name
  the way v6 did: `LAVA` and `SNOW` are still lava and the snow block, stairs without data face north. Seven old Nether objects
  and the lava fountains leave out data 0 instead; they are read that way. Doors take each property from the half that
  held it.
- **ReplacedBlocks:** v6 went over each chunk several times, so results are replaced again: lava at Y 60 to 96 in OchreDesert
  and ScorchedForest ends up as the concrete powder of that height.
- **Mobs and colours:** a biome with `ReplaceToBiomeName` was saved as that vanilla biome, and the game took mobs and colours
  from there. The 1.12 lists of those biomes are written out. The `SpawnMonsters` lists in the original files never had an
  effect. Example: RedDesert has the mobs of a desert, not ghasts. Hell, Sky and Ocean have the name of a vanilla biome and
  were that biome. So Hell is the only biome with the Nether mobs of 1.12.2: ghasts, zombie pigmen (now zombified piglins),
  magma cubes and a few endermen. Piglins did not exist.
- **Light in the End:** no sky light (`HasSkylight: false`), as in 1.12; today's vanilla End has it. Under sky light only
  endermen would spawn on open ground; without it all monsters of the biome can. The brightness has not been seen in a game
  client; `AmbientLight` (0.25) in `DimensionPresetConfig.ini` changes it.

## Left out

- `CustomObject(UseWorld)`: it placed nothing in any OTG 1.12. NetherTemple, WitherTemple, NetherCottage, NetherClaw,
  NetherPortal, NetherwartFarm, Nethersaur and the lava fountains therefore never stood in this world. The objects are
  converted and can be placed with `CustomObject(NetherTemple,...)`.
- The structures the author had commented out ("PvE 24") stay unused; their objects are converted.
- Nothing newer than 1.12: no bastions, ruined portals, fossils, End cities, new ores, plants or mobs.

## Different from the original

- **Villages in SkyPlains are off.** OTG 0.6 stops generating when the world config has `WaterBlock: minecraft:air` and a
  structure asks for the surface. The End config therefore says water, which is never placed, and all biomes say air. Structures
  then take Y 63 for the surface where the ground is lower, and the villages of SkyPlains (ground at Y 50) would float. Once
  OTG accepts air there: `WaterBlock: minecraft:air` in `DimensionPresetConfig.ini` and `VillageType: sandstone` in
  `SkyPlains.bc`. SkyDesert keeps its villages; in its hollows below Y 62 one can stand too high.
- **Dragon fight:** 1.12 had the dragon and the exit portal, but not the ten obsidian pillars with crystals. OTG has only both
  together (`CreateDragonFight`), so the pillars are new.
- **Fortresses** spawn blazes and wither skeletons in the open, as in vanilla. OTG v6 forgot that list and had only the spawners.
- **Mineshafts** are rarer: 0.4 % of the chunks instead of 1 %, OTG 26.4 cannot change that.
- **Caves** end at Y 9 (Y 2 in v6), so the lava at Y 1 to 6 is rarely seen.
- **Volatility** and its weights are blended between neighbouring biomes; 1.12 switched at the border.
- **No animals:** `SpawnCreatures` is empty. New chunks had none in 1.12, and later ones needed grass and light above 8. Only the
  grass of SkyOasis allowed them, next to a light, and that is gone. Today's rules would also allow rabbits on sand and snow.
- **Village and temple styles** are those of 26.4.
- `Author` and `Description` were unset ("Unknown"); they now carry the credits of the README.

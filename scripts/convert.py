#!/usr/bin/env python3
"""Converts OTGConfigs' world_nether and world_the_end (OTG 1.12.2 on Bukkit) to OpenTerrainGenerator 0.6 / Minecraft 26.4.1.

Usage: convert.py <source> <converted nbt> <output>
  source         a checkout of the original (branch master): world_nether/ and world_the_end/
  converted nbt  output of Nbt.java for both worlds: <dir>/world_nether, <dir>/world_the_end
  output         gets DimensionPresets/ and WorldPresets/

"1.12" below means OTG 1.12.2 v6 for Spigot, the release these files were written for, unless another version is named.
"""
import gzip
import json
import os
import re
import shutil
import struct
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import materials as M  # noqa: E402

SRC, NBT, OUT = sys.argv[1:4]
TOP = 255
AUTHOR = 'totemo; the Nether derives, with permission, from the one by YakaryBovine'

WORLDS = {
    'world_nether': dict(folder='OTGConfigs Nether', registry='otgconfigs_nether', type='NETHER',
                         description='The Nether of totemo\'s OTGConfigs: deserts, mesas, obsidian plains, quartz hills and '
                                     'glowstone forests around a sea of lava, open to the top.',
                         fog=0x330808, sky=0x330808, ocean='NetherrackOnlyResources'),
    'world_the_end': dict(folder='OTGConfigs The End', registry='otgconfigs_the_end', type='END',
                          description='The End of totemo\'s OTGConfigs: concrete powder mesas, striped mountains, glaciers, '
                                      'a dried-out ocean with dead coral, end city towers and floating ships.',
                          fog=0x181318, sky=0x000000, ocean='Ocean'),
}

# Older objects, exported by a tool that left data 0 out: they write data 1, 2, 3 and never 0.
BARE_IS_ZERO = {'NetherClaw', 'NetherCottage', 'NetherPortal', 'NetherTemple', 'NetherwartFarm', 'Nethersaur',
                'WitherTemple', 'LavaFountain', 'LavaFountainOrnate'}


# ------------------------------------------------------------------ reading

def split_args(s):
    out, depth, cur = [], 0, ''
    for c in s:
        depth += (c in '([') - (c in ')]')
        if c == ',' and depth == 0:
            out.append(cur.strip())
            cur = ''
        else:
            cur += c
    out.append(cur.strip())
    return out


def read_config(path):
    settings, funcs = OrderedDict(), []
    for raw in open(path, encoding='utf-8'):
        s = raw.strip()
        if not s or s.startswith('#'):
            continue
        m = re.match(r'^([A-Za-z]+)\((.*)\)$', s)
        if m:
            funcs.append((m[1], split_args(m[2])))
        else:
            k, v = s.split(':', 1)
            settings.setdefault(k.strip(), v.strip())
    return settings, funcs


def analogous(a, b):
    """Resource.isAnalogousTo of 1.12: an inherited line is left out when the child has one of the same kind."""
    (fa, xa), (fb, xb) = a, b
    if fa != fb:
        return False
    if fa in ('UnderGroundLake', 'Dungeon'):
        return True
    if fa == 'CustomObject':
        return set(xa) == set(xb)
    if fa == 'CustomStructure':
        return set(xa[::2]) == set(xb[::2])
    if fa == 'Tree':
        return set(xa[1::2]) == set(xb[1::2])
    if fa in ('SurfacePatch', 'IceSpike'):
        return xa[:2] == xb[:2]
    return xa[0] == xb[0]


def inherit(biomes, name):
    """BiomeExtends with ResourceInheritance: settings fall back to the parent, its resources follow the child's own."""
    settings, funcs = biomes[name]
    parent = settings.get('BiomeExtends')
    if not parent:
        return settings, funcs
    ps, pf = inherit(biomes, parent)
    merged = OrderedDict(settings)
    for k, v in ps.items():
        merged.setdefault(k, v)
    assert settings['ResourceInheritance'] == 'true'
    return merged, funcs + [p for p in pf if not any(analogous(p, c) for c in funcs)]


# ------------------------------------------------------------------ small conversions

def num(x):
    x = round(float(x), 12)
    return str(int(x)) if x == int(x) and abs(x) < 1e15 else repr(x)


def dec(x):
    return repr(round(float(x), 12))


def color(v):
    return f'0x{v:06X}'


def legacy_volatility(v):
    v = float(v)
    return 1.0 / (abs(v) + 1.0) if v < 0 else v + 1.0


NAMED_PLANTS = {'deadbush', 'brownmushroom', 'redmushroom', 'poppy', 'dandelion', 'fern', 'tallgrass'}


def plant(t):
    return t if t.lower() in NAMED_PLANTS else M.block(t)


def sources(toks):
    return ','.join(M.source_list(toks))


def top(y):
    return min(int(y), TOP)


# ------------------------------------------------------------------ resources

def resource(fn, a):
    if fn == 'Ore':
        return f'Ore({M.block(a[0])},{a[1]},{a[2]},{a[3]},{a[4]},{top(a[5])},{sources(a[6:])})'
    if fn == 'Liquid':
        return f'Liquid({M.block(a[0])},{a[1]},{a[2]},{a[3]},{top(a[4])},{sources(a[5:])})'
    if fn == 'SmallLake':
        return f'SmallLake({M.block(a[0])},{a[1]},{a[2]},{a[3]},{top(a[4])})'
    if fn == 'Dungeon':
        return f'Dungeon({a[0]},{a[1]},{a[2]},{top(a[3])})'
    if fn == 'Plant':
        return f'Plant({plant(a[0])},{a[1]},{a[2]},{a[3]},{top(a[4])},{sources(a[5:])})'
    if fn == 'Grass':
        return f'Grass({plant(a[0])},{a[1]},{a[2]},{a[3]},{sources(a[4:])})'
    if fn in ('Cactus', 'Boulder'):
        return f'{fn}({M.block(a[0])},{a[1]},{a[2]},{a[3]},{top(a[4])},{sources(a[5:])})'
    if fn == 'SurfacePatch':
        return f'SurfacePatch({M.block(a[0])},{M.block(a[1])},{a[2]},{top(a[3])},{sources(a[4:])})'
    if fn == 'IceSpike':
        return f'IceSpike({M.block(a[0])},{a[1]},{a[2]},{a[3]},{a[4]},{top(a[5])},{sources(a[6:])})'
    if fn == 'Well':
        return f'Well({",".join(M.block(x) for x in a[:3])},{a[3]},{a[4]},{a[5]},{top(a[6])},{sources(a[7:])})'
    if fn in ('UnderGroundLake', 'Tree', 'CustomStructure'):
        return f'{fn}({",".join(a)})'
    raise SystemExit(f'unknown resource {fn}({",".join(a)})')


# ------------------------------------------------------------------ ReplacedBlocks

def replaced_blocks(name, value):
    if value in ('', 'None'):
        return 'None'
    rules = []
    for part in re.findall(r'\(([^()]*)\)', value):
        frm, to, lo, hi = part.split(',')
        rules.append((frm, to, int(lo), top(hi)))
    out = []
    covered = {}
    for i, (frm, to, lo, hi) in enumerate(rules):
        assert ':' not in frm, 'v6 ignored the data of the replaced block'
        # The result of a rule goes through the later rules as well: 1.12 replaced each chunk several times.
        for y in range(lo, hi + 1):
            key = (M.parse(frm)[0], y)
            assert key not in covered, f'{name}: {frm} replaced twice at Y {y}'
            covered[key] = to
        cuts = [(lo, hi, to)]
        for f2, t2, l2, h2 in rules[i + 1:]:
            if M.parse(f2)[0] != M.parse(to)[0]:
                continue
            nxt = []
            for l, h, t in cuts:
                a, b = max(l, l2), min(h, h2)
                if t != to or a > b:
                    nxt.append((l, h, t))
                    continue
                nxt += [c for c in ((l, a - 1, t), (a, b, t2), (b + 1, h, t)) if c[0] <= c[1]]
            cuts = nxt
        # Nothing in these worlds places another variety of a replaced block, granite for STONE for example.
        out += [(M.block(frm), M.block(t), l, h) for l, h, t in cuts]
    return ','.join(f'({f},{t},{l},{h})' for f, t, l, h in out)


# ------------------------------------------------------------------ mobs

def mob(name, weight, lo, hi):
    return {'mob': 'minecraft:' + name, 'weight': weight, 'min': lo, 'max': hi}


MONSTERS = [mob('spider', 100, 4, 4), mob('zombie', 95, 4, 4), mob('zombie_villager', 5, 1, 1), mob('skeleton', 100, 4, 4),
            mob('creeper', 100, 4, 4), mob('slime', 100, 4, 4), mob('enderman', 10, 1, 4), mob('witch', 5, 1, 1)]
FARM = [mob('sheep', 12, 4, 4), mob('pig', 10, 4, 4), mob('chicken', 10, 4, 4), mob('cow', 8, 4, 4)]


def without(mobs, *names):
    return [m for m in mobs if m['mob'][10:] not in names]


ICY = (without(MONSTERS, 'skeleton') + [mob('skeleton', 20, 4, 4), mob('stray', 80, 4, 4)],
       [mob('rabbit', 10, 2, 3), mob('polar_bear', 1, 1, 2)])
DRY = (without(MONSTERS, 'zombie', 'zombie_villager')
       + [mob('zombie', 19, 4, 4), mob('zombie_villager', 1, 1, 1), mob('husk', 80, 4, 4)], [mob('rabbit', 4, 2, 3)])
# Spawn lists of vanilla 1.12.2: (monsters, creatures). Every other vanilla biome also has squid and bats.
VANILLA_MOBS = {
    'minecraft:birch_forest': (MONSTERS, FARM),
    'minecraft:river': (MONSTERS, []),
    'minecraft:ocean': (MONSTERS, []),
    'minecraft:beaches': (MONSTERS, []),
    'minecraft:mesa': (MONSTERS, []),
    'minecraft:jungle': (MONSTERS + [mob('ocelot', 2, 1, 1)],
                         FARM + [mob('parrot', 40, 1, 2), mob('chicken', 10, 4, 4)]),
    'minecraft:mutated_ice_flats': ICY, 'minecraft:ice_flats': ICY, 'minecraft:ice_mountains': ICY,
    'minecraft:desert': DRY, 'minecraft:desert_hills': DRY,
    'minecraft:extreme_hills': (MONSTERS, FARM + [mob('llama', 5, 4, 6)]),
    'minecraft:smaller_extreme_hills': (MONSTERS, FARM + [mob('llama', 5, 4, 6)]),
    'minecraft:taiga_cold_hills': (MONSTERS, FARM + [mob('wolf', 8, 4, 4), mob('rabbit', 4, 2, 3)]),
    'minecraft:plains': (MONSTERS, FARM + [mob('horse', 5, 2, 6), mob('donkey', 1, 1, 3)]),
    'minecraft:hell': ([mob('ghast', 50, 4, 4), mob('zombified_piglin', 100, 4, 4), mob('magma_cube', 2, 4, 4),
                        mob('enderman', 1, 4, 4)], []),
    'minecraft:sky': ([mob('enderman', 10, 4, 4)], []),
}


# ------------------------------------------------------------------ biomes

# In 1.12 a biome with ReplaceToBiomeName was saved under the id of that vanilla biome, so the game took mobs and colours
# from it and never used SpawnMonsters and the colours in the file. A biome named like a vanilla one (Hell, Sky, Ocean) is
# that biome; there 1.12 ignored ReplaceToBiomeName, also an inherited one.
# 1.12 name -> (registry name, grass and foliage colour drawn by the 1.12 client)
SAVED_AS = {
    'Birch Forest': ('minecraft:birch_forest', 0x88BB66, 0x6BA940),
    'Hell': ('minecraft:hell', 0xBFB755, 0xAEA42A),
    'River': ('minecraft:river', 0x8EB971, 0x71A74D),
    'Mesa': ('minecraft:mesa', 0x90814D, 0x9E814D),
    'Jungle': ('minecraft:jungle', 0x59C93C, 0x30BB0B),
    'Ice Plains Spikes': ('minecraft:mutated_ice_flats', 0x80B497, 0x60A17B),
    'DesertHills': ('minecraft:desert_hills', 0xBFB755, 0xAEA42A),
    'Extreme Hills': ('minecraft:extreme_hills', 0x8AB689, 0x6DA36B),
    'Extreme Hills Edge': ('minecraft:smaller_extreme_hills', 0x8AB689, 0x6DA36B),
    'Desert': ('minecraft:desert', 0xBFB755, 0xAEA42A),
    'Cold Taiga Hills': ('minecraft:taiga_cold_hills', 0x80B497, 0x60A17B),
    'Beach': ('minecraft:beaches', 0x91BD59, 0x77AB2F),
    'Ocean': ('minecraft:ocean', 0x8EB971, 0x71A74D),
    'Sky': ('minecraft:sky', 0x8EB971, 0x71A74D),
    'Ice Mountains': ('minecraft:ice_mountains', 0x80B497, 0x60A17B),
    'Plains': ('minecraft:plains', 0x91BD59, 0x77AB2F),
    'Ice Plains': ('minecraft:ice_flats', 0x80B497, 0x60A17B),
}


# Consequence of the water in the End's world config (see WaterBlock in write_world): structures take Y 63 for the surface
# wherever the ground is lower. In SkyPlains it is at about Y 50, so its sandstone villages would hang in the air. To be
# removed together with that water once OTG accepts air there.
OFF_ON_06 = {('SkyPlains', 'VillageType')}


def write_biome(world, name, s, funcs):
    w = WORLDS[world]
    o = []
    put = lambda k, v: o.append(f'{k}: {v}')
    put('ConfigVersion', 3)
    put('BiomeType', w['type'])
    put('BiomeTags', s.get('BiomeDictId', ''))
    put('BiomeSize', s['BiomeSize'])
    put('BiomeRarity', s['BiomeRarity'])
    put('BiomeMapColor', '0x' + s['BiomeColor'][1:].upper())
    put('RiverBiome', s['RiverBiome'])
    # BiomeMode BeforeGroups placed isles and borders by BiomeSize and BiomeRarity, not by the *WhenIsle/*WhenBorder keys.
    for key, world_list in (('IsleInBiome', 'IsleBiomes'), ('BiomeIsBorder', 'BorderBiomes')):
        assert not s[key] or name in WORLD_CONFIG[world][world_list], 'in 1.12 only biomes on the world list were placed'
    put('IsleInBiomes', s['IsleInBiome'])
    put('BiomeSizeWhenIsle', s['BiomeSize'])
    put('BiomeRarityWhenIsle', s['BiomeRarity'])
    put('BorderInBiomes', s['BiomeIsBorder'])
    put('NotBorderNear', s['NotBorderNear'])
    put('BiomeSizeWhenBorder', s['BiomeSize'])

    put('BiomeHeight', s['BiomeHeight'])
    put('BiomeVolatility', s['BiomeVolatility'])
    put('SmoothRadius', s['SmoothRadius'])
    put('CustomHeightControlSmoothRadius', 0)
    put('PeakFactor', dec(float(s['MaxAverageHeight']) + 1))
    put('ValleyFactor', dec(float(s['MaxAverageDepth']) + 1))
    put('Volatility1', dec(legacy_volatility(s['Volatility1'])))
    put('Volatility2', dec(legacy_volatility(s['Volatility2'])))
    weight1, weight2 = (float(s['VolatilityWeight1']) - 0.5) * 24, (0.5 - float(s['VolatilityWeight2'])) * 24
    # 1.12 used Volatility1 where the selector noise is below weight 1. 26.4 clamps that noise to 0..1 first; with weight 1
    # at 0 and weight 2 below it Volatility1 would never be used, so weight 1 has to be a hair above 0.
    put('VolatilityWeight1', '0.000001' if weight1 == 0 and weight2 < 0 else dec(weight1))
    put('VolatilityWeight2', dec(weight2))
    put('DisableBiomeHeight', s['DisableBiomeHeight'])
    put('CustomHeightControl', s['CustomHeightControl'])

    for k in ('StoneBlock', 'SurfaceBlock', 'GroundBlock'):
        put(k, M.block(s[k]))
    # 1.12 put the ground block under liquids.
    put('UnderWaterSurfaceBlock', M.block(s['GroundBlock']))
    put('SurfaceAndGroundControl', s['SurfaceAndGroundControl'])
    put('ReplacedBlocks', replaced_blocks(name, s['ReplacedBlocks']))
    if s['UseWorldWaterLevel'] == 'true':
        # In 1.12 this took the world's liquid too: lava in the Nether, air in the End. 26.4 takes the level only.
        s = dict(s, UseWorldWaterLevel='false', **{k: WORLD_CONFIG[world][k] for k in
                                                   ('WaterLevelMax', 'WaterLevelMin', 'WaterBlock', 'IceBlock', 'CooledLavaBlock')})
    for k in ('UseWorldWaterLevel', 'WaterLevelMax', 'WaterLevelMin'):
        put(k, s[k])
    for k in ('WaterBlock', 'IceBlock', 'CooledLavaBlock'):
        put(k, M.block(s[k]))

    put('BiomeTemperature', s['BiomeTemperature'])
    put('BiomeWetness', s['BiomeWetness'])
    # SkyOre is a parent only and never placed.
    target, grass, foliage = SAVED_AS['Sky' if name == 'SkyOre' else name if name in SAVED_AS else s['ReplaceToBiomeName']]
    put('SkyColor', color(w['sky']))
    put('GrassColor', color(grass))
    put('FoliageColor', color(foliage))
    if world == 'world_nether':
        put('Music', 'minecraft:music.nether.nether_wastes')
        put('MusicMinDelay', 1200)
        put('MusicMaxDelay', 3600)

    for fn, a in funcs:
        if fn == 'CustomObject' and a == ['UseWorld']:
            continue    # placed nothing in any OTG 1.12
        o.append(resource(fn, a))

    for new, old in (('StrongholdsEnabled',) * 2, ('WoodlandMansionsEnabled', 'WoodLandMansionsEnabled'),
                     ('OceanMonumentsEnabled',) * 2, ('NetherFortressesEnabled',) * 2, ('VillageType',) * 2,
                     ('MineshaftType',) * 2, ('RareBuildingType',) * 2):
        put(new, 'disabled' if (name, new) in OFF_ON_06 else s[old])
    put('MineshaftProbability', dec(float(s['MineshaftRarity']) / 100))
    for k in ('BuriedTreasureEnabled', 'ShipWreckEnabled', 'ShipWreckBeachedEnabled', 'PillagerOutpostEnabled',
              'BastionRemnantEnabled', 'NetherFossilEnabled', 'EndCityEnabled'):
        put(k, 'false')
    put('RuinedPortalType', 'disabled')
    put('OceanRuinsType', 'disabled')

    monsters, creatures = VANILLA_MOBS[target]
    common = target not in ('minecraft:hell', 'minecraft:sky')
    put('SpawnMonsters', json.dumps(monsters))
    put('SpawnCreatures', json.dumps(creatures))
    put('SpawnWaterCreatures', json.dumps([mob('squid', 10, 4, 4)] if common else []))
    put('SpawnAmbientCreatures', json.dumps([mob('bat', 10, 8, 8)] if common else []))
    put('InheritMobsBiomeName', '')

    write(os.path.join(OUT, 'DimensionPresets', w['folder'], 'Biomes', name + '.bc'), o)


# ------------------------------------------------------------------ world config

def write_world(world, s, funcs):
    w = WORLDS[world]
    nether = w['type'] == 'NETHER'
    o = []
    put = lambda k, v: o.append(f'{k}: {v}')
    put('ConfigVersion', 3)
    put('SettingsMode', 'WriteDisable')
    put('DisplayName', w['folder'])
    put('Author', AUTHOR)
    put('Description', w['description'])
    put('MajorVersion', 0)
    put('MinorVersion', 1)
    put('RegistryName', w['registry'])
    put('SelectableInWorldCreation', 'false')
    put('WorldFog', color(w['fog']))

    assert s['BiomeMode'] == 'BeforeGroups'
    put('BiomeMode', 'Normal')
    put('GenerationDepth', s['GenerationDepth'])
    put('BiomeRarityScale', s['BiomeRarityScale'])
    put('OldGroupRarity', 'true')
    put('OldLandRarity', 'true')
    (_, group), = [f for f in funcs if f[0] == 'BiomeGroup']
    # BeforeGroups had no group size. A group is given to land only, so it has to come with the land.
    o.append(f'BiomeGroup({group[0]}, {s["LandSize"]}, 100, {", ".join(group[3:])})')
    put('IsleBiomes', s['IsleBiomes'])
    put('BorderBiomes', s['BorderBiomes'])
    for k in ('LandRarity', 'LandSize', 'LandFuzzy'):
        put(k, s[k])
    put('ForceLandAtSpawn', 'false')
    for k in ('', 'Warm', 'Lukewarm', 'Cold', 'Frozen'):
        put(f'Default{k}OceanBiome', w['ocean'])
    put('FrozenOcean', s['FrozenOcean'])
    for k in ('RiversEnabled', 'RandomRivers', 'RiverRarity', 'RiverSize'):
        put(k, s[k])

    put('WorldHeightScaleBits', s['WorldHeightScaleBits'])
    put('WorldHeightCapBits', s['WorldHeightCapBits'])
    put('FractureHorizontal', dec(legacy_volatility(s['FractureHorizontal'])))
    put('FractureVertical', dec(legacy_volatility(s['FractureVertical'])))
    # The column formula of 1.12.
    for k, v in (('ContinentalCurve', 'Legacy'), ('ContinentalScale', 0.2), ('ContinentalBias', -0.05),
                 ('BaseHeightFraction', 0.46875), ('BiomeHeightWeight', 0.125), ('ContinentalHeightWeight', 0.25),
                 ('FalloffSteepness', 6.0), ('NoiseAmplitude', 1.0)):
        put(k, v)

    put('BedrockBlock', M.block(s['BedrockobBlock']))
    for k in ('RemoveSurfaceStone', 'DisableBedrock', 'CeilingBedrock', 'FlatBedrock', 'WaterLevelMax', 'WaterLevelMin'):
        put(k, s[k])
    # OTG 0.6 hangs at the first vanilla structure when the world config has air for water ("Cannot set air"). The biomes
    # carry the air instead; the water here is never placed and only seen by structures looking for the surface.
    put('WaterBlock', 'minecraft:water' if s['WaterBlock'] == 'AIR' else M.block(s['WaterBlock']))
    for k in ('IceBlock', 'CooledLavaBlock'):
        put(k, M.block(s[k]))
    put('BetterSnowFall', s['BetterSnowFall'])
    put('DisableOreGen', 'false')

    for k in ('VillagesEnabled', 'MineshaftsEnabled', 'StrongholdsEnabled', 'RareBuildingsEnabled', 'OceanMonumentsEnabled',
              'NetherFortressesEnabled'):
        put(k, s[k])
    put('WoodlandsMansionsEnabled', s['WoodLandMansionsEnabled'])
    for k in ('BuriedTreasureEnabled', 'OceanRuinsEnabled', 'PillagerOutpostsEnabled', 'BastionRemnantsEnabled',
              'NetherFossilsEnabled', 'EndCitiesEnabled', 'RuinedPortalsEnabled', 'ShipwrecksEnabled'):
        put(k, 'false')
    put('VillageSpacing', s['VillageDistance'])
    put('VillageSeparation', 8)
    for p in ('DesertPyramid', 'Igloo', 'JungleTemple', 'SwampHut'):
        put(p + 'Spacing', s['MaximumDistanceBetweenRareBuildings'])
        put(p + 'Separation', int(s['MinimumDistanceBetweenRareBuildings']) - 1)
    put('CustomStructureType', 'BO3')
    put('UseOldBO3StructureRarity', 'true')
    put('MaximumCustomStructureRadius', s['MaximumCustomStructureRadius'])
    put('DecorationBoundsCheck', s['PopulationBoundsCheck'])

    put('UseModernCaves', 'false')
    put('CavesEnabled', 'true')
    put('RavinesEnabled', 'true')
    put('OreVeinsEnabled', 'false')
    # 1.12 v6 carved air down to the bedrock; ReplacedBlocks (AIR,LAVA,1,6) then filled the Nether's caves. 0 is below every cave.
    put('CarverLavaBlock', 'minecraft:lava')
    put('CarverLavaBlockHeight', 6 if nether else 0)
    for k in ('CaveRarity', 'CaveFrequency', 'CaveMinAltitude', 'CaveMaxAltitude', 'IndividualCaveRarity',
              'CaveSystemFrequency', 'CaveSystemPocketChance', 'CaveSystemPocketMinSize', 'CaveSystemPocketMaxSize'):
        put(k, s[k])
    put('EvenCaveDistribution', s['EvenCaveDistrubution'])
    for k in ('RavineRarity', 'RavineMinAltitude', 'RavineMaxAltitude', 'RavineMinLength', 'RavineMaxLength', 'RavineDepth'):
        put(k, s[k])

    # DimensionType NETHER and END would cut every altitude in the biome files at Y 127.
    put('DimensionType', 'OTG')
    put('MinY', 0)
    put('Height', 256)
    if nether:
        dim = dict(LogicalHeight=128, FixedTime=18000, HasSkylight='false', HasCeiling='true', UltraWarm='true',
                   Natural='false', CoordinateScale=8.0, CreateDragonFight='false', PiglinSafe='true', BedWorks='false',
                   RespawnAnchorWorks='true', HasRaids='false', InfiniBurn='minecraft:infiniburn_nether',
                   EffectsLocation='minecraft:the_nether', AmbientLight=0.1, MonsterSpawnLightLevel=15)
    else:
        # No sky light, as in 1.12: with it only endermen spawn on open ground, other monsters avoid light.
        dim = dict(LogicalHeight=256, FixedTime=6000, HasSkylight='false', HasCeiling='false', UltraWarm='false',
                   Natural='false', CoordinateScale=1.0, CreateDragonFight='true', PiglinSafe='false', BedWorks='false',
                   RespawnAnchorWorks='false', HasRaids='true', InfiniBurn='minecraft:infiniburn_end',
                   EffectsLocation='minecraft:the_end', AmbientLight=0.25, MonsterSpawnLightLevel=0)
    for k, v in dim.items():
        put(k, v)
    # The preset has no game rules of its own: Bukkit used those of the world.
    put('OverrideGameRules', 'false')
    write(os.path.join(OUT, 'DimensionPresets', w['folder'], 'DimensionPresetConfig.ini'), o)


# ------------------------------------------------------------------ objects

DOORS = {64, 71, 193, 194, 195, 196, 197}
DYES = ['black', 'red', 'green', 'brown', 'blue', 'purple', 'cyan', 'light_gray', 'gray', 'pink', 'lime', 'yellow',
        'light_blue', 'magenta', 'orange', 'white']
POTS = {('minecraft:brown_mushroom', 0): 'brown_mushroom', ('minecraft:red_mushroom', 0): 'red_mushroom',
        ('minecraft:tallgrass', 2): 'fern', ('minecraft:deadbush', 0): 'dead_bush', ('minecraft:sapling', 4): 'acacia_sapling'}
FACING = {2: 'north', 3: 'south', 4: 'west', 5: 'east'}
HEADS = {0: ('skeleton_skull', 'skeleton_wall_skull'), 5: ('dragon_head', 'dragon_wall_head')}


def read_nbt(path):
    b = gzip.decompress(open(path, 'rb').read())
    pos = [0]

    def u(f):
        v = struct.unpack_from('>' + f, b, pos[0])[0]
        pos[0] += struct.calcsize('>' + f)
        return v

    def text():
        n = u('H')
        pos[0] += n
        return b[pos[0] - n:pos[0]].decode('utf-8', 'replace')

    def value(t):
        if t in (1, 2, 3, 4, 5, 6):
            return u('bhiqfd'[t - 1])
        if t == 8:
            return text()
        if t == 9:
            e, n = u('b'), u('i')
            return [value(e) for _ in range(n)]
        if t == 10:
            d = {}
            while (k := u('b')):
                key = text()
                d[key] = value(k)
            return d
        raise ValueError(t)

    u('b')
    text()
    return value(10)


def block_state(obj, tok, nbt):
    """One object block: the 26.4 state and whether its tile entity file is still needed."""
    bid, meta = M.parse(tok)
    packed = bid << 4 if meta is None and obj in BARE_IS_ZERO else M.packed(tok)
    meta = packed & 15
    if bid == 140:
        return f'minecraft:potted_{POTS[(nbt["Item"], nbt["Data"])]}' if nbt else 'minecraft:flower_pot', False
    if bid == 144:
        floor, wall = HEADS[nbt.get('SkullType', 0) if nbt else 0]
        return (f'minecraft:{wall}[facing={FACING[meta]}]' if meta in FACING
                else f'minecraft:{floor}[rotation={nbt.get("Rot", 0) if nbt else 0}]'), False
    if bid == 177:
        return f'minecraft:{DYES[nbt["Base"]]}_wall_banner[facing={FACING[meta]}]', True
    assert M.FLAT[packed], (obj, tok)
    return M.FLAT[packed], True


def with_props(state, **new):
    n, _, p = state.rstrip(']').partition('[')
    props = dict(kv.split('=') for kv in p.split(',')) if p else {}
    props.update(new)
    return n + '[' + ','.join(f'{k}={props[k]}' for k in sorted(props)) + ']'


def props(packed):
    return dict(kv.split('=') for kv in M.FULL[packed].rstrip(']').partition('[')[2].split(','))


def join_doors(obj, blocks, states):
    """1.12 kept facing and open in the lower half of a door, hinge and powered in the upper one."""
    for (x, y, z), tok in blocks.items():
        bid, meta = M.parse(tok)
        if bid not in DOORS or (meta or 0) >= 8:
            continue
        above = blocks[(x, y + 1, z)]
        ub, um = M.parse(above)
        assert ub == bid and um >= 8, (obj, x, y, z)
        lo = props(bid << 4 if meta is None and obj in BARE_IS_ZERO else M.packed(tok))
        up = props(M.packed(above))
        p = dict(facing=lo['facing'], open=lo['open'], hinge=up['hinge'], powered=up['powered'])
        name = states[(x, y, z)].split('[')[0]
        states[(x, y, z)] = with_props(name, half='lower', **p)
        states[(x, y + 1, z)] = with_props(name, half='upper', **p)


KEEP = ['Author', 'Description', 'Version', 'SettingsMode', 'Tree', 'Frequency', 'Rarity', 'RotateRandomly', 'SpawnHeight',
        'SpawnHeightOffset', 'SpawnHeightVariance', 'MinHeight', 'MaxHeight', 'ExtrudeMode', 'ExtrudeThroughBlocks',
        'MaxBranchDepth', 'SourceBlocks', 'MaxPercentageOutsideSourceBlock', 'OutsideSourceBlock']


def write_object(world, path):
    root = os.path.join(SRC, world, 'WorldObjects')
    rel = os.path.relpath(path, root)
    obj = os.path.basename(path)[:-4]
    s, funcs = read_config(path)
    if 'SourceBlock' in s:
        s['SourceBlocks'] = s.pop('SourceBlock')
    s['SettingsMode'] = 'WriteDisable'
    for k in ('SourceBlocks', 'ExtrudeThroughBlocks'):
        if k in s:
            s[k] = sources(split_args(s[k]))
    s['MaxHeight'] = top(s['MaxHeight'])

    blocks, states, files = OrderedDict(), {}, {}
    checks, entities = [], []
    for fn, a in funcs:
        if fn == 'Block':
            pos = tuple(map(int, a[:3]))
            nbt = read_nbt(os.path.join(os.path.dirname(path), a[4])) if len(a) > 4 else None
            blocks[pos] = a[3]
            states[pos], keep = block_state(obj, a[3], nbt)
            files[pos] = a[4] if nbt and keep else None
        elif fn in ('BlockCheck', 'BlockCheckNot'):
            checks.append(f'{fn}({",".join(a[:3])},{sources(a[3:])})')
        elif fn == 'Entity':
            entities.append(f'Entity({",".join(a[:3])},minecraft:{a[3].lower()},{",".join(a[4:])})')
        else:
            raise SystemExit(f'{obj}: {fn}')
    join_doors(obj, blocks, states)

    o = [f'{k}: {s[k]}' for k in KEEP if k in s] + ['']
    for pos, st in ((p, states[p]) for p in blocks):
        o.append(f'Block({pos[0]},{pos[1]},{pos[2]},{st}{"," + files[pos] if files[pos] else ""})')
    o += checks + entities
    out = os.path.join(OUT, 'DimensionPresets', WORLDS[world]['folder'], 'Objects', rel)
    write(out, o)
    for f in filter(None, list(files.values()) + [e.rstrip(')').split(',')[-1] for e in entities if e.endswith('.txt)')]):
        to = os.path.join(os.path.dirname(out), f)
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.copyfile(os.path.join(NBT, world, os.path.dirname(rel), f), to)


# ------------------------------------------------------------------ main

def write(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines).rstrip('\n') + '\n')


WORLD_PRESET = '''Version: 1
MajorVersion: 0
MinorVersion: 1
DisplayName: "OTGConfigs World"
Description: "Vanilla overworld with the Nether and the End of totemo's OTGConfigs."
Overworld:
  NonOTGWorldType: "normal"
Nether:
  PresetFolderName: "OTGConfigs Nether"
End:
  PresetFolderName: "OTGConfigs The End"
Settings:
  GenerateStructures: true
  BonusChest: false
'''

WORLD_CONFIG = {}
for world in WORLDS:
    base = os.path.join(SRC, world)
    config = read_config(os.path.join(base, 'WorldConfig.ini'))
    WORLD_CONFIG[world] = config[0]
    write_world(world, *config)
    biomes = {f[:-3]: read_config(os.path.join(base, 'WorldBiomes', f)) for f in sorted(os.listdir(os.path.join(base, 'WorldBiomes')))}
    full = {n: inherit(biomes, n) for n in biomes}
    for n, (s, f) in full.items():
        write_biome(world, n, s, f)
    for d, _, names in sorted(os.walk(os.path.join(base, 'WorldObjects'))):
        for f in sorted(names):
            if f.endswith('.bo3'):
                write_object(world, os.path.join(d, f))
write(os.path.join(OUT, 'WorldPresets', 'OTGConfigs World.yaml'), [WORLD_PRESET])

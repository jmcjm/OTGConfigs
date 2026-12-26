"""OTG 1.12.2 v6 material names -> Minecraft 26.4.1 block states.

BukkitEngine.readMaterial of v6: the whole string as a 1.12 registry name (any case), else name and data split at the last
':', the name being a registry name or one of OTG's own (DefaultMaterial). So LAVA is still lava and SNOW the snow block;
only OTG 1.12.2 v9 changed that. Without data the block's default state is used. (id, data) goes through Minecraft's own
flattening table and data fixers: data/flat.tsv (id << 4 | data, 26.4.1 state, the same with every property).
"""
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')


def _rows(name):
    with open(os.path.join(DATA, name), encoding='utf-8') as f:
        return [line.rstrip('\n').split('\t') for line in f]


FLAT = {int(p): s for p, s, _ in _rows('flat.tsv')}
FULL = {int(p): full for p, _, full in _rows('flat.tsv')}
REGISTRY = {n.split(':', 1)[1].lower(): int(p) >> 4 for n, p in _rows('oldnames.tsv')}
OTG_NAMES = {n.lower(): int(i) for n, i in (' '.join(r).split() for r in _rows('defaultmaterial.tsv'))}

# Data of the 1.12 default state where it is not 0, for the blocks these presets name without data.
DEFAULT_META = {
    54: 2, 65: 2, 68: 2, 130: 2, 177: 2, 26: 2, 144: 2, 131: 2, 145: 2,   # facing north: chest, ladder, wall sign, ...
    77: 4, 143: 4, 69: 4,                                                # buttons and lever: facing north
    64: 3, 71: 3, 193: 3, 194: 3, 195: 3, 196: 3, 197: 3,                 # doors: lower half, facing north
    198: 1, 218: 3,                                                      # end rod up, observer south
    **{b: 3 for b in (53, 67, 108, 109, 114, 128, 134, 135, 136, 156, 163, 164, 180, 203)},   # stairs: facing north
}


def parse(token):
    """(block id, data or None)"""
    t = token.strip().lower().removeprefix('minecraft:')
    if t in REGISTRY:
        return REGISTRY[t], None
    name, _, data = t.rpartition(':') if ':' in t else (t, '', '')
    if name in REGISTRY:
        return REGISTRY[name], int(data)
    if name in OTG_NAMES:
        return OTG_NAMES[name], int(data) if data else None
    if name.isdigit():
        return int(name), int(data) if data else None
    raise ValueError('unknown 1.12 block: ' + token)


def packed(token):
    bid, meta = parse(token)
    return bid << 4 | (DEFAULT_META.get(bid, 0) if meta is None else meta)


def block(token):
    """A block that is placed: one 26.4.1 state."""
    return FLAT.get(packed(token)) or _missing(token)


def source(token):
    """An entry of a source or check list: every 26.4.1 block it matched. Without data it matched all data values."""
    bid, meta = parse(token)
    out = []
    for m in range(16) if meta is None else [meta]:
        s = FLAT.get(bid << 4 | m)
        n = s and s.split('[')[0]
        if n and n not in out and (n != 'minecraft:air' or bid == 0):
            out.append(n)
    return out or _missing(token)


def source_list(tokens):
    return list(dict.fromkeys(n for t in tokens for n in source(t)))


def _missing(token):
    raise ValueError('no 26.4.1 block for ' + token)

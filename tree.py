import random
from dataclasses import dataclass

POSITIONS = ((220,270),(167,220),(277,220),(220,340),(99,270),(167,146),(277,146),(343,270),(147,382),(289,378),(13,272),(122,86),(329,86),(441,270),(176,448),(266,448),(227,95),(99,340),(359,352),(227,12))
ORDINARY_EDGES = ((0,1),(0,2),(0,3),(1,4),(1,5),(2,6),(2,7),(3,8),(3,9),(4,10),(5,11),(6,12),(7,13),(8,14),(9,15),(16,19))
GATES = {16:(5,6), 17:(4,8), 18:(7,9)}
START = 1  # bit 0
MAX_LEVEL = 10
SKILLS = ('Vitality','Might','Arcane Edge','Plating','Warding','Quick Strikes', 'Piercing','Venom','Toxic Potency','Deep Venom','Life Siphon','Regeneration', 'Second Wind','Executioner','Momentum','Opening Barrier','Arcane Focus', 'Recovery','Fortification')

def prerequisite_masks():
    neighbors = [0] * len(POSITIONS)
    for a,b in ORDINARY_EDGES:
        neighbors[a] |= 1 << b
        neighbors[b] |= 1 << a
    for gate, parents in GATES.items():
        neighbors[gate] = sum(1 << p for p in parents)
        for p in parents:
            neighbors[p] |= 1 << gate
    return tuple(neighbors)

REQUIRED = prerequisite_masks()

def choices(owned):
    if owned.bit_count() >= MAX_LEVEL:
        return
    for node in range(1, len(POSITIONS)):
        if owned & (1 << node):
            continue
        met = owned & REQUIRED[node]
        unlocked = (met == REQUIRED[node]) if node in GATES else bool(met)
        if unlocked:
            yield node

def build_counts():
    layer = {START}
    counts = []
    for _ in range(MAX_LEVEL):
        counts.append(len(layer))
        layer = {mask | (1 << node) for mask in layer for node in choices(mask)}
    return counts

@dataclass(frozen=True)
class Layout:
    seed: int
    skills: tuple

def make_layout(seed):
    skills = list(SKILLS)
    random.Random(seed).shuffle(skills)
    return Layout(seed, ('Basic Training', *skills))

def experiment_layouts():
    seen = set()
    groups = {}
    for group, count, seed in [('development',30,0), ('final',100,1000000)]:
        layouts = []
        while len(layouts) < count:
            layout = make_layout(seed)
            seed += 1
            if layout.skills not in seen:
                seen.add(layout.skills)
                layouts.append(layout)
        groups[group] = layouts
    return groups
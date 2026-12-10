from dataclasses import dataclass
from time import perf_counter
from combat import ENEMIES, fight
from tree import MAX_LEVEL, START, choices

METHODS = {'greedy':1, 'beam2':2, 'beam4':4, 'beam8':8, 'exhaustive':None}

def owned_skills(layout, mask):
    return frozenset(skill for i,skill in enumerate(layout.skills) if mask & (1 << i))

@dataclass(frozen=True)
class Assessment:
    wins: int
    worst: float

def assess(fights):
    return Assessment(sum(f.won for f in fights), round(min(f.hp / f.max_hp if f.won else 0 for f in fights), 12))

@dataclass
class Result:
    score: int
    path: tuple
    last_set: int
    distinct_builds: int
    fights: int
    timeouts: int
    seconds: float

def search(layout, method, history=None):
    started = perf_counter()
    width = METHODS[method]
    candidates = {START: ()}
    seen = {}
    fights = timeouts = 0
    best_score = -1
    best_rank = None
    best_path = ()
    last_set = 0
    stage = 1
    while candidates:
        survivors = []
        for mask, path in candidates.items():
            if mask not in seen:
                seen[mask] = owned_skills(layout, mask)
            outcomes = [fight(seen[mask], enemy, stage) for enemy in ENEMIES]
            rating = assess(outcomes)
            fights += len(outcomes)
            timeouts += sum(f.timed_out for f in outcomes)
            if rating.wins == len(ENEMIES):
                survivors.append((-rating.worst, mask, path))
            else:
                score = (stage - 1) * len(ENEMIES) + rating.wins
                losses = [f.enemy_fraction for f in outcomes if not f.won]
                wins = [f.hp / f.max_hp for f in outcomes if f.won]
                enemy_avg = sum(losses) / len(losses)
                player_avg = sum(wins) / len(wins) if wins else 0
                rank = (score, -round(enemy_avg, 12), round(player_avg, 12), -mask)
                if best_rank is None or rank > best_rank:
                    best_rank = rank
                    best_score = score
                    best_path = path
                    last_set = stage
        survivors.sort()
        kept = survivors[:width]
        if history is not None:
            history.append({'set':stage, 'evaluated':len(candidates), 'survived':len(survivors), 'kept_masks':[m for _,m,_ in kept]})
        candidates = {}
        for _, mask, path in kept:
            if len(path) + 1 == MAX_LEVEL:
                candidates[mask] = path
                continue
            for node in choices(mask):
                child = mask | (1 << node)
                if child not in candidates:
                    candidates[child] = path + (node,)
        stage += 1
    return Result(best_score,best_path,last_set,len(seen),fights,timeouts,perf_counter()-started)
from dataclasses import dataclass
from functools import lru_cache

GROWTH = 1.10
ROUND_LIMIT = 500
EPS = 1e-9

@dataclass(frozen=True)
class Enemy:
    name: str
    health: float
    armour: float
    resistance: float
    magic: bool
    # One tuple per turn in the repeating pattern; one number per hit.
    pattern: tuple

ENEMIES = (Enemy('Armoured Guardian',60,4,0,False,((10,),)), Enemy('Flurry Striker',60,0,0,False,((6,6,6),)), Enemy('Arcane Caster',70,0,3,True,((8,),(8,),(16,))))

@lru_cache(maxsize=128)
def scale(set_number):
    return GROWTH ** (set_number - 1)

@dataclass(frozen=True)
class Fight:
    won: bool
    hp: float
    max_hp: float
    rounds: int
    timed_out: bool = False
    enemy_fraction: float = 0.0

def fight(skills, enemy, set_number=1, trace=None):
    factor = scale(set_number)
    enemy_max_hp = enemy.health * factor
    enemy_hp = enemy_max_hp
    max_hp = 130 if 'Vitality' in skills else 100
    hp = float(max_hp)
    barrier = 20 if 'Opening Barrier' in skills else 0
    second_wind = 'Second Wind' in skills
    poison = 0
    poison_cap = 10 if 'Deep Venom' in skills else 5
    poison_power = 2 if 'Toxic Potency' in skills else 1
    healing = 1.5 if 'Recovery' in skills else 1
    physical = 14 if 'Might' in skills else 10
    armour = enemy.armour * (0.5 if 'Piercing' in skills else 1)
    magic = 4 if 'Arcane Edge' in skills else 0
    magic *= 1.75 if 'Arcane Focus' in skills else 1
    magic = max(0, magic - enemy.resistance)
    defence = (3 if 'Warding' in skills else 0) if enemy.magic else (2 if 'Plating' in skills else 0)
    for turn in range(1, ROUND_LIMIT + 1):
        if 'Regeneration' in skills:
            hp = min(max_hp, hp + 5 * healing)
        momentum = min(turn - 1, 8) if 'Momentum' in skills else 0
        strength = max(0, physical + momentum - armour) + magic
        hits = (1, 0.75) if 'Quick Strikes' in skills and turn % 2 == 0 else (1,)
        for fraction in hits:
            damage = strength * fraction
            if 'Executioner' in skills and enemy_hp <= enemy.health * factor * 0.4 + EPS:
                damage *= 1.4
            dealt = min(enemy_hp, damage)
            enemy_hp -= dealt
            if 'Life Siphon' in skills:
                hp = min(max_hp, hp + dealt * 0.2 * healing)
            if enemy_hp <= EPS:
                break
            if 'Venom' in skills:
                poison = min(poison + 1, poison_cap)
        if enemy_hp > EPS:
            enemy_hp -= poison * poison_power
        if enemy_hp > EPS:
            for hit in enemy.pattern[(turn - 1) % len(enemy.pattern)]:
                damage = max(0, hit * factor - defence)
                if 'Fortification' in skills and hp <= 0.4 * max_hp + EPS:
                    damage *= 0.8
                absorbed = min(barrier, damage)
                barrier -= absorbed
                hp -= damage - absorbed
                if hp <= EPS:
                    break
            if second_wind and EPS < hp <= 0.3 * max_hp + EPS:
                hp = min(max_hp, hp + 25 * healing)
                second_wind = False
        if trace is not None:
            trace.append((turn,max(0,hp),max(0,enemy_hp),barrier,poison))
        if enemy_hp <= EPS or hp <= EPS:
            won = enemy_hp <= EPS
            return Fight(won, hp if hp > EPS else 0, max_hp, turn, enemy_fraction=0.0 if won else enemy_hp / enemy_max_hp)

    return Fight(False, hp, max_hp, ROUND_LIMIT, timed_out=True, enemy_fraction=enemy_hp / enemy_max_hp)
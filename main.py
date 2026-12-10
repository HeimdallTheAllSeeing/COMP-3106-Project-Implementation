import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
from statistics import mean
from xml.sax.saxutils import escape
from combat import ENEMIES, fight
from planners import METHODS, owned_skills, search
from tree import (GATES, ORDINARY_EDGES, POSITIONS, START, build_counts, choices, experiment_layouts, make_layout)
import secrets

skillDescriptions = {
    "Basic Training": "Start with 100 HP and 10 physical damage.",
    "Vitality": "Increase maximum HP by 30.",
    "Might": "Deal 4 additional physical damage per attack.",
    "Arcane Edge": "Deal 4 additional magic damage per attack.",
    "Plating": "Reduce incoming physical damage by 2 per hit.",
    "Warding": "Reduce incoming magic damage by 3 per hit.",
    "Quick Strikes": "Perform an additional attack at 75% damage every second turn.",
    "Piercing": "Ignore 50% of enemy armour.",
    "Venom": "Apply one poison stack per hit, dealing 1 damage per stack before each enemy action. Maximum 5 stacks.",
    "Toxic Potency": "Increase poison damage by 1 per stack.",
    "Deep Venom": "Increase the maximum number of poison stacks from 5 to 10.",
    "Life Siphon": "Recover 20% of direct damage dealt as HP, excluding overkill.",
    "Regeneration": "Recover 5 HP at the start of each turn.",
    "Second Wind": "Once per fight, recover 25 HP after surviving an enemy turn with 30% HP or less.",
    "Executioner": "Deal 40% more direct damage against enemies with 40% HP or less.",
    "Momentum": "Gain 1 physical damage per completed turn, up to 8 additional damage.",
    "Opening Barrier": "Begin each fight with a barrier that absorbs 20 damage.",
    "Arcane Focus": "Increase magic damage by 75% before enemy resistance.",
    "Recovery": "Increase all healing received by 50%.",
    "Fortification": "Reduce incoming attack damage by 20% while at 40% HP or less."
}

def tree_svg(layout=None):
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 490" width="480" role="img" aria-label="Numbered skill tree">']
    def edge(a,b,color):
        x,y = POSITIONS[a]
        u,v = POSITIONS[b]
        return f'<line x1="{x+12}" y1="{y+12}" x2="{u+12}" y2="{v+12}" stroke="{color}" stroke-width="3"/>'
    for a,b in ORDINARY_EDGES:
        lines.append(edge(a,b,'#556477'))
    for gate, parents in GATES.items():
        for p in parents:
            lines.append(edge(gate,p,'#2861b3'))
    for i,(x,y) in enumerate(POSITIONS):
        color = '#1e5ba1' if i in GATES else '#255b48' if i == 0 else '#37485c'
        lines.append(f'<g><title>{escape(layout.skills[i]) if layout else f"Node {i}"}</title><circle cx="{x+12}" cy="{y+12}" r="13" fill="{color}"/><text x="{x+12}" y="{y+17}" text-anchor="middle" font-family="sans-serif" font-size="14" fill="white">{i}</text></g>')
    return '\n'.join(lines + ['</svg>'])

def save_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

def directory(value):
    path = Path(value)
    path.mkdir(parents=True, exist_ok=True)
    return path

def replay(layout, result, detailed=False):
    mask = START
    rows, turns = [], []
    for stage in range(1,result.last_set+1):
        if 2 <= stage <= len(result.path) + 1:
            node = result.path[stage-2]
            if node not in choices(mask):
                raise RuntimeError('Illegal purchase in planner replay')
            mask |= 1 << node
            purchase = layout.skills[node]
        else:
            purchase = 'Basic Training' if stage == 1 else ''
        for enemy in ENEMIES:
            trace = [] if detailed else None
            outcome = fight(owned_skills(layout,mask),enemy,stage,trace)
            rows.append(dict(set=stage,purchase=purchase,mask=mask,enemy=enemy.name,enemyHp=trace[-1][2] if trace else None,**asdict(outcome)))
            for turn,hp,enemy_hp,barrier,poison in trace or ():
                turns.append(dict(set=stage,enemy=enemy.name,turn=turn,player_hp=hp, enemy_hp=enemy_hp,barrier=barrier,poison_stacks=poison))
        if stage < result.last_set and not all(r['won'] for r in rows[-3:]):
            raise RuntimeError('Planner advanced after a loss')
    if sum(r['won'] for r in rows) != result.score:
        raise RuntimeError('Planner replay score mismatch')
    return rows, turns

def demo_report(layout, runs):
    """Self-contained replay a reader can open directly from the extracted folder."""
    parts = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<title>Skill tree planner comparison</title>
<style>
body{font:16px/1.5 system-ui,sans-serif;color:#16283b;margin:2rem auto;padding:0 1rem;max-width:75rem}
h1,h2{line-height:1.15}table{border-collapse:collapse;margin:1rem 0}th,td{padding:.45rem .7rem;border:1px solid #b6c5d1;text-align:left}
th{background:#eaf2f7}.layout{display:flex;align-items:center;gap:2rem;flex-wrap:wrap}svg{max-width:100%;height:auto}ol{flex:1;min-width:300px;padding-left:2rem;font-size:15px;line-height:1.4;}li{margin-bottom:0.45rem;}li::marker{font-weight:bold;}li strong{color:#1e5ba1;}
details{margin:1rem 0}summary{cursor:pointer;font-weight:bold}
</style>''', f'<h1>Skill tree comparison &middot; Seed {layout.seed}</h1>',
             '<div class="layout">', tree_svg(layout), '<ol start="0">']
    for name in layout.skills:
        description = skillDescriptions.get(name, "")
        parts.append(f'<li><strong>{escape(name)}</strong>: 'f'{escape(description)}</li>')
    parts.append('</ol></div><p>Green is the starting node. Each blue node requires both neighbours joined to it by blue lines.</p>')
    parts.append('<h2>Planner results</h2><table><tr><th>Planner</th><th>Enemies defeated</th><th>Distinct builds</th><th>Fights evaluated</th></tr>')
    for method, result, _ in runs:
        parts.append(f'<tr><td>{method}</td><td>{result.score}</td><td>{result.distinct_builds}</td><td>{result.fights}</td></tr>')
    parts.append('</table><h2>Purchases on the best path found by each planner</h2><table><tr><th>Level</th>')
    parts.extend(f'<th>{m}</th>' for m,_,_ in runs)
    parts.append('</tr>')
    for level in range(2,max(len(r.path) for _,r,_ in runs)+2):
        parts.append(f'<tr><td>{level}</td>')
        for _,r,_ in runs:
            purchase = layout.skills[r.path[level-2]] if len(r.path)>=level-1 else '—'
            parts.append(f'<td>{escape(purchase)}</td>')
        parts.append('</tr>')
    parts.append('</table><h2>Fight replays</h2>')
    for method, _, rows in runs:
        parts.append(f'<details><summary>{method}</summary><table><tr><th>Set</th><th>Skill gained</th><th>Enemy</th><th>Outcome</th><th>Health left</th><th>Enemy HP</th><th>Rounds</th></tr>')
        for row in rows:
            outcome = 'Win' if row['won'] else 'Timeout' if row['timed_out'] else 'Loss'
            parts.append(f'<tr><td>{row["set"]}</td><td>{row["purchase"]}</td><td>{row["enemy"]}</td><td>{outcome}</td><td>{row["hp"]:.2f}</td><td>{row["enemyHp"]:.2f}</td><td>{row["rounds"]}</td></tr>')
        parts.append('</table></details>')
    return '\n'.join(parts + ['</html>'])

def demo(seed, output):
    treePath = Path(__file__).resolve().parent / 'tree.svg'
    if not treePath.exists():
        treePath.write_text(tree_svg(), encoding='utf-8')
    layout = make_layout(seed)
    print(f'Layout seed {seed} | node 0: Basic Training')
    print(f'{"Planner":12} {"Score":>5} {"Builds":>6} {"Fights":>7}   Purchase sequence (node IDs)')
    runs = []
    for method in METHODS:
        history = []
        result = search(layout,method,history)
        rows, turns = replay(layout,result,output is not None)
        print(f'{method:12} {result.score:5} {result.distinct_builds:6} {result.fights:7}   {list(result.path)}')
        if output is not None:
            runs.append((method,result,rows))
            save_csv(output/f'{method}_fights.csv',rows)
            save_csv(output/f'{method}_rounds.csv',turns)
            (output/f'{method}_search.json').write_text(json.dumps(history,indent=2),encoding='utf-8')
    print('   '.join(f'{i}={name}' for i,name in enumerate(layout.skills)))
    if output is not None:
        (output/'comparison.html').write_text(demo_report(layout,runs),encoding='utf-8')
        (output/'layout.json').write_text(json.dumps(asdict(layout),indent=2),encoding='utf-8')
        print(f'Replay files: {output.resolve()}')

def experiment(group, output):
    layouts = experiment_layouts()[group]
    rows = []
    for layout in layouts:
        results = {k:search(layout,k) for k in METHODS}
        optimal = results['exhaustive'].score
        for method,r in results.items():
            if r.score > optimal:
                raise RuntimeError('Score exceeds exhaustive optimum')
            replay(layout,r)
            rows.append(dict(seed=layout.seed,planner=method,score=r.score,optimal=optimal, gap=optimal-r.score,matched=int(r.score==optimal), distinct_builds=r.distinct_builds,fights=r.fights,timeouts=r.timeouts, seconds=round(r.seconds,6),last_set=r.last_set, purchases=' '.join(map(str,r.path))))
    summary = []
    for method in METHODS:
        data = [r for r in rows if r['planner']==method]
        summary.append(dict(planner=method,layouts=len(data),optimal_matches=sum(r['matched'] for r in data), mean_score=mean(r['score'] for r in data),mean_gap=mean(r['gap'] for r in data), mean_builds=mean(r['distinct_builds'] for r in data), mean_fights=mean(r['fights'] for r in data), timeouts=sum(r['timeouts'] for r in data)))
    save_csv(output/'results.csv',rows)
    save_csv(output/'summary.csv',summary)
    headers = list(summary[0].keys())
    table = [headers]
    for row in summary:
        values = []
        for header in headers:
            value = row[header]
            if isinstance(value, float):
                value = f"{value:.2f}"
            values.append(str(value))
        table.append(values)
    widths = [max(len(row[i]) for row in table) for i in range(len(headers))]
    lines = []
    for row in table:
        lines.append("   ".join(value.ljust(widths[i]) for i, value in enumerate(row)))
    (output/'summary.txt').write_text("\n".join(lines), encoding='utf-8')
    (output/'layouts.json').write_text(json.dumps([asdict(x) for x in layouts],indent=2),encoding='utf-8')
    print(f'{len(layouts)} {group} layouts | {output.resolve()}')
    print((output/'summary.txt').read_text(encoding='utf-8'))

def random_demo_seed():
    reserved = {
        layout.skills
        for group in experiment_layouts().values()
        for layout in group
    }
    while True:
        seed = secrets.randbits(63)
        if make_layout(seed).skills not in reserved:
            return seed

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='command')
    demo_parser = subs.add_parser('demo',help='compare all methods on one layout')
    selection = demo_parser.add_mutually_exclusive_group()
    selection.add_argument('--seed', type=int, default=1)
    selection.add_argument('--random', action='store_true')
    demo_parser.add_argument('--out',type=directory,help='save diagram, fight replays and search history')
    exp = subs.add_parser('experiment',help='run the paired layout comparison')
    exp.add_argument('--split',choices=['development','final'],default='development')
    exp.add_argument('--out',type=directory)
    subs.add_parser('tree',help='count legal builds at every level')
    args = parser.parse_args()
    if args.command=='experiment':
        experiment(args.split,args.out or directory('results/'+args.split))
    elif args.command=='tree':
        print('Legal builds by level (1 to 10):',build_counts())
    else:
        if getattr(args, 'random', False):
            seed = random_demo_seed()
        else:
            seed = getattr(args, 'seed', 1)
        demo(seed, getattr(args, 'out', None))

if __name__ == '__main__':
    main()
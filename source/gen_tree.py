import sys
sys.path.insert(0, r'f:\ForkCOC\Clashofclans-REKTBOT\source')
from vision.vision import Vision
from village.clangames import ClanGames

v = Vision()
cg = ClanGames(v)

cats = [
    ('defense', 'Destruction & Defense', []),
    ('resource', 'Loot & Resources', []),
    ('troop_spell', 'Troops & Spells', []),
    ('super', 'Super Troops', []),
    ('battle', 'Stars & Battles', []),
    ('other', 'Other Challenges', [])
]
cat_map = {c[0]: c[2] for c in cats}

for k in sorted(list(v.cg_templates.keys()) + list(v.cg_super_templates.keys())):
    norm = cg._normalize_cg_challenge_key(k)
    desc = cg._clean_template_name(k).replace('_', ' ').strip().title()
    
    if k.startswith('cgsuper_'):
        ckey = 'super'
    elif k.startswith('cgarmy_') or k.startswith('cgspell_'):
        ckey = 'troop_spell'
    elif any(x in k for x in ('destroyair', 'destroycannon', 'destroyarcher', 'destroymortar', 'destroytesla', 'destroywizard', 'destroyairsweeper', 'destroyxbow', 'destroyinferno', 'destroy_scattershot', 'wallsmasher', 'buildingsmasher', 'destroy_builderhut', 'destroyarmycamp', 'destroylab', 'destroyspell')):
        ckey = 'defense'
    elif any(x in k for x in ('gold', 'elixir', 'dark', 'grab', 'pump', 'vault', 'destroydarkstorage', 'destroydarkspell', 'destroyelixirstorage', 'destroygoldstorage', 'lootcc')):
        ckey = 'resource'
    elif any(x in k for x in ('star', 'hero', 'battle', 'win', 'lord', 'champion', 'speedy', 'winstreak')):
        ckey = 'battle'
    else:
        ckey = 'other'
        
    if not any(item[0] == norm for item in cat_map[ckey]):
        cat_map[ckey].append((norm, desc))

with open(r'f:\ForkCOC\Clashofclans-REKTBOT\source\cg_tree_gen.py', 'w', encoding='utf-8') as f:
    f.write('# Generated Clan Games challenge categories tree\n')
    f.write('CG_CHALLENGE_TREE = [\n')
    for ckey, clabel, items in cats:
        f.write(f'    ("{ckey}", "{clabel}", [\n')
        for norm, desc in items:
            f.write(f'        ("{norm}", "{desc}"),\n')
        f.write('    ]),\n')
    f.write(']\n')
print('Tree written successfully!')

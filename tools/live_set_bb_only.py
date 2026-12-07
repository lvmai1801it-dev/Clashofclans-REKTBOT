"""Toggle BB_ONLY in the profile config for live testing, with exact save/restore.

  python live_set_bb_only.py on  <PROFILE>   -> sets BB_ONLY true, remembers the old value
  python live_set_bb_only.py off <PROFILE>   -> restores the remembered value
  python live_set_bb_only.py show <PROFILE>  -> prints the effective value, changes nothing
"""
import json
import os
import sys

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from profiles.config_manager import ConfigManager, BASE_DIR

BACKUP = os.path.join(BASE_DIR, '.bb_only_backup.json')


def profile_path(profile):
    return os.path.join(BASE_DIR, profile, 'config.json')


def read_raw(profile):
    with open(profile_path(profile), encoding='utf-8-sig') as f:
        return json.load(f)


def write_raw(profile, data):
    with open(profile_path(profile), 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else 'show'
    profile = sys.argv[2] if len(sys.argv) > 2 else None
    if not profile:
        print('need a profile name')
        return 2

    cm = ConfigManager()
    if action == 'show':
        merged = cm.load(profile)
        print(f'{profile}: effective BB_ONLY = {merged.get("BB_ONLY")!r}')
        return 0

    if action == 'on':
        if not os.path.exists(BACKUP):
            with open(BACKUP, 'w', encoding='utf-8') as f:
                json.dump({'profile': profile, 'value': read_raw(profile).get('BB_ONLY', False)}, f)
            print('backup saved:', BACKUP)
        data = read_raw(profile)
        data['BB_ONLY'] = True
        write_raw(profile, data)
        print(f'{profile}: BB_ONLY set to True')
    elif action == 'off':
        if os.path.exists(BACKUP):
            with open(BACKUP, encoding='utf-8') as f:
                saved = json.load(f)
            data = read_raw(saved.get('profile', profile))
            data['BB_ONLY'] = saved.get('value', False)
            write_raw(saved.get('profile', profile), data)
            os.remove(BACKUP)
            print(f'{saved.get("profile", profile)}: BB_ONLY restored to {data["BB_ONLY"]!r}')
        else:
            print('no backup found; nothing to restore')
            return 1
    else:
        print('unknown action')
        return 2

    merged = cm.load(profile)
    print(f'{profile}: effective BB_ONLY now = {merged.get("BB_ONLY")!r}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

from attack.air_dragon import run_air_attack


def run_attack(adb, vision, active_config=None):
    return run_air_attack(vision, active_config, 'edragon')

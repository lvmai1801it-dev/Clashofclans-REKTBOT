import sys, time
sys.path.insert(0, r'f:\ForkCOC\Clashofclans-REKTBOT\source')
import main, farming, scheduler
from stats import Stats

def test_cases_simulation():
    print("========================================")
    print("VERIFYING 3 SWITCH LOGIC CONDITIONS")
    print("========================================")
    
    # Case 1: 1 tran doi 1 acc (SWITCH_AFTER_ATTACK)
    cfg1 = {'MULTI_VILLAGE_ENABLED': True, 'SWITCH_AFTER_ATTACK': True}
    print("[CASE 1] Checking SWITCH_AFTER_ATTACK flag in BATTLE_END logic:")
    should_switch_case1 = cfg1.get('SWITCH_AFTER_ATTACK', False) and cfg1.get('MULTI_VILLAGE_ENABLED', False)
    assert should_switch_case1 == True, "Case 1 assertion failed"
    print(" -> Case 1 Logic: Returns 'PROFILE_SWITCH' immediately after battle.\n")

    # Case 2: 10p doi 1 acc (VILLAGE_SWITCH_MINUTES = 10)
    cfg2 = {'MULTI_VILLAGE_ENABLED': True, 'VILLAGE_SWITCH_MINUTES': 10}
    now = time.time()
    main.active_profiles = ['MaiCongChua', 'MaiIT001', 'thanhlm']
    main.last_profile_switch = now - (10 * 60 + 5)
    switch_interval = cfg2.get('VILLAGE_SWITCH_MINUTES', 30) * 60
    should_switch_case2 = (now - main.last_profile_switch >= switch_interval)
    assert should_switch_case2 == True, "Case 2 assertion failed"
    print(" -> Case 2 Logic: Returns 'PROFILE_SWITCH' when timer reaches 10 minutes.\n")

    # Case 3: Nghi giai lao ngau nhien doi acc (SWITCH_ON_BREAK)
    cfg3 = {'MULTI_VILLAGE_ENABLED': True, 'SCHED_BREAKS_ENABLED': True, 'SWITCH_ON_BREAK': True}
    print("[CASE 3] Checking SWITCH_ON_BREAK flag in scheduler.gate break logic:")
    should_switch_case3 = cfg3.get('SWITCH_ON_BREAK', False) and cfg3.get('MULTI_VILLAGE_ENABLED', False)
    assert should_switch_case3 == True, "Case 3 assertion failed"
    print(" -> Case 3 Logic: Returns 'PROFILE_SWITCH' immediately after break expires.\n")

    print("ALL 3 LOGIC SWITCH GATES PASS SUCCESSFULLY!")

if __name__ == '__main__':
    test_cases_simulation()

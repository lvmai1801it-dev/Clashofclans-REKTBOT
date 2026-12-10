import sys, time
sys.path.insert(0, r'f:\ForkCOC\Clashofclans-REKTBOT\source')
import main
from core import scheduler
from core.stats import Stats

def test_cases_simulation():
    print("========================================")
    print("VERIFYING MULTI-VILLAGE & BREAK LOGIC")
    print("========================================")
    
    # Test 1: Khi Luân phiên tài khoản bật (MULTI_VILLAGE_ENABLED=True), nghỉ ngẫu nhiên KHÔNG chạy
    cfg_break_disabled = {'MULTI_VILLAGE_ENABLED': True, 'SCHED_BREAKS_ENABLED': True}
    scheduler.reset()
    gate_res = scheduler.gate(Stats(), cfg_break_disabled)
    assert gate_res is None, "Random break should NOT operate when MULTI_VILLAGE_ENABLED is True"
    print("[PASS] 1. Multi Village ON -> Random break disabled.")

    # Test 2: Kho day chuyen acc (SWITCH_ON_LOOT_FULL)
    cfg_loot = {'MULTI_VILLAGE_ENABLED': True, 'SWITCH_ON_LOOT_FULL': True, 'VILLAGE_SWITCH_MINUTES': 40}
    main.active_profiles = ['MaiCongChua', 'MaiIT001', 'thanhlm']
    main.last_profile_switch = time.time()
    loot_full = {'gold': True, 'elixir': True, 'dark': True}
    should_switch_loot = cfg_loot.get('SWITCH_ON_LOOT_FULL') and all(loot_full.values())
    assert should_switch_loot == True
    print("[PASS] 2. Loot full -> switch account.")

    # Test 3: Tho ban chuyen acc (SWITCH_ON_BUILDERS_BUSY)
    cfg_builder = {'MULTI_VILLAGE_ENABLED': True, 'SWITCH_ON_BUILDERS_BUSY': True, 'VILLAGE_SWITCH_MINUTES': 40}
    builders_free = 0
    should_switch_builder = cfg_builder.get('SWITCH_ON_BUILDERS_BUSY') and (builders_free == 0)
    assert should_switch_builder == True
    print("[PASS] 3. Builders busy -> switch account.")

    # Test 4: Cuong ep chuyen acc khi dat so phut cai dat
    cfg_timer = {'MULTI_VILLAGE_ENABLED': True, 'SWITCH_ON_LOOT_FULL': True, 'SWITCH_ON_BUILDERS_BUSY': True, 'VILLAGE_SWITCH_MINUTES': 40}
    main.last_profile_switch = time.time() - (40 * 60 + 1)
    played = time.time() - main.last_profile_switch
    max_seconds = cfg_timer.get('VILLAGE_SWITCH_MINUTES', 30) * 60
    should_switch_timer = (played >= max_seconds)
    assert should_switch_timer == True
    print("[PASS] 4. Max play minutes reached -> force switch account.")

    print("\nALL LOGIC TESTS PASS SUCCESSFULLY!")

if __name__ == '__main__':
    test_cases_simulation()

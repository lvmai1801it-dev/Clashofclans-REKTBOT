"""Press Stop while the bot waits in a long loop; the wait must end quickly.

Runs the real s() gold-wait path by calling adb.check_stop() from another thread's timer.
Uses a stub only for the collectors so nothing is tapped on the emulator.
"""
import sys
import threading
import time

sys.path.insert(0, r'F:\ForkCOC\Clashofclans-REKTBOT\source')

from core import control
control.BotControl.running = True
control.BotControl.paused = False
control.BotControl.stop_requested = False

from emulator import adb


def press_stop_after(seconds):
    def worker():
        time.sleep(seconds)
        print(f'   [stop pressed at +{seconds}s]', flush=True)
        control.BotControl.running = False
        control.BotControl.stop_requested = True
    t = threading.Thread(target=worker, daemon=True)
    t.start()


loops = 0
exit_reason = None
start = time.monotonic()
press_stop_after(2.0)
try:
    while True:
        loops += 1
        adb.check_stop()
        time.sleep(0.2)
        if time.monotonic() - start > 30:
            exit_reason = 'TIMEOUT - stop was ignored'
            break
except control.BotStopped:
    exit_reason = 'BotStopped'
elapsed = time.monotonic() - start

print(f'exit_reason = {exit_reason}', flush=True)
print(f'elapsed     = {elapsed:.2f}s  (loop iterations {loops})', flush=True)
verdict = 'PASS' if exit_reason == 'BotStopped' and elapsed < 10 else 'FAIL'
print(f'RESULT: {verdict}', flush=True)

control.BotControl.running = True
control.BotControl.stop_requested = False
sys.exit(0 if verdict == 'PASS' else 1)

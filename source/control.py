# Reconstructed from Pyarmor-decrypted bytecode (control, Python 3.10).
import threading
import time


class BotStopped(BaseException):
    """Raised from the bot thread's next screenshot/tap once Stop was pressed, so the bot unwinds in
    a second instead of finishing its attack (a BaseException: generic `except Exception` handlers
    must not swallow it). Replaces killing the thread, which can deadlock Python."""


class BotControl:
    running = True
    paused = False
    stop_requested = False
    enter_pressed = False
    continue_event = threading.Event()
    worker = None  # set to the Qt BotWorker by ui.bot_worker
    _session_changed = threading.Condition()
    # 'Another device is connecting' hold: the bot does nothing until this time (0 = no hold).
    hold_until = 0.0

    @classmethod
    def emit_config(A, cfg, profile=None):
        if A.worker:
            A.worker.config_changed.emit({'cfg': cfg, 'profile': profile})

    # ---- ownership API: module ngoài gửi yêu cầu điều khiển qua đây thay vì gán trực tiếp ----
    @classmethod
    def reset_session(A):
        """Start a fresh session only if Stop has not already been requested."""
        with A._session_changed:
            if A.stop_requested:
                return False
            A.paused = False
            A.hold_until = 0.0
            A.enter_pressed = False
            A.continue_event.clear()
            A.running = True
            return True

    @classmethod
    def finish_session(A):
        """Called only in BotWorker.run()'s finally, after the session has unwound."""
        with A._session_changed:
            A.end_session()
            A.paused = False
            A.hold_until = 0.0
            A.enter_pressed = False
            A.continue_event.clear()
            A.stop_requested = False

    @classmethod
    def end_session(A):
        """The bot thread ends its own session (end condition / startup failure): graceful unwind,
        no BotStopped raise (stop_requested stays False)."""
        A.running = False

    @classmethod
    def request_stop(A):
        """Latch Stop and wake the prompts and recovery wait."""
        with A._session_changed:
            A.stop_requested = True
            A.running = False
            A.paused = False
            A.continue_event.set()
            A._session_changed.notify_all()

    @classmethod
    def wait_for_stop(A, timeout):
        with A._session_changed:
            return A._session_changed.wait_for(lambda: A.stop_requested, timeout)

    @classmethod
    def set_hold(A, seconds):
        """Leave the village alone for `seconds` (device conflict / remote /backoff). <= 0 clears."""
        A.hold_until = time.time() + seconds if seconds > 0 else 0.0

    @classmethod
    def clear_hold(A):
        A.hold_until = 0.0

    @classmethod
    def attach_worker(A, worker):
        """Register the Qt BotWorker (GUI thread) so the bot can reach its signals."""
        A.worker = worker

    @staticmethod
    def wait_for_enter():
        BotControl.enter_pressed = False
        while not BotControl.enter_pressed and BotControl.running:
            time.sleep(0.1)

    @classmethod
    def wait_for_continue(A, title, message):
        msg = message
        ttl = title
        A.continue_event.clear()
        if A.worker and hasattr(A.worker, 'prompt_continue'):
            A.worker.prompt_continue.emit(ttl, msg)
        else:
            print(f'[{ttl}] {msg}')
            A.wait_for_enter()
            return
        while A.running and not A.continue_event.wait(0.1):
            pass

    @classmethod
    def continue_clicked(A):
        A.continue_event.set()

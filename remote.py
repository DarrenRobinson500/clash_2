# Talks to the clash_app Django site.
#   Stage 1: report() sends the bot's status.
#   Stage 2: poll_commands() claims actions queued on the site, and
#            run_next_command() runs them (from wait(), on the main thread).
#
# Config comes from remote.json in this folder (gitignored), e.g.
#     {"url": "https://clash-app.up.railway.app", "token": "<BOT_TOKEN>"}
# or from the CLASH_REMOTE_URL / CLASH_REMOTE_TOKEN environment variables.
# With neither set, every call here is a no-op.
#
# Network calls happen on background threads so a slow or unreachable server
# never stalls the bot. Anything that reads bot state, or
# runs an action, happens on the calling (main) thread. Failures are reported
# once and then retried after a back-off, rather than printing every minute.
import json
import os
import queue
import threading
import time
import traceback
import urllib.error
import urllib.request
from datetime import datetime

from utilities import BASE_DIR

CONFIG_FILE = os.path.join(BASE_DIR, 'remote.json')
REPORT_INTERVAL = 60      # seconds between routine status reports
COMMAND_INTERVAL = 15     # seconds between checks for queued commands
FAILURE_BACKOFF = 300     # after a failed call, wait this long before trying again
TIMEOUT = 10
RESULT_RETRIES = 3

_config = None
_last_report = 0.0
_last_poll = 0.0
_retry_after = 0.0
_failing = False
_report_lock = threading.Lock()
_poll_lock = threading.Lock()
_commands = queue.Queue()   # claimed commands waiting to run on the main thread
_running = False            # a command is running; actions can call wait() themselves,
                            # and that inner wait mustn't start another command


def _load_config():
    global _config
    if _config is not None:
        return _config
    url = os.environ.get('CLASH_REMOTE_URL')
    token = os.environ.get('CLASH_REMOTE_TOKEN')
    if not (url and token) and os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE) as f:
                data = json.load(f)
            url, token = data.get('url'), data.get('token')
        except (OSError, ValueError) as e:
            print(f"remote: couldn't read {CONFIG_FILE}: {e}")
    _config = (url.rstrip('/'), token) if url and token else False
    return _config


def _post(path, payload):
    """POST JSON to the site and return the parsed reply. Raises on failure.
    Called from background threads only."""
    url, token = _config
    request = urllib.request.Request(
        f"{url}{path}",
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {token}'},
        method='POST',
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read() or b'{}')


def _succeeded():
    global _failing
    if _failing:
        print("\nremote: connected again")
    _failing = False


def _failed(what, error):
    global _failing, _retry_after
    if not _failing:
        print(f"\nremote: {what} failed ({error}); retrying every {FAILURE_BACKOFF // 60} min")
    _failing = True
    _retry_after = time.time() + FAILURE_BACKOFF


def _available():
    return _load_config() and time.time() >= _retry_after


# ---- Stage 1: status ----

def _build_payload(activity):
    import actions
    import logic_account
    import logic_nav
    account = logic_account._current_account
    loc = logic_nav._current_loc
    action_list, accounts = actions.advertised()
    return {
        'sent': datetime.now().isoformat(timespec='seconds'),
        'account': account.name if account else None,
        'location': str(loc) if loc else None,
        'activity': activity,
        'status_lines': logic_account.status_lines(),
        'status': logic_account.status_rows(),
        'accounts': accounts,
        'actions': action_list,
    }


def _send_report(payload):
    try:
        reply = _post('/api/status/', payload)
        _store_settings(reply)
        _succeeded()
    except (urllib.error.URLError, OSError, ValueError) as e:
        _failed("report", e)
    finally:
        _report_lock.release()


def report(activity=None, force=False):
    """Send a status snapshot. Throttled to one per REPORT_INTERVAL unless force."""
    global _last_report
    if not _available():
        return
    if not force and time.time() - _last_report < REPORT_INTERVAL:
        return
    if not _report_lock.acquire(blocking=False):
        return  # previous report still sending
    try:
        payload = _build_payload(activity)
    except Exception as e:
        _report_lock.release()
        print(f"\nremote: couldn't build report: {e}")
        return
    _last_report = time.time()
    threading.Thread(target=_send_report, args=(payload,), daemon=True).start()


# ---- Settings (toggles on the site) ----
# They come back in every report reply, and fetch_settings() gets them on
# demand. If the site can't be reached, the last known values are kept.

_settings = {}


def _store_settings(reply):
    global _settings
    settings = reply.get('settings') if isinstance(reply, dict) else None
    if isinstance(settings, dict):
        _settings = settings


def fetch_settings():
    """Fetch the settings now (synchronously). Keeps the last known values on failure."""
    if not _available():
        return _settings
    try:
        _store_settings(_post('/api/settings/', {}))
        _succeeded()
    except (urllib.error.URLError, OSError, ValueError) as e:
        _failed("fetching settings", e)
    return _settings


def setting(key, default=None):
    """Last known value of a site setting (see fetch_settings)."""
    return _settings.get(key, default)


# ---- Stage 2: commands ----

def _claim():
    try:
        command = _post('/api/commands/claim/', {}).get('command')
        _succeeded()
        if command:
            _commands.put(command)
    except (urllib.error.URLError, OSError, ValueError) as e:
        _failed("checking for commands", e)
    finally:
        _poll_lock.release()


def poll_commands():
    """Start a background check for a queued command. Throttled; claims at most
    one at a time, and not while a claimed one is still waiting to run."""
    global _last_poll
    if _running or not _available() or not _commands.empty():
        return
    if time.time() - _last_poll < COMMAND_INTERVAL:
        return
    if not _poll_lock.acquire(blocking=False):
        return
    _last_poll = time.time()
    threading.Thread(target=_claim, daemon=True).start()


def _send_result(command_id, ok, message):
    for attempt in range(RESULT_RETRIES):
        try:
            _post(f'/api/commands/{command_id}/result/', {'ok': ok, 'message': message})
            return
        except urllib.error.HTTPError as e:
            if e.code == 409:  # already finished/expired on the site; nothing to fix
                return
            error = e
        except (urllib.error.URLError, OSError, ValueError) as e:
            error = e
        time.sleep(10 * (attempt + 1))
    print(f"\nremote: couldn't report result of command {command_id} ({error})")


class busy:
    """`with remote.busy():` around any action, so a wait() inside that
    action doesn't start a website command mid-way."""
    def __enter__(self):
        global _running
        self._was_running = _running
        _running = True

    def __exit__(self, *exc):
        global _running
        _running = self._was_running


def run_next_command():
    """Run one claimed command, if any, on the calling (main) thread.
    Returns True if a command was run."""
    if _running:
        return False
    try:
        command = _commands.get_nowait()
    except queue.Empty:
        return False
    _run(command)
    return True


def checkpoint():
    """Call between jobs. Acts on a Wait pressed on the site while the bot was
    busy: claims only Wait commands (anything else still waits for the next
    idle wait), then waits for the requested time. During that wait, further
    Waits extend it and other commands run as in any idle wait."""
    from utilities import take_extra_wait, wait
    if _running or not _available():
        return
    try:
        # Synchronous (unlike poll_commands): the bot is between jobs, and has
        # to know now whether to pause before starting the next one.
        command = _post('/api/commands/claim/', {'only': ['wait']}).get('command')
        _succeeded()
    except (urllib.error.URLError, OSError, ValueError) as e:
        _failed("checking for commands", e)
        return
    if command:
        _run(command)
    extra = take_extra_wait()
    if extra:
        print(f"\nWait requested on the website: waiting {extra} minutes")
        report(activity=f"Waiting {extra} minutes (requested)", force=True)
        wait(extra, commands=True)


def _run(command):
    import actions
    command_id = command.get('id')
    try:
        fn, label = actions.resolve(command.get('action'), command.get('account'))
    except ValueError as e:
        print(f"\nremote: rejected command {command_id}: {e}")
        threading.Thread(target=_send_result, args=(command_id, False, str(e)), daemon=True).start()
        return

    print(f"\nRemote command: {label}")
    try:
        with busy():
            result = fn()
        ok, message = True, str(result) if isinstance(result, str) else "Done"
    except Exception as e:
        traceback.print_exc()
        ok, message = False, f"{type(e).__name__}: {e}"
    threading.Thread(target=_send_result, args=(command_id, ok, message), daemon=True).start()
    report(activity=f"{'Done' if ok else 'Failed'}: {label}", force=True)

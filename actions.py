# The actions the clash_app website may ask the bot to run.
#
# This list is the security boundary for remote control: the site can only
# name an action id from here (plus an account name for per-account actions),
# never a method or code. The bot sends this list in every status report and
# the site builds its buttons from it, so adding an entry here is all it takes
# to get a new button on the site.
#
# Each entry: id -> (label, short button text, group, per_account, function).
# Per-account functions take the Account; global ones take nothing.


def _read_all():
    from logic_account import Accounts
    for account in Accounts:
        account.read_status()


def _detect_location():
    from logic_nav import detect_loc
    loc = detect_loc()
    return f"Location: {loc}" if loc else "No location matched the screen"


WAIT_MINUTES = 10


def _wait():
    # Doesn't wait here (it'd run inside remote.busy(), where a second Wait
    # couldn't extend it): it adds to the bot's pending wait instead. A running
    # idle wait() picks that up at once; otherwise remote.checkpoint() waits it
    # out when the current job finishes.
    from utilities import add_wait
    add_wait(WAIT_MINUTES)
    return f"Waiting {WAIT_MINUTES} more minutes"


def _war_prep():
    from account import war_prep
    war_prep()


ACTIONS = {
    # Per-account
    'switch':          ("Switch to",       "Switch",  "Switch",  True, lambda a: a.switch()),
    'read_status':     ("Read status",     "Read",    "Status",  True, lambda a: a.read_status()),
    'attack':          ("Home attack",     "Home",    "Attack",  True, lambda a: a.attack()),
    'attack_builder':  ("Builder attack",  "Builder", "Attack",  True, lambda a: a.attack_builder_5()),
    'build':           ("Home build",      "Home",    "Build",   True, lambda a: a.build()),
    'build_builder':   ("Builder build",   "Builder", "Build",   True, lambda a: a.build_b()),
    # Global
    'read_all':        ("Read status (all)", None,    None,      False, _read_all),
    'detect_location': ("Detect location",   None,    None,      False, _detect_location),
    'war_prep':        ("War",               None,    None,      False, _war_prep),
    # Shown by the site as its own button in the Bot box, not with the others
    'wait':            (f"Wait {WAIT_MINUTES} min", "Wait", "Bot", False, _wait),
}


def advertised():
    """The list sent to the site: what can be run, and on which accounts."""
    from logic_account import Accounts
    actions = [
        {'id': action_id, 'label': label, 'short': short, 'group': group, 'per_account': per_account}
        for action_id, (label, short, group, per_account, _) in ACTIONS.items()
    ]
    return actions, [account.name for account in Accounts]


def resolve(action_id, account_name):
    """(function, label) for a command from the site, or raise ValueError.

    Checked here again even though the site validates too: the bot only ever
    runs what's in ACTIONS, whatever the site sends.
    """
    if action_id not in ACTIONS:
        raise ValueError(f"unknown action {action_id!r}")
    label, _, _, per_account, fn = ACTIONS[action_id]
    if not per_account:
        return fn, label
    from logic_account import Accounts
    account = next((a for a in Accounts if a.name == account_name), None)
    if account is None:
        raise ValueError(f"unknown account {account_name!r}")
    return (lambda: fn(account)), f"{label} ({account.name})"

from troop import *
from logic_read import *
from logic_build import *
from utilities import *
from warning import *

Accounts = []
_current_account = None

# Persists which account was last known active across separate process runs
# (e.g. main.py is a fresh one-shot script each time), so a new process
# doesn't have to pay for a go(home) trip just to re-detect it via
# identifier_icon every single run. Verified on load with a single
# identifier_icon.find() in case the account was switched outside of this
# script; if that misses, get_current_account() does the full detection.
CURRENT_ACCOUNT_FILE = os.path.join(BASE_DIR, 'current_account.json')


def pct(value, maximum):
    return f"{value / maximum:.0%}" if value is not None and maximum else ""

def bases_by_next_build():
    bases = [(account, x) for account in Accounts for x in [0, 1]]
    bases.sort(key=lambda b: b[0].next_build_time[b[1]] or datetime.min)
    return bases

def status_lines():
    # Same lines status_by_next_build prints, without printing or writing the file.
    # A base whose data hasn't been read yet can't format, so it shows a placeholder.
    lines = []
    for account, x in bases_by_next_build():
        try:
            lines.append(account.status_line(x))
        except Exception:
            lines.append(f"{account.name + '_' + str(x + 1):<10} | not read yet")
    return lines

def _iso(when):
    # Local time with its UTC offset, so the browser can show "in 2h 5m" itself
    return when.astimezone().isoformat(timespec='seconds') if when else None

def status_rows():
    # The same data as status_lines, as fields rather than formatted text, for
    # the website's status table. Times are ISO strings (None = unknown); the
    # resource figures are fractions of capacity (None = not read yet).
    rows = []
    for account, x in bases_by_next_build():
        row = {'account': account.name, 'base': x + 1,
               'build': _iso(account.next_build_time[x]),
               'research': _iso(account.next_research_time[x]),
               'gold': None, 'elixir': None, 'dark': None, 'overall': None, 'next': None,
               'war_attack_needed': bool(getattr(account, 'war_attack_needed', False))}
        try:
            row['next'] = (account.get_build_string(x) or '').strip() or None
            if account.gold_max[x]:
                row.update(gold=account.gold_pc(x), elixir=account.elixir_pc(x),
                           overall=account.resource_pc(x))
                if x == 0: row['dark'] = account.dark_pc(x)  # builder base has no dark elixir
        except Exception:
            pass  # not read yet: leave as None
        rows.append(row)
    return rows

def status_by_next_build(resource_limit = 0.9):
    bases = bases_by_next_build()
    first_low = (None, None)
    text_for_file = f"{datetime.now().strftime('%b %d, %I:%M%p')}\n\n"
    for account, x in bases:
        text = account.status_line(x)
        text_for_file += text + "\n"
        print(text)
        resource_pc = account.resource_pc(x)
        if first_low[0] is None and resource_pc < resource_limit:
            first_low = (account, x + 1)
    text_for_file += "\n"
    for warning in warnings:
        text_for_file += warning.text + "\n"
    write_to_file(text_for_file)
    import remote
    remote.report(activity="Status check", force=True)
    return first_low

def minutes_to_next_build():
    """Minutes until the earliest builder finishes, across every account and
    base. Unknown times (None — couldn't be read) are ignored; "Ready" is
    stored as now, so it counts as 0. Returns None if no time is known."""
    times = [account.next_build_time[x] for account in Accounts for x in [0, 1]]
    times = [t for t in times if t is not None]
    if not times:
        return None
    now = datetime.now()
    soonest = min(times)
    return max(0, int((soonest - now).total_seconds() // 60))

def _load_persisted_account():
    if not os.path.exists(CURRENT_ACCOUNT_FILE):
        return None
    with open(CURRENT_ACCOUNT_FILE) as f:
        name = json.load(f).get('name')
    return next((a for a in Accounts if a.name == name), None)

def _save_persisted_account(account):
    with open(CURRENT_ACCOUNT_FILE, 'w') as f:
        json.dump({'name': account.name}, f)

def get_goblins():
    go(saved_recipe)
    time.sleep(0.3)
    use.click()
    if army_okay.find():
        army_okay.click()
    if army_okay.find():
        army_okay.click()

    go(attack_2)
    if activate.find():
        activate.click()
        time.sleep(0.3)
        boost_elixir.click()

def get_army(number):
    go(saved_recipe)
    time.sleep(0.3)
    if number == 1:
        click_at(1029, 217)
    else:
        click_at(1029, 425)

    if army_okay.find():
        army_okay.click()
    if army_okay.find():
        army_okay.click()

    time.sleep(0.3)
    request_donation.click()
    time.sleep(0.3)
    if donation_send.find(): donation_send.click()

    # go(home)



class Account:
    def __init__(self, name, identifier_icon, switch_icon, army=None, army_builder=None, resources=None, resources_max=None, build_type=0, attack_limit=0):
        self.name = name
        self.identifier_icon = identifier_icon
        self.switch_icon = switch_icon
        self.army = army
        self.army_builder = army_builder
        self.resources = resources if resources is not None else [0, 0, 0]
        self.resources_max = resources_max if resources_max is not None else [0, 0, 0]
        self.gold = [None, None]
        self.gold_max = [None, None]
        self.elixir = [None, None]
        self.elixir_max = [None, None]
        self.dark = [None, None]
        self.dark_max = [None, None]
        self.next_build_time = [None, None]
        self.next_research_time = [None, None]
        self.build_type = build_type
        self.walls = False
        self.donator = None
        self.attack_limit = attack_limit
        self.active_challenge = None
        self.deploy_click_count = 1
        self.build_list_orig = []
        self.build_list = []
        self.build_b_list_orig = []
        self.build_b_list = []
        self.build_string = []
        self.war_attack_needed = False
        Accounts.append(self)

    def __str__(self):
        return self.name

    def get_build_string(self, x):
        build_item = ""
        if x == 0: b_list = self.build_list
        elif x == 1: b_list = self.build_b_list
        else: return
        if b_list:
            build_item = f" {b_list[0]}"
        return build_item

    def read_resources(self, base_no):
        # self.switch()  # no-ops if self is already the active account
        time.sleep(0.3)
        if base_no == 0: go(home)
        if base_no == 1: go(home_1)
        time.sleep(0.5)
        self.gold[base_no] = to_int(Read("gold", template_dir="resources", anchor=anchor, region=(1020, 40, 120, 25), confidence=0.75, fixed_region=True, black_and_white=True)(), 0)
        self.elixir[base_no] = to_int(Read("elixir", template_dir="resources", anchor=anchor, region=(1020, 80, 120, 25), confidence=0.75, fixed_region=True, black_and_white=True)(), 0)
        if base_no == 0:
            self.dark[base_no] = to_int(Read("dark", template_dir="resources", anchor=anchor, region=(1020, 120, 120, 25), confidence=0.75, fixed_region=True, black_and_white=True, white_threshold=110)(), 0)
        # print("Read resources:", self.gold[base_no], self.elixir[base_no], self.dark[base_no])

    def sufficient_resources(self, base):
        self.read_resources(base)
        try:
            result = self.resource_pc(base) > 0.85
            if result:
                print(f"Sufficient resources ({self.resource_string(base)})")
            return result
        except:
            return False

    def gold_pc(self, x):
        if self.gold_max[x] != 0:
            return self.gold[x] / self.gold_max[x]
        return 0

    def elixir_pc(self, x):
        if self.elixir_max[x] != 0:
            return self.elixir[x] / self.elixir_max[x]
        return 0

    def dark_pc(self, x):
        if self.dark[x] and self.dark_max[x] != 0:
            return self.dark[x] / self.dark_max[x]
        return 0

    def resource_pc(self, x):
        count = 3
        if x == 1: count = 2
        return (min(self.gold_pc(x),1) + min(self.elixir_pc(x),1) + min(self.dark_pc(x),1)) / count

    def resource_string(self, x):
        return f"{self.gold_pc(x):>4.0%} {self.elixir_pc(x):>4.0%} {self.dark_pc(x):>4.0%} {self.resource_pc(x):>4.0%} "

    def resource_string_2(self, x):
        return f"{self.dark[x]:,}"

    def status_line(self, x):
        build_time = time_display(self.next_build_time[x])
        research_time = time_display(self.next_research_time[x])
        return f"{self.name + '_' + str(x + 1):<8} | {build_time:<12} | {research_time:<12} | {self.resource_string(x)}|{self.get_build_string(x)}"

    def status(self):
        for x in [0,1]:
            print(self.status_line(x))

    def read_status(self):
        # The read-only part of status_cycle for one account: build/research
        # times and resources for both bases. No building, no resource collection.
        self.switch()
        for base_no in [0, 1]:
            build_time, research_time = read_time_2(base_no)
            self.next_build_time[base_no] = builder_time(build_time)
            self.next_research_time[base_no] = builder_time(research_time)
            self.read_resources(base_no)
        self.status()

    def set_war_attack_needed(self):
        go(home)
        if attack_needed.find():
            self.war_attack_needed = True
        else:
            self.war_attack_needed = False

    def war_prep(self):
        self.switch()
        get_army(2)

    def switch(self):
        global _current_account
        if get_current_account() is self:
            return
        while True:
            go(switch_panel)
            self.switch_icon.click()
            if self.identifier_icon.wait(duration=20):
                break
            # A popup may be hiding the icon — clear it and retry straight away
            # before falling back to the long wait.
            clicked = check_autos()
            if clicked:
                print(f"switch: {self.name}'s identifier icon never appeared — cleared {clicked}, retrying")
                continue
            print(f"switch: {self.name}'s identifier icon never appeared — waiting 15m and retrying")
            time.sleep(15 * 60)
            check_autos()
        _current_account = self
        _save_persisted_account(self)

    def set_build_list(self, build_list):
        self.build_list_orig = build_list
        self.build_list = build_list.copy()

    def set_build_b_list(self, build_list):
        self.build_b_list_orig = build_list
        self.build_b_list = build_list.copy()

    def build(self): return self.build_base(0)
    def build_b(self): return self.build_base(1)
    def build_base(self, base_no):
        if base_no == 0:
            # self.build_walls()
            list_to_use = self.build_list
            base = home
        elif base_no == 1:
            list_to_use = self.build_b_list
            base = home_1
        else:
            return

        self.switch()
        go(base)
        can_build = can_build_2(base)[0]
        if not can_build:
            return
        # print("List to use:", list_to_use, base)
        if not list_to_use: return
        build_item = list_to_use[0]
        print("Build:", build_item)

        if click_building(build_item, base_no):
            confirm(build_item)
        else:
            print("Build: couldn't find:", build_item)
        list_to_use.pop(0)
        if not list_to_use:
            list_to_use.extend(self.build_list_orig if base_no == 0 else self.build_b_list_orig)
        return True

    def build_walls(self):
        if not self.walls: return
        go(home)
        gold_function = Read("gold", template_dir="resources", anchor=anchor, region=(1020, 40, 120, 25), confidence=0.75, fixed_region=True, black_and_white=True)
        elixir_function = Read("elixir", template_dir="resources", anchor=anchor, region=(1020, 80, 120, 25), confidence=0.75, fixed_region=True, black_and_white=True)
        limit = 5000000
        for function, wall_type in [(gold_function, "wall_g"), (elixir_function, "wall_e")]:
            while to_int(function()) > limit:
                print("Build wall:", wall_type)
                if click_building(wall_type, 1):
                    confirm(wall_type)
                else:
                    print("Build: couldn't find:", wall_type)
                time.sleep(0.5)
                build_panel_close.click()
                time.sleep(0.5)

    def start_challenge(self):
        self.switch()
        import logic_challenge
        return logic_challenge.start_challenge()

    def run_challenge(self):
        self.switch()
        if not self.active_challenge:
            self.start_challenge()
        if not self.active_challenge:
            print("Couldn't start a challenge")
            return
        result = self.active_challenge.run(self)
        self.active_challenge = None
        return result

    def collect_resources(self):
        self.switch()  # no-ops if self is already the active account
        go(home)
        move(0, 300)
        gold_icon.click()
        elixir_icon.click()
        dark_elixir_icon.click()
        self.read_resources(0)
        move(-300, 0)
        move(300, -300)

    def attack(self, task=None, count=10):
        self.switch()
        # self.read_resources(1)
        if self.sufficient_resources(0): return
        # print(f"Attack (start): {self.resource_string(0)}")
        if self.start_attack():
            import remote
            for x in range(count):
                remote.report(activity=f"Attacking (home) {x + 1}/{count}", force=True)
                self.attack_single()
                # print(f"Goblin run: {x + 1} ({time.time() - start_time:.0f}s): {self.gold[0]:,}")
                if self.sufficient_resources(0):
                    print(f"Goblin run ({self}): Sufficient resources ({self.resource_string(0)})")
                    return
                print(f"Attack: {x + 1} {self.resource_string(0)}")
                start_time = time.time()

    def attack_single(self):
        go(attack_3)
        time.sleep(0.5)
        resource_limit = 500000
        read_enemy_gold = Read("enemy_gold", template_dir="resources", anchor=anchor, region=(16, 92, 120, 25), confidence=0.72, fixed_region=True, black_and_white=True)
        resource = read_enemy_gold(as_int=True)
        # print("Resource:", resource)
        # None = unreadable — skip it, but after 5 unreadable bases give up
        # on reading and attack whatever base is currently showing.
        max_unreadable = 5
        unreadable = 1 if resource is None else 0
        while resource is None or resource < resource_limit:
            if unreadable >= max_unreadable:
                print(f"Attack: couldn't read gold on {unreadable} bases, attacking current base")
                break
            attack_next.click()
            time.sleep(0.5)
            attack_next.wait()
            resource = read_enemy_gold(as_int=True)
            if resource is None:
                unreadable += 1
            # print("Resource:", resource, resource_limit)
            resource_limit -= 50000
        for troop in [bomber, super_goblin, super_pekka]:
            troop.click()
            lines = [
                [(64, 352), (471, 49)],
                [(636, 44), (1048, 340)],
                [(1048, 340), (735, 582)],
                [(386, 587), (64, 352)]
            ]
            for a, b in lines:
                line_click(a, b, 90)

        time.sleep(3)
        prev_resource = resource
        resource = read_enemy_gold(as_int=True)
        # print("Post Launch Resource:", resource)
        # None = unreadable — treat it as not worth attacking and skip.
        while resource != prev_resource:
            time.sleep(2)
            prev_resource = resource
            resource = read_enemy_gold(as_int=True)
            # print("Post Launch Resource:", resource, prev_resource)
        # print("Waited long enough:", resource, prev_resource)

        time.sleep(3)
        self.finish_attack()

    def start_attack(self):
        print("Start Attack")
        go(home)
        zoom(-20)
        go(attack_2)
        if not super_goblin.army_image.find():
            print("Getting super goblin")
            get_goblins()
        return True

    def finish_attack(self):
        back_home = False
        while not back_home:
            for x in [surrender, attack_end_battle, surrender_okay, return_home, pancakes, continue_image]:
                if x.find():
                    x.click()
                    time.sleep(0.2)
            if home.find():
                back_home = True
            else:
                check_autos()

    def attack_builder_5(self):
        self.switch()
        print(f"Builder attack: 0 ({self.resource_string(1)})")
        import remote
        for x in range(10):
            if self.sufficient_resources(1): return
            print(f"Builder attack: {x + 1} ({self.resource_string(1)})")
            remote.report(activity=f"Attacking (builder) {x + 1}/10", force=True)
            self.attack_builder()
        self.collect_builder_elixir()

    def attack_builder(self):
        go(attack_b_2)
        self.attack_builder_deploy()

        # Wait
        next_base = False
        while not next_base:
            for x in [machine_activate, chopper_activate, one_times]:
                if x.find(): x.click()
            if reload_image.find():
                wait(5)
                reload_image.click()
                return
            if attack_b_finish_2.find():
                go(home_1)
                return
            if home_1.find():
                return
            if battle_begins_in.find():
                next_base = True
            time.sleep(0.5)

        self.attack_builder_deploy(base=2)

        # Wait
        finished = False
        while not finished:
            for x in [machine_activate, chopper_activate, one_times]:
                if x.find(): x.click()
            if reload_image.find():
                wait(5)
                reload_image.click()
                return
            if attack_b_finish_2.find():
                go(home_1)
                return
            if home_1.find():
                return
            time.sleep(0.5)

    def attack_builder_deploy(self, activate = False, base = 1):
        deploy_spots = [(1100, 330), (20, 330), (20, 400)]
        deployed = False
        deploy_x, deploy_y = None, None

        # Deploy Hero and get deploy spot
        for x, y in deploy_spots:
            if deployed:
                continue
            click_at(150, 650)
            click_at(x, y)
            time.sleep(0.2)
            if not battle_begins_in.find():
                deployed = True
                deploy_x = x
                deploy_y = y

        # Deploy others
        if base == 1:
            click_at(230, 650)
            for x in range(1, 7):
                click_at(deploy_x, deploy_y)
        else:
            if not deploy_x or deploy_y:
                deploy_x, deploy_y = deploy_spots[0]
            for x in range(0, 8):
                click_at(230 + x * 80, 650)
                click_at(deploy_x, deploy_y)
                # print("Attack builder deploy:", deploy_x, deploy_y)

        # Activate
        if activate:
            for x in range(0, 7):
                time.sleep(2)
                click_at(230 + x * 85, 650)
            time.sleep(2)
            click_at(155, 650)


    def collect_builder_elixir(self):
        move(300, -300)
        if elixir_cart.find():
            elixir_cart.click()
            elixir_cart_collect.click()
            elixir_cart_cross.click()
        move(-300, 300)

    def donate_watch(self, minutes, keep_going=None):
        # keep_going: optional callable checked each pass; returning False stops early
        self.switch()
        start = datetime.now()
        end = start + timedelta(minutes=minutes)
        go(chat)
        while datetime.now() < end:
            if keep_going and not keep_going(): break
            if chat_groups.find(): normal_chat.click()
            check_autos()
            count = 0
            if donate.find():
                while donate.find() and count < 4:
                    donate.click()
                    time.sleep(0.5)
                    for z in range(4):
                        if donation_resource.find():
                            for x in [log_thrower, dragon, baby_dragon, electro, balloon, rocket_balloon, dragon_rider,
                                      healer, root_rider, super_barb, wizard, archer, miner, rage, minion, lightning,
                                      freeze, haste, invisibility, overgrowth, poison, ice_golam, stone_slammer, blimp,
                                      wall_wrecker, bowler, goblin, headhunter, bat, barb, giant, bomber]:
                                x.donate_click()
                                # time.sleep(1.5)
                        if z < 3 and donation_resource.find():
                            a = (800, 300)
                            b = (400, 300)
                            drag(a, b)
                            time.sleep(1)
                    count += 1
            time.sleep(0.5)

    def donate(self, task=None):
        self.switch()  # no-ops if self is already the active account
        go(chat)
        time.sleep(0.2)
        count = 0
        if donate.find():
            while donate.find() and count < 4:
                donate.click()
                time.sleep(0.5)
                for z in range(4):
                    if donation_resource.find():
                        for x in [log_thrower, dragon, baby_dragon, electro, balloon, rocket_balloon, dragon_rider, healer, root_rider, super_barb, wizard, archer, miner, rage, minion, lightning, freeze, haste, invisibility, overgrowth, poison, ice_golam, stone_slammer, blimp, wall_wrecker, bowler, goblin, headhunter, bat, barb, giant, bomber]:
                            x.donate_click()
                            # time.sleep(1.5)
                    if z < 3 and donation_resource.find():
                        a = (800, 300)
                        b = (400, 300)
                        drag(a, b)
                        time.sleep(1)
                count += 1
        else:
            print("No donations")
        go(home)

    def request(self):
        go(home)
        chat.click()
        time.sleep(1)
        request_castle.click()
        request_send.click()
        time.sleep(1)
        chat_close.click()



def get_current_account(force=False):
    # print("Get current account")
    global _current_account
    if not force:
        if _current_account:
            return _current_account
    if home_1.find():
        pass
    else:
        go(home)
    for account in Accounts:
        # print(account.name, account.identifier_icon.find())
        if account.identifier_icon.find():
            _current_account = account
            _save_persisted_account(account)
            return account
    return None

def can_build_2(base):
    go(base)
    count_string = Read("builder_count", anchor=anchor, region=(1065, 544, 100, 42), confidence=0.85, fixed_region=True)()
    icon_string = Read("builder_icon", anchor=anchor, region=(1065, 544, 100, 42), confidence=0.92, fixed_region=True)()
    # print("Can build 2:", count_string, icon_string)
    if not count_string or not icon_string: return False, False
    can_build, can_research = False, False
    if count_string[0] != "0" and icon_string[0] != "g":
        can_build = "Ready"
        # Logged so a false "Ready" can be traced to a misread builder count/icon
        print(f"can_build_2 ({base}): builder free — count={count_string!r} icon={icon_string!r}")
    # A short (partly misread) count can't say whether the lab is free; leave it
    # False so read_time_2 reads the lab panel instead.
    if len(count_string) >= 4 and count_string[2] == "1" and count_string[3] == "1": can_research = "Ready"
    return can_build, can_research

def builder_time(text):
    # A read_time_2 result -> datetime. "Ready" (a builder is free) is now; an
    # unreadable time is None, which status lines show as "Unknown" instead of
    # the old behaviour of treating it as "Ready".
    if text == "Ready":
        return datetime.now()
    when = time_from_now(text)
    if when is None and text and 'd' in text.lower():
        # Days are often misread (e.g. just 'd'), but anything in days is over
        # 24 hours away, which is far enough that the exact value doesn't matter.
        return datetime.now() + timedelta(hours=24)
    if when is None and text:
        print(f"builder_time: couldn't parse {text!r}")
    return when

def time_display(when):
    if when is None:
        return "Unknown"
    if when <= datetime.now():
        return "Ready"
    return friendly_time_from_now(when)

def read_time_2(base_no):
    if base_no == 0:
        base = home
        panel_1 = build_panel
        panel_2 = lab_panel
    else:
        base = home_1
        panel_1 = build_panel_1
        panel_2 = lab_panel_1

    build_time, research_time = can_build_2(base)
    if not build_time:
        go(panel_1)
        time.sleep(0.2)
        build_time = _read_panel_time()
    if not research_time:
        go(panel_2)
        time.sleep(0.2)
        research_time = _read_panel_time()
    go(base)
    return build_time, research_time

def _read_panel_time():
    reader = Read("builder_time", anchor=anchor, region=(1100, 77, 60, 25), confidence=0.75, fixed_region=True, black_and_white=True)
    text = reader()
    # Read only saves a crop when nothing matches; also save one when the
    # characters it did find don't make a valid time (e.g. just 'd').
    # Unparseable day readings are fine — builder_time treats them as 24 hours.
    if text and time_to_seconds(text) is None and 'd' not in text.lower():
        print(f"builder_time: read {text!r}, saved crop to images/read/fails")
        reader._save_failure()
    return text

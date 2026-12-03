# import cv2
# from contextlib import contextmanager
# from build import *
# from account import *
# from logic_account import *
# from nav import *
# mouse_tracker()
# from utilities import
from build_strings import *
from warning import *
from build import *
import remote

def tidy():
    for account in Accounts:
        account.switch()
        go(home)
        zoom(-20)
        time.sleep(0.5)
        remove_trees()

        go(home_1)
        zoom(-20)
        time.sleep(0.5)
        remove_trees()

        a, b = (214, 134), (715, 550)
        drag(a, b, 2)
        time.sleep(0.5)
        remove_trees()
        drag(b, a, 2)

        go(home)

def remove_trees():
    for tree in trees:
        count = 0
        while tree.find() and count < 3:
            tree.click()
            time.sleep(0.5)
            if remove.find():
                remove.click()
                count_2 = 0
                time.sleep(1)
                while cancel.find() and count_2 < 5:
                    count_2 += 1
                    time.sleep(10)
            count += 1


# read_time_2 now lives in logic_account (Account.read_status uses it too)

def status_cycle(collect_resources=True):
    # for account in [sinner]:
    for account in Accounts:
        remote.checkpoint()  # a Wait pressed on the website pauses here
        remote.report(activity=f"Scanning ({account.name})", force=True)
        account.switch()
        for base_no in [0, 1]:
            build_time, research_time = read_time_2(base_no)
            account.next_build_time[base_no] = builder_time(build_time)
            account.next_research_time[base_no] = builder_time(research_time)

            if base_no == 0:
                count = 0
                while count < 5:
                    if account.build():
                        build_time, research_time = read_time_2(base_no)
                        account.next_build_time[base_no] = builder_time(build_time)
                        account.next_research_time[base_no] = builder_time(research_time)
                    else:
                        count += 10
                    count += 1

            if base_no == 1:
                count = 0
                while count < 2:
                    if account.build_b():
                        build_time, research_time = read_time_2(base_no)
                        account.next_build_time[base_no] = builder_time(build_time)
                        account.next_research_time[base_no] = builder_time(research_time)
                    else:
                        count += 10
                    count += 1

            account.read_resources(base_no)
            if base_no == 0:
                account.set_war_attack_needed()

            # if base_no == 0:
            #     if attacks_needed.find():
            #         Warning(f"Attacks needed: {account}")

            if collect_resources:
                get_resources(base_no)
        account.status()
    get_war_status()

def click_if_seen(image):
    position = image.find()
    if position:
        image.click(position=position)
    return position

def get_resources(base):
    if base == 0:
        go(home)
        zoom(-20)
        for x in [gold_icon, elixir_icon, dark_elixir_icon]:
            click_if_seen(x)
        move(-100, 150)
        time.sleep(0.7)
        if capital_gold.find():
            for x in [capital_gold, capital_gold_collect, capital_gold_close]:
                x.click()
                time.sleep(0.15)

    if base == 1:
        go(home_1)
        zoom(-20)
        for x in [builder_gold_icon, builder_gem]:
            click_if_seen(x)
        if click_if_seen(builder_clock):
            for x in [builder_clock_boost, builder_clock_boost_2]:
                x.click()
                time.sleep(0.3)

def get_war_status():
    go(chat)
    status = "At war"
    if no_war.find():
        status = "Not at war"
    warnings[0].text = status
    go(home)

def move_app():
    if google_llama.find():
        google_llama.click()
        time.sleep(0.3)
        if google_minimise.find():
            google_minimise.click()
            time.sleep(0.3)
    result = anchor.find()
    try:
        x1, y1 = result
        pyautogui.moveTo(x1 + 200, y1)
        pyautogui.dragTo(930, 10, duration=0.3, button='left')
    except:
        pass

def donate_watch(minutes):
    end = datetime.now() + timedelta(minutes=minutes)
    print(f"Donate watch for {minutes} minutes")
    remote.report(activity=f"Donate watch ({minutes} min)", force=True)

    def keep_going():
        # Called each pass of sinner's chat loop: a throttled report keeps the
        # site current (its reply refreshes the settings), and turning the
        # toggle off on the site ends the watch early.
        left = max(0, (end - datetime.now()).total_seconds() / 60)
        remote.report(activity=f"Donate watch ({left:.0f} min left)")
        if not remote.setting('donate_watch', False):
            print("Donate watch turned off on the website")
            return False
        return True

    sinner.donate_watch(minutes, keep_going=keep_going)

# war_prep() now lives in account.py (the website's War button runs it too)

def main_loop():
    if not clash_icon.find():
        logic_nav._current_loc = not_open_1

    get_current_account(force=True)
    status_cycle(collect_resources=False)
    tidied = False
    while True:
        move_app()
        print()
        account, base = status_by_next_build(0.8)
        if account:
            print(f"Next: {account} base: {base}")

        # Get additional resources
        if account:
            if base == 1:
                account.attack()
            if base == 2:
                account.attack_builder_5()
                account.attack_builder_5()
            remote.checkpoint()  # a Wait pressed on the website pauses here

        sinner.donate()
        if not account:
            if not tidied:
                tidy()
                tidied = True
            else:
                time_to_wait = minutes_to_next_build()
                print("Minutes to next build:", time_to_wait if time_to_wait is not None else "unknown")
                # No known times at all: wait the minimum, then status_cycle re-reads them
                time_to_wait = max(int(time_to_wait or 0), 10)
                remote.fetch_settings()
                if remote.setting('donate_watch', False):
                    # "Donate watch" toggle on the website: spend the wait donating
                    donate_watch(time_to_wait)
                elif time_to_wait > 20:
                    print("Closing clash")
                    clash_close()
                    wait(time_to_wait, commands=True)
                    print("Opening clash")
                    clash_open()
                else:
                    wait(time_to_wait, commands=True)
        status_cycle()

# sinner.set_build_list([b_new_th])
# sinner.build()

ragnar.set_build_list([b_heroes, b_squad, b_big_defence, b_defence])
daz.set_build_list([b_heroes, b_squad, b_big_defence, b_defence])
daz.set_build_b_list([b_heroes, b_big_defence, b_defence])
sinner.set_build_list([b_squad, b_big_defence, b_storage, b_defence])
sinner.set_build_b_list([b_resources])



# google_icon.click()
# print(box_room._best_match_debug())

# wait(60)
# ragnar.attack()

# build_time, research_time = read_time_2(0)
# print(build_time, research_time)
# print(can_build_2(home))

main_loop()
# sinner.donate_watch(3)

# mouse_tracker()
war_prep()
# daz.build_b()
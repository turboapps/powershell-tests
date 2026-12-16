script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
import subprocess
import time
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(30)

util.pre_test()

save_location = os.path.join(util.desktop, "Untitled-1.ai")

# Read credentials from the secrets file.
credentials = util.get_credentials(os.path.join(script_path, os.pardir, "resources", "secrets.txt"))
username = credentials.get("username")
password = credentials.get("password")

# Login to Adobe Creative Cloud Desktop
util.launch_adobe_cc(username, password)

# Wait for the Illustrator Home page, dismissing the optional What's New and
# "sign out of other devices" dialogs if either turns up meanwhile, all inside
# ONE budget. The old chain (exists(whats_new,100) + exists(signout,20) +
# wait(ai_window,20)) gave the first launch 140 s and burned 100 s of it on a
# What's New dialog Illustrator 30.x no longer shows. Cold first launch on the
# 4-CPU CI VM takes 100-150 s: run 38498033095 (10-14) Home by ~103 s, run
# 38808757196 (10-15) still an empty skeleton at 123 s and painted at ~150 s,
# 10 s past the old deadline. SCREEN.exists is used for the polls so they do
# not flood the step-frame cap; the final wait() captures the FAILED frame.
#
# "Home is up" is the loaded Home content ("Start a new file fast"), NOT the
# sidebar (ai_window.png = New file / Open). The sidebar paints with the empty
# Home skeleton, and the Adobe "You've reached your device activation limit"
# modal sits in the middle of the window with the sidebar still visible beside
# it. Returning on the sidebar skipped the modal handler, so the test clicked
# Home > Open 4 times behind the modal and failed at line 85 tshirt.png (run
# 40980991791, W11-01, 2026-10-30). The modal covers the Home content, so the
# Home crop only matches once it is gone. The modal is checked first.
def wait_for_home(timeout):
    end = time.time() + timeout
    while time.time() < end:
        if SCREEN.exists("adobe_login_signout_others.png", 0):
            # Same handling as util.launch_adobe_cc and the other adobe tests:
            # sign out the first other device, then Continue.
            click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
            click(Pattern("adobe_login_continue.png").similar(0.80))
            if not waitVanish("adobe_login_signout_others.png", 60):
                raise FindFailed("wait_for_home: the device activation limit dialog is still up after Sign out + Continue")
        elif SCREEN.exists("whats_new.png", 0):
            type(Key.ESC)
        elif SCREEN.exists("ai_home.png", 0):
            return
        wait(5)
    if SCREEN.exists("adobe_login_signout_others.png", 0):
        raise FindFailed("wait_for_home: the device activation limit dialog is covering the Home page")
    wait("ai_home.png", 1)

# Open a file through Home > Open, re-driving the dialog when the input is lost.
# Two failure modes seen on 26.3.18.1214, 25.10.4.1215 and 26.10.130:
# - the click on Open is swallowed and no dialog appears within 30 s
#   (run 38828822003 line 44, run 38498033095 line 44);
# - the dialog appears but stays INACTIVE (grey caption), so the click on the
#   File name box, the paste and the ENTER all go nowhere, leaving an empty
#   box (run 38808753015 line 48).
# Retry the Open click / the paste while the dialog state says it did not take,
# and fail at the cause if it never does.
def open_template(path, attempts=3):
    click(Pattern("ai_window.png").targetOffset(-2,-7))
    for i in range(attempts):
        if not exists("open_location.png", 60):
            if SCREEN.exists("tshirt.png", 0):
                return
            click(Pattern("ai_window.png").targetOffset(-2,-7))
            continue
        click(Pattern("open_location.png").targetOffset(24,0))
        wait(3)
        type("a", Key.CTRL)
        paste(path)
        type(Key.ENTER)
        # The template opens within ~5 s when the dialog took the path.
        if exists("tshirt.png", 60):
            return
    wait("tshirt.png", 1)

# Confirm Illustrator Options (OK) after Save As, then wait for the file.
# Run 43929986958 (2026-11-16, Illustrator 2027 / 31.0) clicked OK < 1 s after
# the Save As ENTER, while the Save As dialog was still fading out and the
# 4-CPU VM sat at 100% CPU. The tab then read "Untitled-1.ai" but nothing
# reached the Desktop in the next 54 s and the assert failed. Run 43926435344
# with the same image passed this step, so it is a race, not a path change.
# Wait for the Options dialog to settle, re-click OK until it closes, give the
# write up to 120 s, and fail with the Desktop listing if the file is missing.
def confirm_save_options(path):
    wait("save_options.png", 60)
    wait(2)
    for i in range(3):
        if not SCREEN.exists("save_options.png", 0):
            break
        click(Pattern("save_options.png").targetOffset(-49,-1))
        waitVanish("save_options.png", 20)
    if SCREEN.exists("save_options.png", 0):
        raise FindFailed("confirm_save_options: Illustrator Options dialog still up after 3 OK clicks")
    if not util.file_exists(path, 12):
        raise AssertionError("confirm_save_options: %s not written within 120 s; Desktop has: %s"
                             % (path, sorted(os.listdir(os.path.dirname(path)))))

# Test of `turbo run`.
subprocess.Popen("turbo run illustrator --using=creativeclouddesktop,isolate-edge-wc --offline --enable=disablefontpreload --network=test --name=test" + util.read_extra())
wait_for_home(300)
util.stop_session("test")
wait(10)

# Launch the app.
run("explorer " + util.get_shortcut_path_by_prefix(util.start_menu, "Adobe Illustrator"))
wait_for_home(240)

# Basic operations.
wait(10)
open_template("C:\\Program Files\\Adobe\\Adobe Illustrator 2027\\Cool Extras\\en_US\\Templates\\Blank Templates\\Tshirt.ait")
click("tshirt.png")
wait(10)
type("s", Key.CTRL)
wait("save_location.png")
wait(3)
paste(save_location)
type(Key.ENTER)
confirm_save_options(save_location)
type("w", Key.CTRL)
wait(10)
run("explorer " + save_location)
wait("tshirt.png")
type(Key.F1)
wait("help.png")
type(Key.ESC)
wait(3)
type("q",Key.CTRL)
wait(10)

# Check if the session terminates.
util.check_running()

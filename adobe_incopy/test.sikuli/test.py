script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
import subprocess
import time
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(45)
save_path = os.path.join(util.desktop, "test.icml")

util.pre_test()

# Read credentials from the secrets file.
credentials = util.get_credentials(os.path.join(script_path, os.pardir, "resources", "secrets.txt"))
username = credentials.get("username")
password = credentials.get("password")

# Wait for the relaunched InCopy, for as long as its splash says it is starting.
#
# The second launch is slow and its cost swings with the pool VM: measured at
# 94 s, 96 s and 125 s in the three runs of this branch that passed, and past
# 180 s in run 35011709983, whose FAILED frame shows the window painted (0.864 at
# the same (13,13) the passing runs match at) during the capture that followed
# the timeout. No fixed number picked off that spread is safe, so wait on
# progress instead: while the splash is on the screen the application is still
# starting and the wait carries on. The ceiling keeps a launch that never arrives
# from running out the job, and the trailing wait raises the usual FindFailed on
# incopy_window.png with the usual FAILED step frame to investigate from.
#
# `splash_grace` covers the other end: the container has to start before the
# splash can appear (~10 s in run 34925411368, more on a loaded VM), so a missing
# splash only counts against the launch once that time has passed. A launch that
# dies silently therefore reports in about a minute and a half rather than at the
# ceiling.
#
# Each look is a hooked exists(), so a slow launch leaves a frame per poll -
# which is how the 94/96/125 s numbers were measured in the first place.
#
# The window is matched at 0.80, and it only counts once the splash has gone.
# At the default 0.70 the window crop (dark UI, red "Ic" logo top left) matches
# the splash itself: 0.716 on the "Adobe InCopy" lettering at (652,339), against
# 0.864 on the real window. That happened in App Tests run 48942363234: the wait
# returned "InCopy window up 9 s after the shortcut launch", and the click and
# Ctrl+N then went to the splash while it still said "Loading the
# application..." / "Initializing plug-ins..." (step frames 023-025). The main
# window came up a little later with no document, and the test failed at
# new_document.png. Part of that matched region is the desktop above the splash,
# and the wallpaper changes from day to day, so on most days the splash scores
# under 0.70. That is why it bit only once. The splash crop scores 0.98 on the
# splash and 0.37 on the main window, so "window matched, splash absent" is the
# readiness signal. The splash probe is unhooked (SCREEN.exists), so a long
# launch still costs one step frame per poll.
INCOPY_WINDOW = Pattern("incopy_window.png").similar(0.80)

def wait_incopy_window(ceiling=600, poll=15, splash_grace=60):
    start = time.time()
    while time.time() - start < ceiling:
        if exists(INCOPY_WINDOW, poll):
            if SCREEN.exists("incopy_splash.png", 0) is None:
                Debug.user("InCopy window up %d s after the shortcut launch" % (time.time() - start))
                return
            Debug.user("InCopy window matched behind the splash %d s in" % (time.time() - start))
            wait(poll)
            continue
        elapsed = time.time() - start
        if elapsed > splash_grace and SCREEN.exists("incopy_splash.png", 0) is None:
            Debug.user("InCopy splash gone %d s in with no window" % elapsed)
            break
        Debug.user("InCopy still starting %d s in" % elapsed)
    wait(INCOPY_WINDOW, 30)
    assert SCREEN.exists("incopy_splash.png", 0) is None, "InCopy is still on its splash screen"

# Login to Adobe Creative Cloud Desktop
util.launch_adobe_cc(username, password)

# Test of `turbo run`.
subprocess.Popen("turbo run incopy --using=creativeclouddesktop,isolate-edge-wc --offline --enable=disablefontpreload --network=test --name=test" + util.read_extra())
wait(3)
type(Key.ENTER)
if exists("adobe_login_signout_others.png",120):
    click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("adobe_login_team.png",10):
    click(Pattern("adobe_login_continue.png").similar(0.80))
wait("incopy_window.png",20)
run("turbo stop test")
closeApp("Command Prompt")

# Let the stopped instance leave the screen before relaunching.
#
# `turbo stop` comes back before the window has gone. In App Tests run 34925411368
# it gave up on the session outright - "Timeout waiting for session %s to stop"
# after 12 s - and still returned 0, and the test walked straight on to the
# shortcut launch. The step frame taken before the wait below and the one taken
# before the wait above the stop are the same screen to within a mean absolute
# difference of 0.002: the stopped instance's window, still painted. The client
# log puts "Application exited: 0" 2.5 s before that frame, so what was on the
# screen was the dead instance's window rather than a running application. So
# `wait("incopy_window.png",120)` matched that window and returned at once,
# spending none of its 120 s on the instance the shortcut had just launched. Ten
# seconds later the old window was gone and the new InCopy was on its splash
# ("Initializing plug-ins..."), so the only budget left for it was the 45 s
# autoWaitTimeout on the click below - short of the >63 s that launch was still
# taking when the test gave up.
#
# waitVanish states the precondition in the same terms the following wait depends
# on - pixels - so a stop that really does leave the application running fails
# here, at the cause, instead of at an image several steps later.
assert waitVanish("incopy_window.png", 120), "the stopped InCopy window is still on screen"

# Launch the app.
run("explorer " + util.get_shortcut_path_by_prefix(util.start_menu, "Adobe InCopy"))

# Basic operations.
wait_incopy_window()
wait(10)
# Click the main window itself (not the splash, see above) so Ctrl+N goes to it.
click(INCOPY_WINDOW)
type("n", Key.CTRL)
wait("new_document.png")
type(Key.ENTER)
wait("new_file.png")
paste("test")
click(Pattern("new_file.png").targetOffset(61,12))
wait("layout_view.png")
type("s", Key.CTRL + Key.SHIFT)
wait("save_location.png")
paste(save_path)
type(Key.ENTER)
wait("user.png")
paste(save_path) 
type(Key.ENTER)
assert(util.file_exists(save_path, 5))
type("q", Key.CTRL)
wait(30)
run("explorer " + save_path)
wait("untitled-1.png",120)

# Check "help".
# Launch help twice as it sometimes fails the first time
type(Key.F1)
wait(10)
util.close_app("Edge")
type(Key.F1)
# F1 opens Edge on an adobeid ims/jump page that redirects to
# https://helpx.adobe.com/incopy/desktop.html. On a pool VM the redirect
# can take well over 30 s, so allow it time.
# help_url.png is "https://helpx.adobe.com/incopy" from the address bar.
# The old crop read "https://helpx.adobe.com/support/lightroom-", a Lightroom
# URL. It matched only on the shared prefix, close to the 0.7 threshold
# (0.72-0.76 on a loaded InCopy page), so it missed pages that had loaded.
wait(Pattern("help_url.png").similar(0.80), 180)
util.close_app("Edge")
wait(10)
type("q", Key.CTRL)
wait(10)

# Check if the session terminates.
util.check_running()
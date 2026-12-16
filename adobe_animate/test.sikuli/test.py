script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

import time

setAutoWaitTimeout(60)

util.pre_test()

# Read credentials from the secrets file.
credentials = util.get_credentials(os.path.join(script_path, os.pardir, "resources", "secrets.txt"))
username = credentials.get("username")
password = credentials.get("password")

# Login to Adobe Creative Cloud Desktop
util.launch_adobe_cc(username, password)

# Test turbo run
run("explorer " + os.path.join(util.start_menu,"System Tools","Command Prompt.lnk"))
wait(5)
paste('turbo run animate --using=isolate-edge-wc,creativeclouddesktop --offline --enable=disablefontpreload --name=test' + util.read_extra())
wait(2)
type(Key.ENTER)
if exists("adobe_login_signout_others.png",120):
    click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("adobe_login_team.png",10):
    click(Pattern("adobe_login_continue.png").similar(0.80))
wait("animate-launched.png",20)
util.stop_session("test")
closeApp("Command Prompt")

# Launch the app.
# The shortcut carries the product year ("Adobe Animate 2024.lnk" up to the 2027
# release, which made it "... 2027.lnk" and left explorer opening Documents on the
# dead path - App Tests 43498892151 onward). Match by prefix so a version bump
# doesn't break the launch again.
run("explorer " + util.get_shortcut_path_by_prefix(util.start_menu, "Adobe Animate"))
wait("animate-launched.png",120)
# Animate 2027 can show two first-run dialogs over the home screen, and they
# come late: "New to Animate?" more than 80 s after the window appears, then
# "What's new in Animate" over the Canvas tile (App Tests 48884892122 and its
# rerun 48942223413). A single exists() check missed the first, and nothing
# handled the second. Dismiss either one as it appears, and go on only once
# the Canvas tile has stayed visible with no dialog for two checks in a row.
deadline = time.time() + 300
settled = 0
while settled < 2:
    if time.time() > deadline:
        raise FindFailed("Animate's home screen (canvas.png) did not settle within "
                         "300 s of launch")
    # Click the match exists() found, then wait for that dialog to close:
    # Animate is busy at this point and "New to Animate?" stayed up for 20+ s
    # after its No click (rerun 48952331620), so a re-check saw it again and a
    # second click went looking for it after it had gone.
    new_to = exists(Pattern("new-to-animate.png").targetOffset(-50,12), 0)
    whats_new = None if new_to else exists("whats-new-animate.png", 0)
    if new_to:
        click(new_to)
        if not waitVanish("new-to-animate.png", 90):
            raise FindFailed("'New to Animate?' did not close within 90 s of clicking No")
        settled = 0
    elif whats_new:
        click(Pattern("whats-new-close.png").similar(0.9))
        if not waitVanish("whats-new-animate.png", 90):
            raise FindFailed("'What's new in Animate' did not close within 90 s of clicking X")
        settled = 0
    elif exists("canvas.png", 0):
        settled += 1
    else:
        settled = 0
    wait(5)

# Basic operations.
wait("canvas.png")
wait("home.png")
wait(5)
click("home.png")
wait(5)
# Animate 2027 no longer opens the New Document dialog on Ctrl+Shift+N from the
# home screen (App Tests 43971176065); use the home screen's "New file" button.
click("new_file.png")
# Animate 2027's New Document dialog is tabbed by use case; HTML5 Canvas is now a
# choice in the Platform Type dropdown (default ActionScript 3.0), not a list item.
click(Pattern("platform_type.png").targetOffset(-1,12))
wait("html5-canvas.png")
click("html5-canvas.png")
# Focus stays on the dropdown after the pick, so ENTER would reopen it; press Create.
click("create.png")
wait(10)
type("s",Key.CTRL+Key.ALT+Key.SHIFT)
wait("save_location.png")
wait(5)
# Export Movie: name the file, pick "GIF Sequence (*.gif)" ("g" in the type
# list), Save (ENTER), then OK the Export GIF options dialog (ENTER). Paste the
# expanded Desktop path: Animate 2027's dialog was given the literal
# "%USERPROFILE%\Desktop\Test.gif" and no GIF reached the Desktop (App Tests
# 43980386958, whose frames show both dialogs completing).
export_dir = os.path.join(os.environ['USERPROFILE'], "Desktop")
paste(os.path.join(export_dir, "Test.gif"))
wait(2)
type(Key.TAB)
wait(3)
type("g")
wait(1)
type(Key.ENTER)
wait(3)
type(Key.ENTER)
wait(10)
# A one-frame sequence has been written as Test0001.gif; accept any Test*.gif so
# the check proves the GIF export, not the numbering scheme.
import glob, time
def exported_gifs():
    return glob.glob(os.path.join(export_dir, "[Tt]est*.gif"))
for _ in range(30):
    if exported_gifs():
        break
    time.sleep(1)
if not exported_gifs():
    Debug.user("animate: no Test*.gif on the Desktop; it holds: %s" % ", ".join(sorted(os.listdir(export_dir))))
assert(exported_gifs())

# Test video.
click("test-movie-button.png")
wait("movie-url.png")
util.close_app("Edge")
type("q",Key.CTRL)

# Check if the session terminates.
wait(10)
util.check_running()
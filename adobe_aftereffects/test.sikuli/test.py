script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(90)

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
paste('turbo run aftereffects --using=isolate-edge-wc,creativeclouddesktop --offline --enable=disablefontpreload --name=test' + util.read_extra())
wait(2)
type(Key.ENTER)

# Minimize the command prompt
App().focus("Command Prompt")
type(Key.DOWN, Key.WIN)
if exists(Pattern("ram-warning.png").similar(0.50),180):
    click(Pattern("ram-warning.png").similar(0.50))
if exists("adobe_login_signout_others.png",60):
    click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("adobe_login_team.png",10):
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("warning.png",60):
    click("warning.png")
    wait(2)
    type(Key.ENTER)
wait("new-file-button.png",20)
util.stop_session("test")

# Launch the app.
run("explorer " + util.get_shortcut_path_by_prefix(util.start_menu, "Adobe After Effects"))
if exists(Pattern("ram-warning.png").similar(0.50),180):
    click(Pattern("ram-warning.png").similar(0.50))
if exists("warning.png",60):
    click("warning.png")
    wait(2)
    type(Key.ENTER)

# Basic operations.
wait("new-file-button.png",20)
wait(5)
type(Key.F4, Key.ALT)
wait(5)
type("i",Key.CTRL)
wait("import-file-box.png",90)
wait(3)
type("n",Key.ALT)
wait(3)
paste(os.path.join(script_path, os.pardir, "resources", "sample.mp4"))
wait(3)
type(Key.ENTER)
wait("sample-mp4.png",90)
doubleClick(Pattern("sample-mp4.png").targetOffset(-6,7))

# Check "Help".
# F1 opens Edge on an adobeid ims/jump page that redirects to
# https://helpx.adobe.com/after-effects/desktop.html. On a pool VM the
# redirect can take 30 s or more, so allow it time.
# help_url.png is "https://helpx.adobe.com/after-effects" from the address bar.
# The old crop read "https://helpx.adobe.com/support/after-effects", a URL the
# page no longer uses. It matched only on the shared prefix, close to the 0.7
# threshold, so it could miss a page that had loaded.
type(Key.F1)
wait(Pattern("help_url.png").similar(0.80), 180)
util.close_app("Edge")
type("q",Key.CTRL)
click("save_no.png")
wait(10)

# Check if the session terminates.
util.check_running()

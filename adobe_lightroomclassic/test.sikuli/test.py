script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(20)

util.pre_test()

# Read credentials from the secrets file.
credentials = util.get_credentials(os.path.join(script_path, os.pardir, "resources", "secrets.txt"))
username = credentials.get("username")
password = credentials.get("password")

# Login to Adobe Creative Cloud Desktop
util.launch_adobe_cc(username, password)

# Test of `turbo run`.
run("explorer " + os.path.join(util.start_menu,"System Tools","Command Prompt.lnk"))
wait(5)
paste('turbo run lightroomclassic --using=creativeclouddesktop,isolate-edge-wc --offline --enable=disablefontpreload --name=test')
type(Key.ENTER)

# Minimize the command prompt
App().focus("Command Prompt")
type(Key.DOWN, Key.WIN)

wait("whats-new-close.png",120)
wait(5)
click("whats-new-close.png")

if exists("adobe_login_signout_others.png",120):
    click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("adobe_login_team.png",10):
    click(Pattern("adobe_login_continue.png").similar(0.80))

wait("getting_started.png",20)
wait(5)
click("getting_started.png")
type(Key.ESC)
if exists("adobe_login_signout_others.png",20):
    click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("adobe_login_team.png",10):
    click(Pattern("adobe_login_continue.png").similar(0.80))
wait("lightroomcc_window.png",30)
type("q", Key.CTRL)
click(Pattern("quit.png").targetOffset(101,28))
util.stop_session("test")

# Launch the app.
run("explorer " + os.path.join(util.start_menu, "Adobe Lightroom Classic.lnk"))
wait("whats-new-close.png",120)
wait(5)
click("whats-new-close.png")
wait("getting_started.png",20)
wait(5)
click("getting_started.png")
type(Key.ESC)

# Basic operations.
wait("lightroomcc_window.png",30)
wait(5)
type("i", Key.CTRL + Key.SHIFT)
wait("culling-tip.png",30)
wait(5)
click("culling-tip.png")
type(Key.ESC)
click("import_select_source.png")
click("import_select_source_menu.png")
wait("import_location.png",20)
paste(os.path.join(script_path, os.pardir, "resources"))
type(Key.ENTER)
wait(2)
type(Key.ENTER)
wait("import_thumbnail.png",10)
click("import_thumbnail.png")
type(Key.ENTER)
wait("import_done.png",20)
type("d")
wait(2) # Wait for Edit panel to load.
click(Pattern("develop_mode.png").targetOffset(181,-96))
# The tip closes asynchronously while LrC is still fetching previews; a key typed before it is
# gone is eaten by the tip (crop tool never opens, then "x" rejects the photo instead of
# swapping the crop aspect). Fail here if the tip stays, and confirm the crop tool opened.
if not waitVanish("develop_mode.png",15):
    raise Exception("Develop module tip did not close")
type("r")
wait("crop_tool.png",15)
wait(2)
type("x")
wait(2)
type(Key.ENTER)
wait("adjusted.png",15)
type("e", Key.CTRL + Key.SHIFT)
wait("export.png",15)
type(Key.ENTER)

# Check "help".
type(Key.F1)
wait("help_url.png",30)
if App("Edge").isRunning(10):
    util.close_app("Edge")
wait(10)
if exists("import_select_source.png",10):
    wait(2)
    click("import_cancel.png")
type("q", Key.CTRL)
click(Pattern("quit.png").targetOffset(101,28))
wait(30)

# Check if the session terminates.
util.check_running()

# Export might be slow.
assert(util.file_exists(os.path.join(util.desktop, "Untitled Export", "Nikon-D3500-Shotkit.jpg"), 5))
script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(70)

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
paste('turbo run photoshop --using=creativeclouddesktop,isolate-edge-wc --isolate=merge-user --offline --enable=disablefontpreload --name=test' + util.read_extra())
type(Key.ENTER)

# Minimize the command prompt
App().focus("Command Prompt")
type(Key.DOWN, Key.WIN)

if exists("adobe_login_signout_others.png",90):
    click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("adobe_login_team.png",10):
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("grafx-warning.png",15):
    click(Pattern("grafx-warning.png").targetOffset(255,11))
wait("photoshop-menu-bar.png",15)
util.stop_session("test")
wait(20)

# Launch the app.
setAutoWaitTimeout(30)
run("explorer " + util.get_shortcut_path_by_prefix(util.start_menu, "Adobe Photoshop"))
# The relaunched Photoshop can take well over 90 s to paint its Home page: the
# window comes up with grey placeholder bars and the "Welcome to Photoshop"
# heading lands later. Keep waiting while the Photoshop window is on screen,
# and give up only if it goes away or Home never paints.
util.wait_while_busy("Welcome.png", "photoshop-menu-bar.png", timeout=300, grace=180)
wait("photoshop-menu-bar.png")
if exists("grafx-warning.png",20):
    click(Pattern("grafx-warning.png").targetOffset(255,11))
# Basic operations.
type("o", Key.CTRL)
if exists("on-your-computer.png",30):
    click("on-your-computer.png")
wait("file_location.png")
paste(os.path.join(script_path, os.pardir, "resources", "sample.png"))
type(Key.ENTER)
wait(5)
# Open Export As from the File menu, not with its Ctrl+Alt+Shift+W shortcut.
# Photoshop 2027 handles that chord unreliably: sometimes it also applies
# Shift+Alt+W (the Linear Dodge blend mode) when a layer is already selected,
# marking sample.PNG modified so Ctrl+Q stops at "Save changes?"
# (creativeclouddesktop line 97, App Tests 48884892122, 48942363234,
# 48942366166), and sometimes it opens no dialog at all (adobe_photoshop
# line 61, 48942368692). ps-menu-export.png and ps-menu-export-as.png are the
# menu items; each scores ~0.81 on the other ("Export" / "Export As..."), so
# both are required at 0.9 (they come from JPEG step frames,
# which read ~0.03 lower than the live screen). "File" sits 5 px left of the menu-bar anchor.
click(Pattern("photoshop-menu-bar.png").targetOffset(-5,0))
click(Pattern("ps-menu-export.png").similar(0.9))
click(Pattern("ps-menu-export-as.png").similar(0.9))
wait("export-button.png")
click("export-format-drop.png")
click(Pattern("format-select.png").targetOffset(-46,53))
wait(5)
click(Pattern("export-button.png").targetOffset(1,2))
wait(5)
paste(os.path.join(util.desktop, "export.gif"))
type(Key.ENTER)
wait(10)
assert(util.file_exists(os.path.join(util.desktop, "export.gif"), 5))
if exists("try-later-button.png",10):
    click("try-later-button.png")
type("q",Key.CTRL)
if exists(Pattern("save-changes.png").targetOffset(1,37)):
    click(Pattern("save-changes.png").targetOffset(1,37))

# Check if the session terminates.
util.check_running()
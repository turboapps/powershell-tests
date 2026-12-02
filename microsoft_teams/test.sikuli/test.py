from java.awt import Desktop
from java.net import URI
script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(30)
util.pre_test()

# Test of `turbo run`.
wait("teams_window.png",60)
run("turbo stop test")
wait(20)

# Launch the app.
run("explorer " + util.get_shortcut_path_by_prefix(util.start_menu, "Microsoft Teams"))
wait("teams_window.png",60)

# URL handler.
# Open the meeting link through the msteams: protocol the package registers.
# The teams.microsoft.com join page can no longer be used for this: with its
# enableWebMsteamsProtocol flag on, "Join on the Teams app" navigates to
# web+msteams:, which the package does not register, so nothing opens.
# Desktop.browse hands the URI to the Windows shell as-is, so the % escapes in
# it survive (no cmd.exe expansion).
Desktop.getDesktop().browse(URI("msteams:/l/meetup-join/19%3ameeting_MWE2YzViZDItM2NjNi00MzJjLWI3YjAtMDlkYmRmNGYzN2Jl%40thread.v2/0?context=%7b%22Tid%22%3a%2247c7235b-376c-4598-a69c-3614fd25ceed%22%2c%22Oid%22%3a%22db4f93b1-ee86-47b7-993e-f1e338809450%22%7d"))

click("meeting.png")
type(Key.F4, Key.ALT)

# Quit Teams.
click("tray_more.png")
# The tray overflow flyout re-lays out when another icon appears in it - Edge
# leaves a notification icon behind after it is closed - which moves the Teams
# icon after it has been matched, so a right-click placed from the first match
# lands on empty flyout and no context menu opens. Re-locate the icon on each
# attempt and retry until the menu is up.
for _ in range(3):
    rightClick(wait("tray_icon.png",20))
    if exists("tray_menu.png",5):
        break
click("tray_menu.png")
wait(20)

# Check if the session terminates.
util.check_running()

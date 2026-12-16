script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(50)
util.pre_test()

# Test of `turbo run`.
wait("wireshark_window.png")
util.stop_session("test")

# Install npcap
run("explorer " + os.path.join(util.desktop, "installer.exe"))
wait("npcap-agree.png")
click("npcap-agree.png")
click("npcap-install.png")
wait(30)
# click() waits for the enabled "Next >" (a greyed one does not match), so this
# also covers an install slower than 30 s.
click("npcap-next.png")
# In CI the single Next click has been dropped with the button enabled and the
# installer left on "Installation Complete" (applab run 33849047386, also seen
# on xvm 26.9.1/26.9.20). Check the outcome and re-click instead of trusting
# one blind click; the Finish click below stays the assertion.
for _ in range(3):
    if exists("npcap-finish.png", 15):
        break
    if exists("npcap-next.png", 2):
        click("npcap-next.png")
click("npcap-finish.png")

# Launch the app.
run("explorer " + os.path.join(util.start_menu, "Wireshark.lnk"))
wait("wireshark_window.png")

# Basic operations.
# 5.0 paints the welcome page behind its "Initializing dissectors" splash, so
# wireshark_window.png can match before the interface list is real (applab run
# 47157310221). Let startup finish, then double-click the match exists()
# returned rather than searching again.
wait(10)
iface = exists("blue-ethernet.png", 5) or exists("grey-ethernet.png", 5)
if iface:
    doubleClick(iface)
# menu.png is the toolbar's start/stop/restart/options group as drawn while
# a capture is running (Wireshark 5.0 icons): +13 is restart, -13 is stop.
wait("menu.png")
wait(2)
click(Pattern("menu.png").targetOffset(13,0))
# The "save before restarting?" prompt only appears when there are unsaved
# packets, so don't require it.
if exists("restart_capture.png", 10):
    click(Pattern("restart_capture.png").targetOffset(39,37))
wait(5)
click(Pattern("menu.png").targetOffset(-13,0))
status_bar = wait(Pattern("captured.png").similar(0.39))

# Wireshark 5.0 is left without keyboard focus after the capture (title text
# greyed; F1 went nowhere in applab run 47155688141), so click its status bar
# before each shortcut.
click(status_bar)
type(Key.F1)
wait("help.png")
if App("Edge").isRunning(10):
    util.close_app("Edge")
wait(5)
click(status_bar)
type(Key.F4, Key.ALT)
click(Pattern("quit.png").targetOffset(16,30))
wait(10)

# Check if the session terminates.
util.check_running()
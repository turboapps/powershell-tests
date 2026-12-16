# The tests for irfanview/irfanview-plugins and irfanview/irfanview-plugins-x64 are the same except for the shortcut.

script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

save_path = os.path.join(util.desktop, "red fox.bmp")

setAutoWaitTimeout(30)
util.pre_test()

# Test of `turbo run`.
wait("irfanview-menu.png")
wait(3)

util.stop_session("test")

# Launch the app. The desktop shortcut name comes from the image, not the test,
# and it moves: irfanview-arm64 shipped "IrfanView.lnk" when this test was
# written, "IrfanView ARM64.lnk" by 4.75, and "IrfanView.lnk" again in 4.76.
# Resolve before launching - explorer with a missing path does not fail, it
# silently opens a Documents window and the test then dies at an unrelated
# wait() further down, pointing at the wrong thing.
util.launch_shortcut("IrfanView.lnk", base=util.desktop)
wait("irfanview-menu.png")
app_window = App().focus("IrfanView") # Activate and maximize the app window.
if app_window.isValid():
    type(Key.UP, Key.WIN)
wait(3)
type("o")
wait("file-open.png")
type(os.path.join(script_path, os.pardir, "resources", "red fox.jpg") + Key.ENTER)
wait("fox-open.png")

# Test adobe plugin.
click("image-menu.png")
hover("adobe-plugin-menu.png")
click("popart-plugin.png")
wait(Pattern("effect-boxes.png").targetOffset(2,-96))
click(Pattern("effect-boxes.png").targetOffset(3,-95))
type("a", Key.CTRL)
type("25")
type(Key.TAB)
type(Key.TAB)
type("2")
type(Key.TAB)
type(Key.TAB)
type("24")
type(Key.TAB)
type(Key.TAB)
type("30")
type(Key.TAB)
type(Key.TAB)
type("0")
type(Key.TAB)
type(Key.TAB)
type("89")
type(Key.TAB)
type(Key.TAB)
type("163")
type(Key.TAB)
type(Key.TAB)
type("177")
click("ok-button.png")
wait("effect-applied.png")
type(Key.F4, Key.ALT) # Close app.
wait(10)

# Check if the session terminates.
util.check_running()
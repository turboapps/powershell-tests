script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

save_path = os.path.join(util.desktop, "red fox.jpg")

setAutoWaitTimeout(30)
util.pre_test()

# Test of `turbo run`.
wait("pdn_window.png")
util.stop_session("test")

# Launch the app.
run("explorer " + os.path.join(util.start_menu, "paint.net.lnk"))
wait("pdn_window.png")

# Basic operations.
type("o", Key.CTRL)
click("open_location.png")
paste(os.path.join(script_path, os.pardir, "resources", "red fox.jpg"))
type(Key.ENTER)
wait("loaded.png")
type("g", Key.CTRL + Key.SHIFT)
wait("processed.png")
wait(5)
type("s", Key.CTRL + Key.SHIFT)
wait("save_location.png")
paste(save_path)
type(Key.ENTER)
click(Pattern("save_ok.png").targetOffset(-40,5))

# Export might be slow.
assert(util.file_exists(save_path, 20))

# Check "help".
type(Key.F1)
wait("help_url.png")
util.close_app("Edge")
type(Key.F4, Key.ALT)
wait(10)
# Check if the session terminates. The test used to stop its own session
# here (turbo stop paintdotnet) before checking: stop it only if it outlives
# the wait.
util.end_sessions(on_linger="stop")


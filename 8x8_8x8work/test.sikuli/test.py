script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(20)
util.pre_test()

# Test of `turbo run`.
wait("8x8-login.png",60)
util.stop_session("test")

# Launch the app.
run("explorer " + util.get_shortcut_path_by_prefix(util.desktop, "8x8 Work"))

# Basic operations.
wait("8x8-login.png",60)

type(Key.F4, Key.ALT)
wait(10)

# Check if the session terminates.
# 8x8 Work does not exit when its window closes (it was killed here with
# taskkill /t): stop the session if it outlives the wait.
util.end_sessions(on_linger="stop")
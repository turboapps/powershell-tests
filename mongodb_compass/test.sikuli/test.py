# mongodb/communityserver and mongodb/compass use the same test.py script.

script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

# The test used to import the Turbo client's repos.json, which clients from 26.10
# no longer write (repo metadata moved to turbo.db), so it ships its own copy.
import_path = os.path.abspath(os.path.join(script_path, os.pardir, "resources", "import.json"))

setAutoWaitTimeout(30)
util.pre_test(no_min=True)

# Activate and maximize the app window.
app_window = App().focus("MongoDB Compass")
if app_window.isValid():
    type(Key.UP, Key.WIN)

# Test of `turbo run`.
wait("add-connection-button.png")
type("q", Key.CTRL)
wait(3)
type(Key.ENTER)
run("turbo stop test")

# Launch the app.
run("explorer " + os.path.join(util.start_menu, "MongoDB", "MongoDB Compass.lnk"))

# Activate and maximize the app window.
app_window = App().focus("MongoDB Compass")
if app_window.isValid():
    type(Key.UP, Key.WIN)

# Basic operations.
wait("add-connection-button.png")
click("add-connection-button.png")
wait("connection-name.png")
click("connection-name.png")
paste("mongotest")
# Compass 1.54.1 no longer submits the New Connection modal on ENTER from the
# Name field (App Tests run 50849184961: modal still open with Save / Save &
# Connect after ENTER), so click "Save & Connect" explicitly.
wait("save-connect.png")
click("save-connect.png")
wait("server-name.png")
click("server-name.png")
wait("create-db-button.png")
click("create-db-button.png")
wait("db-name.png")
paste("testdb")
type(Key.TAB)
paste("testcollection")
type(Key.TAB)
click("createdb.png")
wait("import-button.png")
click("import-button.png")
# Compass 1.54 no longer opens the Windows file dialog straight from Import
# data: it shows its own Import modal with an empty "Select a file..." field
# (App Tests run 49723164188, frame 024), and the native dialog only opens
# from that field.
wait("select-file.png")
click("select-file.png")
wait("file-browser.png")
click("file-browser.png")
paste(import_path)
type(Key.ENTER)
wait("import-confirm.png")
click("import-confirm.png")
wait("db-data.png")
wait(5)

# Quit the app and stop the mongoserver
type("q", Key.CTRL)
wait(3)
type(Key.ENTER)
run("turbo stop mongodbserver")
wait(20)

# Check if the session terminates.
util.check_running()
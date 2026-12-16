script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(30)
util.pre_test()

# Test of `turbo run`.
type("d", Key.WIN)
App("Azure Data Studio").focus()
wait("ads_window.png")
util.stop_session("test")

# Launch the app. This is a cold container start of an Electron app plus the
# mssql extension host, and it is the slowest step in the test: measured from
# the step frames it takes ~10 s on an idle VM but ~33 s on a loaded one, so the
# 30 s default above has no headroom and the window paints just after the wait
# gives up (App Tests run 34097578991). The wait at line 14 above does not need
# the same budget - that instance is already up from TryTurboApp -detached.
run("explorer " + os.path.join(util.start_menu, "Azure Data Studio", "Azure Data Studio.lnk"))
wait("ads_window.png", 120)

# Basic operations.
click("create_connection.png")
if exists("privacy.png"):
    click(Pattern("privacy.png").targetOffset(206,-32))
if exists("retired-msg.png"):
    click(Pattern("retired-msg.png").targetOffset(152,16))
click(Pattern("connection_type.png").targetOffset(62,20))
wait(2)
click(Pattern("connection_string.png").targetOffset(52,0))
paste("Server=localhost;Database=master;Trusted_Connection=True;")
wait(2)
type(Key.ENTER)
click("connection_trust.png")

click(Pattern("query_options.png").targetOffset(-46,2))

wait("query_window.png")
paste("CREATE DATABASE TestDB;")
wait(2)
click(Pattern("query_run.png").targetOffset(-23,0))
wait("query_result_1.png")
type("a", Key.CTRL)
type(Key.DELETE)

wait("query_window.png")
paste("""USE TestDB;
CREATE TABLE Employees (
EmployeeID INT PRIMARY KEY,
FirstName VARCHAR(50),
LastName VARCHAR(50),
Age INT)""")
wait(3)
click(Pattern("query_run.png").targetOffset(-23,0))
wait("query_result_1.png")
type("a", Key.CTRL)
type(Key.DELETE)

wait("query_window.png")
paste("""INSERT INTO Employees (EmployeeID, FirstName, LastName, Age) VALUES
(1, 'John', 'Doe', 30),
(2, 'Jane', 'Smith', 25),
(3, 'David', 'Johnson', 35)""")
wait(3)
click(Pattern("query_run.png").targetOffset(-23,0))
wait("query_result_2.png")
type("a", Key.CTRL)
type(Key.DELETE)

wait("query_window.png")
paste("SELECT * FROM Employees;")
wait(3)
click(Pattern("query_run.png").targetOffset(-23,0))
wait("query_result_3.png")

# Check "help".
click(Pattern("menu.png").targetOffset(57,0))
click("menu_help.png")
click(Pattern("open_website.png").targetOffset(-33,46))
wait("help_url.png",60)
if App("Edge").isRunning(10):
    util.close_app("Edge")
# Alt+F4 goes to whatever has focus, and after the browser is closed that is the
# vanishing Edge window or the desktop, not Azure Data Studio - the app then stays
# up and check_running below exhausts its retries on a session that never ended.
util.activate_app_window("Azure Data Studio", 30)
type(Key.F4, Key.ALT)
wait(20)
util.stop_session("sqlserver-express")

# Check if the session terminates.
util.check_running()
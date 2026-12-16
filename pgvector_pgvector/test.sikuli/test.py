script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
import json
import time
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(30)
util.pre_test()

# Read credentials from the secrets file.
credentials = util.get_credentials(os.path.join(include_path, os.pardir, "secrets.txt"))
domain = credentials.get("Domain")

# Read extra parameters from the extra.txt.
with open(os.path.join(script_path, os.pardir, "extra.txt"), "r") as file:
    extra = file.read().replace("\n", "")

# Setup.
wait("runas_password.png")
click("runas_password.png")
wait(2)
paste("password")
wait(2)
type(Key.ENTER)
# Take the keyboard from the console runas just opened, do not assume it.
#
# runas_ready.png is the child window's own "C:\Windows\System32>" prompt, so
# matching it proves the window is painted, not that it owns the keyboard. In
# App Tests run 38432578750 (job 115418620172, xvm 26.3.18.1206) the runas
# console came up unfocused: from step frame 006 on no taskbar button carries
# the blue active underline, all four pastes below were discarded, and the
# FAILED frame still shows a bare prompt with nothing echoed. postgresql_postgresql
# hit the same race and got this fix in powershell-tests PR #225; this is its twin.
util.focus_console("runas_ready.png")
paste("turbo config --domain=" + domain)
wait(2)
type(Key.ENTER)
util.console_sign_in(credentials)
wait(5)
# Wait for turbo pull xvm to finish, and check that it succeeded, before typing
# the next command.
#
# A fixed wait(10) used to stand in for the pull. In App Tests run 48884892122
# (pgvector, line 50) the pull was still running, with no output at all, 83 s
# after its Enter: the turbo try pasted behind it never echoed, and the 60 s
# wait for the container prompt ran out on a console that was still pulling.
#
# The pull has to run in this runas console: before Turbo Client 26.10 each user
# has an image repository of their own (see util.console_sign_in), so a pull run
# from the harness would not fill postgres's. --format=json makes turbo print a
# single JSON result with the exit code and its messages; it goes to a file the
# harness can read (C:\Users\Public\Documents is writable by every user) and is
# complete only once the pull has ended. 600 s is a ceiling, not a delay.
pull_result = r"C:\Users\Public\Documents\turbo-pull-xvm.json"
if os.path.exists(pull_result):
    os.remove(pull_result)
paste('turbo pull xvm --format=json > "%s"' % pull_result)
wait(2)
type(Key.ENTER)
pull_started = time.time()
pull = None
while pull is None:
    try:
        with open(pull_result) as f:
            pull = json.loads(f.read().lstrip("\xef\xbb\xbf"))[0]
    except (IOError, ValueError, IndexError):
        if time.time() - pull_started > 600:
            raise FindFailed("turbo pull xvm did not finish within 600 s")
        wait(2)
pull_exit = pull.get("result", {}).get("exitCode")
Debug.user("turbo pull xvm exited %s after %d s: %s"
           % (pull_exit, time.time() - pull_started, "; ".join(pull.get("messages", []))))
if pull_exit != 0:
    raise FindFailed("turbo pull xvm failed (exit code %s): %s"
                     % (pull_exit, "; ".join(pull.get("messages", []))))
paste('turbo try postgresql/postgresql --using=pgvector/pgvector --startup-file=cmd --working-dir=C:\pgsql --mount C:\pg-data --name="test" ' + extra)
wait(2)
type(Key.ENTER)
wait(10)
# Give the container prompt the same cold-image-pull budget as
# postgresql_postgresql (see the rationale there): turbo try may still have to
# download postgresql and pgvector. 600 s is a ceiling, not a delay.
setAutoWaitTimeout(600)
try_started = time.time()
wait("pgsql_ready.png")
Debug.user("container prompt ready %d s after turbo try" % (time.time() - try_started))
setAutoWaitTimeout(60)
click("pgsql_ready.png")
wait(2)
paste("run-postgre-sql.bat")
wait(2)
type(Key.ENTER)
wait("pgsql_db_ready.png")
type("c", Key.CTRL)
wait("pgsql_terminate_batch.png")
type("y")
type(Key.ENTER)
wait(2)
paste("cd C:\pgsql")
wait(2)
type(Key.ENTER)
wait(2)
paste("pg_ctl start")
wait(2)
type(Key.ENTER)
wait("pgsql_started.png")
type("psql")
type(Key.ENTER)
wait("pgsql_password.png")
type("postgres")
type(Key.ENTER)
wait("pgsql_console.png")

# pgsql commands and pgvector.
paste("CREATE EXTENSION vector;")
wait(2)
type(Key.ENTER)
wait("pgsql_result_1.png")
paste("CREATE TABLE items (id bigserial PRIMARY KEY, embedding vector(3));")
wait(2)
type(Key.ENTER)
wait("pgsql_result_2.png")
paste("INSERT INTO items (embedding) VALUES ('[1,2,3]'), ('[4,5,6]');")
wait(2)
type(Key.ENTER)
wait("pgsql_result_3.png")
paste("SELECT * FROM items ORDER BY embedding <-> '[3,1,2]' LIMIT 5;")
wait(2)
type(Key.ENTER)
wait("pgsql_result_4.png")

# Check if the session terminates.
type("\q")
type("c", Key.CTRL)
wait(10)
type(Key.ENTER)
wait(5)
type("exit")
type(Key.ENTER)
util.stop_session("test")
wait(20)
util.check_stopped("test")

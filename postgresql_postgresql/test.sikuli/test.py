script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import time
import util
import json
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
# matching it proves that window exists and is painted - not that it owns the
# keyboard. In App Tests run 35063730062 (xvm 26.9.48) it came up topmost but
# never took the foreground: the taskbar button carried the inactive grey pill
# rather than the blue active underline from step frame 006 onward, and every
# paste and Enter after this line was discarded. The console still held a bare
# "C:\Windows\System32>" in the FAILED frame two minutes later, with not one
# of the four commands echoed, and the test died at pgsql_ready.png having done
# nothing at all. The same run on 26.9.47 shows the blue underline from frame
# 006 on and the commands land, so this is a focus race, not a build.
#
# focus_console clicks the prompt and confirms the window came forward before
# returning, so the first paste cannot be thrown away.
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
paste('turbo try postgresql/postgresql --startup-file=cmd --working-dir=C:\pgsql --mount C:\pg-data --name="test" ' + extra)
wait(2)
type(Key.ENTER)
wait(10)
# Give the container prompt a budget that covers a cold image pull.
#
# The executor pre-pulls the image under test, but a pull it did not finish
# still lands here. Before that, nothing pre-pulled: this line then asked for
# postgresql:16 (16.4, 987 MB) plus pgvector/pgvector, so on a VM whose cache
# held neither, the whole download happened inside this wait. In App Tests run
# 35063712843 the
# FAILED frame catches it at "Pulling image postgresql:16.4 ... (55%; 544MB of
# 987MB)" when the 60 s expired; the run that passed on 2026-09-15 had the
# images cached and reached the prompt in 14 s.
#
# What varies is the per-VM pull rate, not just the cache. A sabotage run that
# forced a cold pull on a fast pool VM downloaded both images and reached the
# prompt in about 10 s - roughly 100 MB/s against the ~9 MB/s measured in
# 35063712843. A tenfold spread with a 60 s budget sitting inside it is why
# this failed intermittently rather than always.
#
# Retrying is not an option - re-issuing turbo try against an in-flight pull
# would make things worse - and there is no earlier outcome to check, so the
# budget is the lever here. 987 MB at the ~9 MB/s the failing run measured is
# ~110 s of download before pgvector, the tail of the turbo pull xvm above
# (still running 60 s after its Enter in that same run) and container startup.
# 600 s is a ceiling, not a delay: the wait returns the moment the prompt
# appears, so a warm VM still costs the same 14 s it always did.
setAutoWaitTimeout(600)
pull_started = time.time()
wait("pgsql_ready.png")
Debug.user("container prompt ready %d s after turbo try" % (time.time() - pull_started))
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

# pgsql commands. Extensions are pgvector_pgvector's to test; this test runs
# the postgresql image under test on its own. A text column prints the rows the
# same way the vector(3) column did, so pgsql_result_4.png still matches.
paste("CREATE TABLE items (id bigserial PRIMARY KEY, val text);")
wait(2)
type(Key.ENTER)
wait("pgsql_result_2.png")
paste("INSERT INTO items (val) VALUES ('[1,2,3]'), ('[4,5,6]');")
wait(2)
type(Key.ENTER)
wait("pgsql_result_3.png")
paste("SELECT * FROM items ORDER BY id;")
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

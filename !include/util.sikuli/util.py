# Common operations used in app test scripts.
from sikuli import *
import re
import shutil
import time
from java.io import File
from java.awt.image import BufferedImage
from javax.imageio import ImageIO

# Useful paths.
desktop = os.path.join((os.environ["USERPROFILE"]), "Desktop")
start_menu = os.path.join((os.environ["APPDATA"]), "Microsoft", "Windows", "Start Menu", "Programs")
# The all-users Start Menu: where a machine-wide client after 26.3.11 puts the
# shortcuts of an image it installs. Test.ps1 copies the ones InstallTurboApp's
# install adds into start_menu; an install a test makes itself (launch_adobe_cc)
# is found here by get_shortcut_path_by_prefix and launch_shortcut instead.
common_start_menu = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs")

# ---------------------------------------------------------------------------
# Per-step screenshots
# ---------------------------------------------------------------------------
# The SikuliX log records actions, not what the screen looked like, and the CI
# harness's only screenshot is taken after the test has torn everything down.
# So a passing run leaves nothing to compare a later failure against, and a
# failure shows the desktop after SikuliX gave up rather than the screen it
# gave up on. pre_test() therefore wraps the action functions (click, type,
# wait, ...) in the calling test's namespace, and in util's own, so that every
# action first saves a JPEG of the whole screen:
#
#     <Desktop>\<app>-steps\NNN-<action>-<target>.jpg   before each action
#     <Desktop>\<app>-steps\NNN-FAILED-<action>-<target>.jpg   when it raises
#
# <target> is the reference image's base name, so a frame reads as
# "007-click-zip_add". Desktop writes are host-visible under the harness's
# --isolate=merge-user (that is how the test log gets out too), and the CI
# harness (applab Invoke-AppTest.ps1) stages the folder into the
# <app>-diagnostics artifact on every verdict.
#
# Frames are JPEG (a PNG of a 1080p desktop is several MB; a JPEG is a few
# hundred KB) and capped per run. A repeat of the same action on the same
# target within a couple of seconds - an exists() polling loop - is not saved
# again; distinct steps always are, however fast they follow each other (a
# time-based limit was tried first and dropped the click after every instant
# type(Key.ENTER)). Capture is best-effort throughout: a failure to save a
# frame is logged once via Debug.user and never fails the test.

_STEP_ACTIONS = ("click", "doubleClick", "rightClick", "hover", "dragDrop",
                 "type", "paste", "wait", "exists", "find")
_STEP_REPEAT_INTERVAL = 2.0   # seconds before the same action+target is saved again
_STEP_MAX_FRAMES = 300        # hard cap per run; the FAILED frame is exempt
_step_state = {"dir": None, "n": 0, "last": 0.0, "tag": None, "warned": False}

# <Desktop>\<app>-steps, with <app> = the test's folder name (<app>\test.sikuli\test.py),
# which is the CI matrix name the harness stages by.
def _step_dir():
    if _step_state["dir"] is None:
        script = os.path.abspath(sys.argv[0])
        app = os.path.basename(os.path.dirname(os.path.dirname(script)))
        folder = os.path.join(desktop, app + "-steps")
        if not os.path.isdir(folder):
            os.makedirs(folder)
        _step_state["dir"] = folder
    return _step_state["dir"]

# Minimize a window
def minimize_app(appName):
    appToMin = App().focus(appName)
    if (appToMin.isValid(),10):
        type(Key.DOWN, Key.WIN)

# Maximize a window
def maximize_app(appName, timeout=10):
    app = App.focus(appName)
    if not app.isValid():
        print("maximize_app: could not find/focus '%s'" % appName)
        return False

    # Wait for the focused window to be available
    win = None
    end = time.time() + timeout
    while time.time() < end:
        win = App.focusedWindow()
        if win is not None and win.w > 0:
            break
        wait(0.5)
    if win is None:
        print("maximize_app: no focused window for '%s'" % appName)
        return False

    scr = SCREEN
    # A maximized window is about the size of the screen, minus the taskbar
    # only maximize a window that is not already maximized
    if win.w < scr.w - 20 or win.h < scr.h - 80:
        type(Key.UP, Key.WIN)
        wait(0.5)
    return True

# Name fragment for an action's target: reference image base name for a string
# or Pattern, the class name for a Region/Location/Match, None for text/keys.
def _step_label(target):
    if isinstance(target, basestring):
        if target.lower().endswith((".png", ".jpg")):
            return os.path.splitext(os.path.basename(target))[0]
        return None
    try:
        name = target.getFilename()
        if name:
            return os.path.splitext(os.path.basename(name))[0]
    except:
        pass
    return target.__class__.__name__.lower()

# Save one JPEG frame of the whole screen. Never raises.
def _step_capture(tag):
    try:
        failed = tag.startswith("FAILED")
        now = time.time()
        if not failed:
            if tag == _step_state["tag"] and now - _step_state["last"] < _STEP_REPEAT_INTERVAL:
                return
            if _step_state["n"] >= _STEP_MAX_FRAMES:
                if not _step_state["warned"]:
                    _step_state["warned"] = True
                    Debug.user("step screenshots: cap of %d frames reached, not saving more" % _STEP_MAX_FRAMES)
                return
        _step_state["n"] += 1
        _step_state["last"] = now
        _step_state["tag"] = tag
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", tag)[:80]
        path = os.path.join(_step_dir(), "%03d-%s.jpg" % (_step_state["n"], safe))
        # The JPEG writer rejects an image with an alpha channel; redraw as RGB.
        img = SCREEN.capture().getImage()
        rgb = BufferedImage(img.getWidth(), img.getHeight(), BufferedImage.TYPE_INT_RGB)
        g = rgb.createGraphics()
        g.drawImage(img, 0, 0, None)
        g.dispose()
        ImageIO.write(rgb, "jpg", File(path))
    except:
        if not _step_state["warned"]:
            _step_state["warned"] = True
            Debug.user("step screenshots: capture failed, frames may be missing: %s" % sys.exc_info()[1])

def _step_wrap(name, original):
    def wrapped(*args, **kwargs):
        target = args[0] if args else None
        # wait(3) / exists(2): a plain timeout, nothing on screen to name.
        skip = name in ("wait", "exists", "find") and isinstance(target, (int, long, float))
        label = None if skip else _step_label(target)
        tag = name if label is None else name + "-" + label
        if not skip:
            _step_capture(tag)
        try:
            return original(*args, **kwargs)
        except:
            # The screen at the moment the action gave up (FindFailed, focus
            # error, ...): the frame a failure investigation starts from.
            _step_capture("FAILED-" + tag)
            raise
    wrapped._step_original = original
    wrapped.__name__ = name
    return wrapped

# Replace the action functions in each namespace with capturing wrappers.
# Idempotent: re-installing (tests call reload(util)) unwraps first, so a
# function is never wrapped twice.
def _install_step_hooks(namespaces):
    for ns in namespaces:
        for name in _STEP_ACTIONS:
            fn = ns.get(name)
            if fn is None:
                continue
            original = getattr(fn, "_step_original", None) or fn
            ns[name] = _step_wrap(name, original)

# Operations before running app test.
def pre_test(no_min=False):
    # Per-step screenshots for the calling test and for util's own helpers.
    # Installed here rather than at import: every test does import + reload(util)
    # + pre_test(), and the caller's namespace is only known from the call.
    try:
        _install_step_hooks([sys._getframe(1).f_globals, globals()])
    except:
        Debug.user("step screenshots: hook install failed, no frames this run: %s" % sys.exc_info()[1])

    # Workaround for the bug that when Num-Lock is on, Key.SHIFT does not work with arrow keys: https://answers.launchpad.net/sikuli/+question/143874.
    if Env.isLockOn(Key.NUM_LOCK):
        type(Key.NUM_LOCK)

    # OneDrive shortcut should not be captured.
    assert(not os.path.exists(os.path.join(start_menu, "OneDrive (2).lnk")))

# Get credentials from secrets.txt. That secret file locates under the "resources" folder of the app script folder.
def get_credentials(path):
    credentials = {}
 
    with open(path, "r") as file:
        lines = file.readlines()
        for line in lines:
            line = line.strip()
            if not line:
                continue
            key, value = line.split(",", 1)
            credentials[key] = value

    return credentials

# Sign in the Command Prompt that has the keyboard, after the test has pasted
# `turbo config --domain=...` into it. A console started as another user
# (runas) does not share the harness's login.
#
# Only a client before 26.10 needs this: each user has an image repository of
# their own, so the console signs in and pulls for itself. Turbo Client 26.10
# shares one repository across the machine that only an administrator may
# download into (the console gets "Downloading images requires administrator
# rights"), so the executor pulls every image the console uses beforehand and
# the console never signs in - nor does it need --client-id (26.10+ only) or the
# harness's API key ticket, which would land in the step screenshots. Without
# a ClientId the client may be either generation; on 26.10 the --api-key line
# just prints an error.
def console_sign_in(credentials):
    api_key = credentials.get("APIKey")
    if credentials.get("ClientId") or not api_key:
        return
    wait(2)
    paste("turbo login --api-key=" + api_key)
    wait(2)
    type(Key.ENTER)

# The verb that installs an image: `installi` on Turbo Client 26.3.11, `install`
# on a client that has dropped `installi` (26.12.17.6 among them), whose
# `install <image> [run flags]` does what installi did. Asked of the client, as
# Test.ps1's Get-TurboImageVerbs does, and remembered for the rest of the test.
_install_verb = []
def install_verb():
    if not _install_verb:
        output = run("turbo installi --help") or ""
        removed = re.search(r"installi\b.{0,8}is not a turbo command", output)
        _install_verb.append("install" if removed else "installi")
        Debug.user("install_verb: %s" % _install_verb[0])
    return _install_verb[0]

# The Turbo Client's version as a tuple of ints, from `turbo version` (one line
# naming the client's version), or None when it cannot be read. SikuliX's run()
# puts the exit code on a line of its own first, so the first dotted number is
# the client's. Asked once and remembered for the rest of the test.
_client_version = []
def client_version():
    if not _client_version:
        found = re.search(r"\d+(?:\.\d+)+", run("turbo version") or "")
        _client_version.append(tuple(int(p) for p in found.group(0).split(".")) if found else None)
        Debug.user("client_version: %s" % (found.group(0) if found else "unreadable"))
    return _client_version[0]

# Pull xvm in the Command Prompt that has the keyboard (a runas console), and
# fail at this step if the pull fails or does not finish in 600 s.
#
# Only a client before 26.10 needs this: each user has an image repository of
# their own, so a pull run from the harness would not fill the console user's.
# Turbo Client 26.10 shares one repository across the machine, which the
# executor has already filled, and from 26.12 a console that has not signed in
# is refused the pull outright ("Please login to complete this operation",
# exit -4): App Tests run 50196119934 (pgvector_pgvector, client 26.12.18.1)
# failed here at line 77. On those clients there is nothing for the console to
# pull, so nothing is pulled. An unreadable version pulls, as before.
#
# A fixed wait(10) used to stand in for the pull. In App Tests run 48884892122
# (pgvector, line 50) the pull was still running, with no output at all, 83 s
# after its Enter: the turbo try pasted behind it never echoed, and the 60 s
# wait for the container prompt ran out on a console that was still pulling.
# --format=json makes turbo print a single JSON result with the exit code and
# its messages; it goes to a file the harness can read (C:\Users\Public\Documents
# is writable by every user) and is complete only once the pull has ended. 600 s
# is a ceiling, not a delay.
def console_pull_xvm():
    version = client_version()
    if version is not None and version >= (26, 10):
        Debug.user("console_pull_xvm: client shares the machine's image repository; not pulling in the console")
        return
    import json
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

# Launch Adobe Creative Cloud
def launch_adobe_cc(username, password):
    run('turbo ' + install_verb() + ' creativeclouddesktop --network=test --enable=usedllinjection --isolate=merge --offline')
    run("explorer " + get_shortcut_path_by_prefix(start_menu, "Adobe Creative Cloud"))
    activate_app_window("Creative Cloud Desktop",30)
    adobe_cc_login(username, password)
    wait(15)
    type("w", Key.CTRL)
    wait(5)
    closeApp("Creative Cloud Desktop")

# The password page comes in two layouts: one labels its field "Continue with
# password" (adobe_login_pass.png, click 27 px below the label), the other
# "Password" (adobe_login_pass_1.png, click the label itself). Wait up to
# `timeout` seconds for either and return (pattern to click, pattern that
# identifies the page), or None if the page never came up.
def _cc_password_page(timeout):
    if exists("adobe_login_pass.png", timeout * 3 // 5):
        wait(3)
        return Pattern("adobe_login_pass.png").targetOffset(0,27), "adobe_login_pass.png"
    if exists("adobe_login_pass_1.png", timeout * 2 // 5):
        return "adobe_login_pass_1.png", "adobe_login_pass_1.png"
    return None

# Log in for Adobe Creative Cloud.
#
# `reload_page` is the Creative Cloud Desktop dance and only that. There, the
# first render of the sign-in page does not take the keystrokes, so the helper
# clicks Cancel to make the host throw that page away and load a fresh one - and
# it does: Cancel leaves Creative Cloud Desktop sitting on a reloaded sign-in
# page (different hero image, email box focused), which is why the wait for the
# page to come back is safe there.
#
# It is not safe in an app that hosts the same page itself. Premiere Rush reads
# Cancel as "skip signing in": the sign-in window closes for good and Rush drops
# to its signed-out main window (and pops its "Creative Cloud Synced files is
# being discontinued" notice on top of it). Nothing brings the page back, so the
# 10 s wait below could not succeed, and premiererush failed on this exact line
# in every suite run that reached it - identically, six for six, since
# 2026-09-16. Those callers pass reload_page=False and sign in on the page that
# is already up.
#
# The email page is found by its "Email address" label, at similar(0.80), and
# the click goes 29 px below the label, into the box. The old reference (label
# plus the box's left edge, matched at similar(0.40)) was stale: it scored only
# 0.42-0.62 on the real page, the same as on anything else, and in Premiere
# Rush it matched the splash screen (0.40-0.43) and the empty sign-in window
# before the page rendered (0.41, its title bar). So the wait returned while
# the splash was still up and the click landed on the title bar: applab run
# 38808757196 died at find() when the splash repainted under it, run
# 38498033095 pasted the email address into a page that had not rendered yet
# (empty box, three unanswered submits), and passes only passed because the
# page focused the box by itself. The label scores 0.94 in Rush and 0.86 in
# Creative Cloud Desktop, and at most 0.73 on the splash, the empty window, a
# half-drawn page or the password page.
def adobe_cc_login(username, password, reload_page=True):
    login = Pattern("adobe_login_email.png").similar(0.80).targetOffset(0,29)
    wait(login,60)
    if reload_page:
        click("cancel-button.png")
        wait(20)
        wait(login,10)
    # Keep the box this run matched: a retry clicks the box that was found,
    # rather than searching again on a page that may have moved on under it.
    email_box = find(login).getTarget()
    click(email_box)
    wait(6)
    paste(username)
    wait(5)
    # Wait for the password page itself, not for anything shaped like a text
    # field. The email page and the password page are the same shape - a label
    # over a rounded input box - so the old reference (a "Password" crop matched
    # at similar(0.40)) also matched the EMAIL field, at 0.42-0.50. That made
    # this wait return immediately on the very page it was meant to wait past,
    # leaving the fixed wait(3) below as the only thing between the email box
    # and paste(password): when Adobe's page took longer than that to navigate,
    # the password went in after the email address, the sign-in failed, and the
    # test died many steps later on an unrelated image of whatever the app shows
    # when it is not signed in - with the password in cleartext in the
    # diagnostics artifact. The reference is now the "Continue with password"
    # label of the current page, which scores 0.98-1.00 there and 0.47-0.55 on
    # the email page, so the default similarity separates the two and this is a
    # real wait. Re-capture it if Adobe relabels the page: a stale reference is
    # what forced the 0.40 in the first place.
    #
    # The ENTER that submits the email address can be lost. applab run
    # 37868755768 (adobe_acrobatpro): the Creative Cloud window was active and
    # the email box focused before the ENTER, yet the page never submitted -
    # Continue stayed enabled, the address still sat in the box 25 s later, and
    # neither password reference appeared. This helper used to paste the
    # password regardless, straight into the email box ("Please enter an email
    # address", password in cleartext in the step frames), and the check below
    # passed vacuously because the password page had never been up. Creative
    # Cloud stayed signed out and the test died 3 minutes later at pdf_window.png
    # behind Acrobat's own "Sign in" window.
    #
    # So submit again if the page has not moved - re-activate the window, click
    # the email box (the address is still in it) and press ENTER - and never
    # type the password anywhere but the password page: if that page does not
    # come up, fail here, at the cause.
    page = None
    for attempt in range(1, 4):
        type(Key.ENTER)
        page = _cc_password_page(25)
        if page:
            break
        Debug.user("adobe_cc_login: the email page did not submit on attempt %d of 3" % attempt)
        if attempt < 3:
            activate_app_window("Creative Cloud Desktop", 30)
            wait(1)
            click(email_box)
            wait(2)
    if not page:
        _step_capture("FAILED-adobe_cc_login-no-password-page")
        raise FindFailed("adobe_cc_login: the password page never came up after 3 email submits - not typing the password")
    target, page_image = page
    click(target)
    wait(3)
    paste(password)
    wait(3)
    type(Key.ENTER)
    # Fail at the cause, not 30 steps downstream: a sign-in that worked leaves
    # the password page, a sign-in that did not keeps it up (with an error).
    # Watch the layout that actually came up - waiting for the other one to
    # vanish passes without checking anything.
    if not waitVanish(page_image,60):
        raise FindFailed("adobe_cc_login: sign-in did not complete, the password page is still up")
    if exists("adobe_login_signout_others.png",15):
        click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
        click(Pattern("adobe_login_continue.png").similar(0.80))
    if exists("adobe_login_team.png"):
        click(Pattern("adobe_login_continue.png").similar(0.80))

# Get the path of the shortcut for the apps that have different shortcut names for different versions.
# Assume there is only one match inside the folder.
# The user's Start Menu (start_menu) falls back to the all-users one.
def get_shortcut_path_by_prefix(folder_path, prefix):
    folders = [folder_path]
    if folder_path == start_menu:
        folders.append(common_start_menu)
    for folder in folders:
        files = os.listdir(folder) if os.path.isdir(folder) else []
        matching = [file for file in files if file.startswith(prefix)]
        if matching:
            return os.path.join(folder, matching[0])
    raise AssertionError("No shortcut starting with '%s' in %s" % (prefix, " or ".join(folders)))

# Launch an app from its installed shortcut, given every name it is known by.
#
# Two naming schemes are in play, and which one applies depends on the image,
# not on the test. When the captured installer created Start Menu shortcuts of
# its own (any MSI/EXE app), the client replays those, so the shortcut keeps
# the vendor's name and subfolder ("Zoom\Zoom Workplace.lnk"). When the
# installer created none (a ZIP app such as Temurin), the client synthesizes a
# single flat shortcut from the image Title ("Temurin JDK LTS ARM64.lnk").
# Passing both candidates keeps a test working under either, and across a
# rebuild that changes which one an image produces.
#
# Each candidate is relative to `base` (the Start Menu by default): a string
# for a flat shortcut, or a list of segments for one inside a subfolder.
#
# Resolve before launching, because run("explorer <missing path>") does not
# fail - Explorer silently opens a "Documents" window and the test dies later
# at an unrelated wait(), pointing at the wrong thing. Raise here instead, and
# list what is actually installed so the real name is in the log.
def launch_shortcut(*candidates, **kwargs):
    base = kwargs.get("base", start_menu)
    # The user's Start Menu falls back to the all-users one (common_start_menu).
    bases = [base, common_start_menu] if base == start_menu else [base]
    tried = []
    for root in bases:
        for candidate in candidates:
            parts = list(candidate) if isinstance(candidate, (list, tuple)) else [candidate]
            path = os.path.join(root, *parts)
            tried.append(path)
            if os.path.exists(path):
                run("explorer " + path)
                return path
    raise AssertionError(
        "No shortcut found for this app.\nTried:\n  %s\nInstalled under %s:\n  %s"
        % ("\n  ".join(tried), base, "\n  ".join(list_shortcuts(base)) or "(nothing)"))

# List the shortcuts under a folder, two levels deep, relative to it.
# Used to report what is really installed when launch_shortcut finds nothing.
def list_shortcuts(base):
    found = []
    if not os.path.exists(base):
        return found
    for entry in sorted(os.listdir(base)):
        full = os.path.join(base, entry)
        if os.path.isdir(full):
            for child in sorted(os.listdir(full)):
                found.append(os.path.join(entry, child))
        else:
            found.append(entry)
    return found

# Given a partial file name and path find the file and return the path.
# Useful for searching for a shortcut that changes names eg. PowerBI RS.
def find_file(folder_path, partial_name):
    # Check if the folder path exists.
    if not os.path.exists(folder_path):
        return None   
    # Iterate over files in the folder.
    for file_name in os.listdir(folder_path):
        # Check if the partial name is in the file name.
        if partial_name in file_name:
            # Return the full path of the first matching file.
            return os.path.join(folder_path, file_name) 
    # If no matching file is found, return None.
    return None

# Check if a file exists. It checks every 10 seconds unitl `try_limit` is reached.
def file_exists(path, try_limit):
    tried = 0
    while tried < try_limit:
        if os.path.exists(path):
            return True
        tried += 1
        time.sleep(10)
    return False

# Activate app window named (windowName) - will attempt for (numAttempts) seconds
def activate_app_window(windowName, numAttempts):
    for attempt in range(numAttempts):
        app_window = App().focus(windowName)
        if app_window.isValid():
            return True
        else:
            wait(1)

# Close the Windows firewall alert prompt.
def close_firewall_alert(wait_time = 200):
    activate_app_window("Windows Security Alert", wait_time)
    wait("firewall.png")
    click(Pattern("firewall.png").targetOffset(95,29))
# Close the Windows firewall alert prompt. Continue if not prompted after 60 seconds.
def close_firewall_alert_continue(wait_time = 200):
    activate_app_window("Windows Security Alert", wait_time)
    if exists("firewall.png"):
        click(Pattern("firewall.png").targetOffset(95,29))

# Extra turbo flags the CI harness passed to executor.ps1 as -extra (e.g.
# "--vm=<xvm> --diagnostic"). PrepareTest writes them to <app>\extra.txt so a
# test that launches turbo itself - from a Command Prompt or a subprocess rather
# than through Test.ps1's TryTurboApp/RunTurboApp - can append them to its own
# command line:
#
#     type("turbo try trillian --offline --name=trytrillian -d" + util.read_extra())
#
# Returns "" when there is no file or it is empty, otherwise the flags with a
# leading space so the call above needs no separator.
def read_extra():
    script = os.path.abspath(sys.argv[0])
    path = os.path.join(os.path.dirname(os.path.dirname(script)), "extra.txt")
    try:
        with open(path) as f:
            extra = f.read().strip()
    except IOError:
        return ""
    return (" " + extra) if extra else ""

# "try" or "run" for a launch the test issues itself. `turbo try` removes the
# session - sandbox and VM logs included - as soon as it ends, so on a diagnostic
# run (--diagnostic in the harness's -extra) the launch is made with `run` and
# the session persists until the next PrepareTest's `turbo rm -a`. Mirrors
# Test.ps1's TryTurboApp:
#
#     subprocess.Popen("turbo " + util.try_verb() + " ffmpeg/ffmpeg -n=test ..." + util.read_extra())
def try_verb():
    return "run" if "--diagnostic" in read_extra().split() else "try"

# Close the application window with its close keystroke and check that it took.
#
# `type(Key.F4, Key.ALT)` is fire-and-forget: SikuliX logs the chord as sent and
# returns, and nothing looks at whether the window went away. When the close does
# not happen the test walks on into check_running, which fails 60 s later against
# a session that is still Running - so the report points at the container
# teardown instead of at the close that never happened.
#
# App Tests run 34423171312 (proplus, Word) failed that way, as did runs
# 33949816065 and 34097555049 on a different VM build - 3 of the last 8 proplus
# failures, all three at the Word site and at no other. Every one of them shows
# the same picture: the step frame taken immediately before the keystroke and the
# failure screenshot 60 s later are the same window, same document, same Help
# pane, and Word is still the active window throughout.
#
# The reason is `refocus`. The Office apps park the keyboard focus in a surface
# that is not theirs to close: Word's F1 Help pane is a WebView2 hosted out of
# process, so while the focus is inside it Alt+F4 goes to msedgewebview2.exe,
# which ignores it and Word never sees the close at all. Whether the keystroke
# wins that race decides whether the run passes. A probe that delayed the
# keystroke until the pane had certainly settled (branch
# probe-office-swallow-first-altf4, run 34540575598) reproduced the failure on
# demand and then failed to close Word with two further Alt+F4 - once the pane
# owns the focus, no number of retries helps. Clicking back onto the
# application's own frame first does close it (branch
# probe2-office-help-pane-settled, runs 34542422854 and 34542431749, which hold
# 20 s to guarantee that state and then pass).
#
# PowerPoint does it too, and not behind a Help pane: run 34546961826 logged
# ppt_result_4.png still on screen after both Alt+F4. So `refocus` is passed at
# every site with an image that is safe to click - a cell, a slide thumbnail, a
# mail row, a datasheet row. OneNote is the exception: the only image the caller
# holds there is the Add Page button, which a click would act on, so that site
# keeps the outcome check without the click.
#
# `witness` is an image the caller has just seen on the application's window. If
# it is still on screen `grace` seconds after the keystroke the window has not
# begun to close, so try again. An application that is merely slow to quit has
# already taken the keystroke and taken its window off screen, so it returns on
# the first attempt and never reaches the retry. `prompt`, when given, is a
# dialog the close is expected to raise (a save-changes prompt): that is the
# application acting on the keystroke too, and the caller deals with the dialog.
#
# Each poll is a hooked exists(), so the successful path adds a step frame or two
# per site and a stuck close leaves a frame per look - which is the evidence the
# failure was missing in the first place.
#
# `key`, `modifier` and `label` name the keystroke. Alt+F4 is the default and is
# what every Office site uses, but an application whose quit hotkey is its own -
# vlc quits its skinned interface with Ctrl+Q, and Alt+F4 is not equivalent
# there - passes its own. `label` is only what the Debug lines are allowed to
# call the chord; SikuliX's modifier constants are unprintable characters, so it
# cannot be derived.
#
# Returns True once the application has acted. On False the caller's own
# assertion still fails, but the log now says the window never went away.
def close_window(witness, attempts=2, grace=15, poll=2, prompt=None, refocus=None,
                 key=Key.F4, modifier=Key.ALT, label="Alt+F4"):
    for attempt in range(attempts):
        if refocus:
            click(refocus)
        type(key, modifier)
        waited = 0
        while waited < grace:
            if prompt and exists(prompt, 0):
                return True
            if not exists(witness, 0):
                if attempt:
                    Debug.user("close_window: %s went away after %d %s"
                               % (witness, attempt + 1, label))
                return True
            wait(poll)
            waited += poll
        Debug.user("close_window: %s still on screen %d s after %s (attempt %d of %d)"
                   % (witness, grace, label, attempt + 1, attempts))
    return False

# ---------------------------------------------------------------------------
# Stopping sessions and checking that they ended
# ---------------------------------------------------------------------------
# Every test uses the same two calls for this:
#
#     util.stop_session(name)   stop a session the test is done with, and check
#                               that it ended
#     util.end_sessions()       check that every app session ended by itself; it
#                               is every test's last line, and is also called
#                               mid-test where the next step needs the apps gone
#
# Before these, tests used four different checks:
#   - check_running() looked only at the latest session (`turbo sessions -l`).
#   - check_stopped() took one look at a session named "test", and passed when
#     no such line was listed.
#   - end_session() stopped a lingering session and passed.
#   - foxit had its own poll.
# Tests also stopped sessions with a bare run("turbo stop ..."), which nothing
# checked. So whether a test noticed a container that outlived its app depended
# on which of them it happened to use. App Tests run 50250481160 caught two
# such containers (treesize-free, webview2-x64-beta-native) with check_running.
#
# "Every app session" is every session listed as Running except SikuliX's own:
# the harness runs this script in a `turbo run sikulixide` container, which is
# Running for as long as the test is. A shortcut launch names its session after
# the app (treesize-free, irfanview), not "test", so no fixed name would do.

# Session names and image ids that belong to the harness, not to the app under test.
_HARNESS_SESSIONS = ("sikulixide",)

# Sessions listed as Running, other than the harness's: [(id, name, line)].
#
# From `turbo sessions --format=json` (full ids, runState), falling back to the
# plain table (8-hex id prefix, which `turbo stop` also resolves) if the JSON
# cannot be read. SikuliX's run() returns the command's exit code as its own
# first line and the output after it, so the JSON has to be found inside that
# text.
def _running_sessions():
    try:
        import json
        raw = run("turbo sessions --format=json")
        start = raw.find("[")
        if start >= 0:
            found = []
            for c in json.loads(raw[start:])[0]["result"]["containers"]:
                if c.get("runState") != "Running":
                    continue
                images = " ".join(i.get("id", "") for i in (c.get("images") or []))
                if c.get("name") in _HARNESS_SESSIONS or "sikulix" in images:
                    continue
                found.append((c["id"], c.get("name") or "", "%s %s [%s] Running" % (c["id"][:8], c.get("name"), images)))
            return found
    except:
        Debug.user("sessions: JSON listing unreadable, using the table: %s" % sys.exc_info()[1])
    found = []
    for line in run("turbo sessions").splitlines():
        cols = line.split()
        if len(cols) < 2 or "Running" not in cols or not re.match(r"^[0-9a-f]{8,}$", cols[0]):
            continue
        if cols[1] in _HARNESS_SESSIONS or "sikulix" in line:
            continue
        found.append((cols[0], cols[1], line.strip()))
    return found

def _matches(session, key):
    sid, name, _ = session
    return key == name or sid.startswith(key) or key.startswith(sid)

# Stop a session the test is done with, by name or id, and check that it ended.
#
# Used wherever a test stops a session: after the `turbo try` launch the harness
# made, for a server or helper container (mongodbserver, sqlserver-express,
# telnet), and for a console app whose window stays open by design.
#
# A bare run("turbo stop test") is fire-and-forget: nothing looks at what the
# stop did. In App Tests run 48942366166 (chromium_chromium, xvm 26.12.12.1585)
# `turbo stop` printed "[FTL] Error: Could not send the stop command to session
# test#..." and returned -1, and Chromium stayed up for another 158 s. Its New
# Tab window covered every window the test opened afterwards, and the test failed
# at the end with nothing pointing at the stop. On the two passing runs of the
# same build (48942363234, 48942368692) `turbo stop test` returned 0 and Chromium
# exited 1.6 s and 2.2 s after StopContainer.
#
# The stop is issued once and never retried: a session that ignores `turbo stop`
# is a product finding, so the test fails here, naming the stop. The exit code
# alone does not decide it, because "Could not send the stop command" also shows
# up when the session had already gone away (lightroomclassic, canary); the
# session listing does. A session not listed as Running, gone, or a `run`
# session listed as Stopped, counts as ended.
def stop_session(name="test", timeout=30, poll=2):
    output = run("turbo stop " + name)
    started = time.time()
    while True:
        running = [s for s in _running_sessions() if _matches(s, name)]
        waited = int(time.time() - started)
        if not running:
            Debug.user("stop_session: %s ended %d s after turbo stop" % (name, waited))
            return
        if waited >= timeout:
            break
        time.sleep(poll)
    Debug.user("stop_session: %s still Running %d s after turbo stop\nturbo stop %s returned:\n%s"
               % (name, timeout, name, output.strip()))
    save_hang_dumps()
    raise Exception("session %s still Running %d s after `turbo stop %s`: %s"
                    % (name, timeout, name, running[0][2]))

# Check that every app session ended by itself.
#
# The app has been closed by the time this is called. A container goes away only
# once its last process has exited, so an app that leaves a helper behind after
# its window closes keeps the session Running. Wait up to `grace` seconds; on the
# runs that pass, the sessions are gone at the first poll.
#
# A session still Running after `grace`:
#   - Its processes are dumped to <Desktop>\<app>-vm-logs\hang-dumps\
#     (save_hang_dumps), then it is stopped with stop_session(), so its VM logs
#     are complete and nothing is left over for the next test.
#   - on_linger="fail" (the default): the test then fails, naming the sessions.
#   - on_linger="stop": the test passes and the log records the linger. This is
#     for the apps known to leave processes behind after a clean quit, where
#     that is the app's behaviour and not Turbo's. Acrobat Reader keeps AcroRd32,
#     the AcroCEF hosts and AdobeCollabSync alive for minutes after Ctrl+Q (App
#     Tests 34097578991: still Running after 180 s; the 09-06 diagnostic run's VM
#     log showed every process alive 366 s later). What is still Turbo's job, the
#     stop, is checked all the same, and no dumps are taken.
#
# Once every session has ended, their VM logs are complete and are wiped if the
# test launches the app again, so they are copied out now (collect_vm_logs).
#
# Returns True when every session ended by itself, False when one had to be
# stopped (on_linger="stop" only; on "fail" the test has failed by then).
def end_sessions(grace=60, on_linger="fail", delay=5):
    started = time.time()
    while True:
        running = _running_sessions()
        if not running:
            waited = int(time.time() - started)
            if waited:
                Debug.user("end_sessions: every app session ended after %d s" % waited)
            collect_vm_logs()
            return True
        if time.time() - started >= grace:
            break
        time.sleep(delay)
    listing = "\n".join(line for _, _, line in running)
    Debug.user("end_sessions: still Running %d s after the app was closed:\n%s" % (grace, listing))
    if on_linger != "stop":
        save_hang_dumps()
    for sid, _, _ in running:
        stop_session(sid)
    collect_vm_logs()
    if on_linger == "stop":
        Debug.user("end_sessions: stopped what was still Running (on_linger=\"stop\")")
        return False
    raise AssertionError("still Running %d s after the app was closed (stopped since): %s"
                         % (grace, "; ".join(line for _, _, line in running)))

# Earlier names, kept so a branch written against them still runs. They all go
# through end_sessions(); new code calls end_sessions() or stop_session().
def check_running(max_retries=12, delay=5):
    return end_sessions(grace=max_retries * delay, delay=delay)

def end_session(grace=60, delay=5):
    return end_sessions(grace=grace, on_linger="stop", delay=delay)

def check_stopped(name="test"):
    return end_sessions(grace=30)

# Write a full memory dump of every process still running in the test's containers,
# for a session that outlived its app (end_sessions) or ignored `turbo stop`
# (stop_session), to <Desktop>\<app>-vm-logs\hang-dumps\ with a process tree in
# processes.txt.
#
# The client log only says the session never ended. In App Tests run 50250481160
# (client 26.12.18.1), jamsoftware_treesize-free and
# microsoft_edgewebview2-x64-beta-native were left Running with no window on
# screen, and 15 diagnostic reruns did not reproduce it. So the next occurrence
# has to carry its own evidence: which process kept the container alive, and
# what its threads were waiting on. The dumps travel with the VM logs, which the
# CI harness uploads on every run, and not in CRASH_DUMP_DIR, whose dumps mark
# the run as a crash. Best-effort: it never changes the verdict. A second call
# in the same test adds to the same folder.
def save_hang_dumps():
    try:
        script = os.path.abspath(sys.argv[0])
        test_dir = os.path.dirname(os.path.dirname(script))
        app = os.path.basename(test_dir)
        ps1 = os.path.join(os.path.dirname(test_dir), "!include", "Save-ContainerDumps.ps1")
        out_dir = os.path.join(desktop, app + "-vm-logs", "hang-dumps")
        Debug.user("hang dump: dumping the processes still in the app sessions to %s" % out_dir)
        output = run('powershell -NoProfile -ExecutionPolicy Bypass -File "%s" -OutDir "%s"' % (ps1, out_dir))
        Debug.user("hang dump: %s" % output)
    except:
        Debug.user("hang dump: failed: %s" % sys.exc_info()[1])

# Turbo VM logs.
#
# Every container writes its VM logs to <sandbox>\logs: xcstream_0x<pid>.txt
# and xcnetwork_0x<pid>.txt always, xclog_0x<pid>.txt (the VM diagnostic log)
# when started with --diagnostic. The whole folder is collected, whatever it
# holds. The client deletes and recreates that folder every time the same
# container starts again (a relaunch from the installed shortcut, a
# file-association check), and deletes a `try` session's sandbox when it ends.
# Test.ps1's Start-VmLogLinker hard-links each log out as it is created, which
# covers both; the copies made here, from check_running(), and by Test.ps1's
# CollectVmLogs after the sikulix test returned are the fallback for a file it
# missed. All of them write the same layout,
# <Desktop>\<app>-vm-logs\<container id>\<logs tree>, which the CI harness
# (applab Invoke-AppTest.ps1) stages as the <app>-vm-logs artifact.
#
# A copy is skipped when the destination already is that file (the linker's
# hard link), is overwritten when the source is the same file grown (same first
# bytes, not smaller) and kept as <name>.1, .2, ... when a different file has
# reappeared under the same name (pid reuse across launches). Best-effort:
# never fails the test.
_vm_logs_state = {"root": None}

def collect_vm_logs():
    try:
        root = _vm_logs_sandbox_root()
        if not os.path.isdir(root):
            return
        script = os.path.abspath(sys.argv[0])
        app = os.path.basename(os.path.dirname(os.path.dirname(script)))
        dest_root = os.path.join(desktop, app + "-vm-logs")
        for cid in os.listdir(root):
            logs = os.path.join(root, cid, "logs")
            if not os.path.isdir(logs):
                continue
            for dirpath, dirnames, filenames in os.walk(logs):
                rel = os.path.relpath(dirpath, logs)
                for name in filenames:
                    src = os.path.join(dirpath, name)
                    dst = os.path.normpath(os.path.join(dest_root, cid, rel, name))
                    try:
                        _vm_logs_copy(src, dst)
                    except:
                        Debug.user("vm logs: %s not copied: %s" % (src, sys.exc_info()[1]))
    except:
        Debug.user("vm logs: collection failed: %s" % sys.exc_info()[1])

# Assert that no DLL of a natively installed app was faulted into the named
# container's sandbox.
#
# The native-app tests (microsoft_edge-x64-native and its siblings) run an app installed
# on the VM in a base container, and its DLLs should load from the native install. A
# faulted-in DLL is a copy under <sandbox>\local or roaming\modified\, eg
# local\modified\@PROGRAMFILESX86@\Microsoft\Edge\Application\<version>\oneauth.dll.
#
# `native_dirs` are paths below a modified\ root, matched as prefixes, so
# "@PROGRAMFILESX86@\Microsoft\Edge" also covers Edge Beta, EdgeWebView, EdgeCore and
# EdgeUpdate. Call after check_running(), once the session has ended.
def assert_no_faulted_dlls(native_dirs, name="test"):
    import json
    raw = run("turbo containers --format=json")
    containers = json.loads(raw[raw.find("["):])[0]["result"]["containers"]
    ids = [c["id"] for c in containers if c["name"] == name]
    assert ids, "no container named %s" % name
    prefixes = [d.lower().rstrip("\\") for d in native_dirs]
    faulted = []
    for cid in ids:
        sandbox = os.path.join(_vm_logs_sandbox_root(), cid)
        # A sandbox that is not where we look would pass with nothing scanned.
        assert os.path.isdir(sandbox), "sandbox of %s not found at %s" % (name, sandbox)
        for dirpath, dirnames, filenames in os.walk(sandbox):
            for f in filenames:
                if not f.lower().endswith(".dll"):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, f), sandbox)
                parts = rel.split(os.sep)
                if len(parts) < 3 or parts[1].lower() != "modified":
                    continue
                if [p for p in prefixes if os.sep.join(parts[2:]).lower().startswith(p)]:
                    faulted.append(rel if len(ids) == 1 else os.path.join(cid[:8], rel))
    faulted.sort()
    if faulted:
        Debug.user("assert_no_faulted_dlls: %d DLL(s) in the sandbox of %s:\n%s"
                   % (len(faulted), name, "\n".join(faulted)))
    assert not faulted, "%d native DLL(s) faulted into the sandbox of %s, eg %s" % (len(faulted), name, faulted[0] if faulted else "")

# The sandbox root the client is using, resolved once per run. `turbo config
# --reset` in PrepareTest leaves the default location; a relocated storage path
# is honoured when the client reports one.
def _vm_logs_sandbox_root():
    if _vm_logs_state["root"] is None:
        root = os.path.join(os.environ["LOCALAPPDATA"], "Turbo", "Containers", "sandboxes")
        try:
            import json
            cfg = json.loads(run("turbo config --format=json"))[0]["result"]["configuration"]
            if cfg.get("containerStoragePath"):
                root = os.path.expandvars(cfg["containerStoragePath"])
        except:
            pass
        _vm_logs_state["root"] = root
    return _vm_logs_state["root"]

def _vm_logs_copy(src, dst):
    if os.path.exists(dst):
        # Already captured: dst is Start-VmLogLinker's hard link to this very
        # file. Copying onto it would truncate the log itself.
        if _vm_logs_same_file(src, dst):
            return
        src_len = os.path.getsize(src)
        dst_len = os.path.getsize(dst)
        if src_len < dst_len or not _vm_logs_same_head(src, dst, dst_len):
            n = 1
            while os.path.exists("%s.%d" % (dst, n)):
                n += 1
            os.rename(dst, "%s.%d" % (dst, n))
        elif src_len == dst_len:
            return
    d = os.path.dirname(dst)
    if not os.path.isdir(d):
        os.makedirs(d)
    # Never written in place: the copy goes to a side file that then replaces
    # dst. Should dst be a link to src that _vm_logs_same_file failed to
    # recognise, the replace drops that name (or, while the VM holds the log
    # open without delete sharing, fails and leaves the link) - writing through
    # it would truncate the log itself.
    tmp = dst + ".partial"
    try:
        shutil.copyfile(src, tmp)
        if os.path.exists(dst):
            os.remove(dst)
        os.rename(tmp, dst)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except:
                pass

# True when both paths name one file (a hard link). Jython: java.nio compares
# the volume and file index on Windows.
def _vm_logs_same_file(a, b):
    try:
        from java.nio.file import Files, Paths
        return Files.isSameFile(Paths.get(a), Paths.get(b))
    except:
        return False

# True when the first min(512, length) bytes of both files match: the same log
# file (grown or unchanged) rather than a new launch's log under a reused name.
def _vm_logs_same_head(a, b, length):
    n = min(512, length)
    if n <= 0:
        return True
    with open(a, "rb") as fa:
        ha = fa.read(n)
    with open(b, "rb") as fb:
        hb = fb.read(n)
    return ha == hb

# Close an application by window name.
#
# SikuliX's App.close() intermittently raises IndexOutOfBoundsException when its
# internal application list is momentarily empty. That fails the test even though
# the application is running and was about to be closed anyway: it hit
# goto_gotoconnect and both tableau tests in App Tests run 33676687141, each time
# right after a help link had opened the browser, and powerbi before that. Fall
# back to taskkill for the browsers, which a test only ever closes as cleanup and
# which are safe to force-close.
_EXECUTABLES = {
    "edge": "msedge.exe",
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
}

def close_app(name):
    try:
        closeApp(name)
    except:
        executable = _EXECUTABLES.get(name.lower())
        if executable:
            run("taskkill /F /IM " + executable)

# Wait for an app to be really gone before launching it again.
#
# A quit keystroke returns as soon as the app accepts it, and the window leaves
# the screen and the taskbar well before the process tree does. Relaunching into
# that gap finds an instance that still holds its single-instance lock but can no
# longer answer, and Firefox answers with "Firefox is already running, but is not
# responding" instead of opening the page. In App Tests run 34097555049 the
# protocol launch went out 2 s after Ctrl+Shift+Q -- step frames 031 and 032 are
# both a Firefox-less desktop -- and the wait that followed timed out against
# that dialog.
#
# Both halves have to be quiet, because measured on the pool VMs they go quiet in
# either order: a probe over three runs saw the session still Running 6 s after
# the process had gone, and the process still alive while the session had already
# ended. The lock that produces the dialog belongs to the process, and the
# container teardown belongs to the session, so neither on its own is the answer.
# Both-quiet took 0-8 s across six measurements, so the default bound is well
# clear of it.
#
# Unlike check_running, which is the end-of-test assertion, this is a mid-test
# settle: an app that outlasts the bound is being slow, which is worth a log line
# and not worth failing a test that has not tested anything yet.
def wait_app_quiet(executable, max_wait=60, poll=2):
    waited = 0
    while waited <= max_wait:
        session_busy = "Running" in run("turbo sessions -l")
        process_busy = executable in run('tasklist /FI "IMAGENAME eq ' + executable + '"')
        if not session_busy and not process_busy:
            if waited:
                Debug.user("wait_app_quiet: %s went quiet after %d s" % (executable, waited))
            return True
        wait(poll)
        waited += poll
    Debug.user("wait_app_quiet: %s still had a session or a process after %d s" % (executable, max_wait))
    return False

# Wait for an application's own process to leave the process list, ignoring the
# session.
#
# wait_app_quiet() above waits for the session as well, which is the right
# question before a relaunch. It is the wrong question before a `turbo stop`:
# apps that leave a helper inside the container (Autodesk leaves
# AdskAccessService / ADPClientService / conhost) keep the session Running long
# after the application itself has exited, so wait_app_quiet() burns its whole
# budget and then logs a failure for a teardown that went perfectly.
#
# Returns the seconds waited, or -1 if the process never went away. A crash also
# takes a process off the list, so this returns on a crashed exit too - it is a
# settle, not an assertion.
def wait_process_gone(executable, max_wait=120, poll=2):
    waited = 0
    while waited <= max_wait:
        if executable not in run('tasklist /FI "IMAGENAME eq ' + executable + '"'):
            Debug.user("wait_process_gone: %s exited after %d s" % (executable, waited))
            return waited
        wait(poll)
        waited += poll
    Debug.user("wait_process_gone: %s was still running after %d s" % (executable, max_wait))
    return -1

# Paste text without racing the next clipboard write.
#
# SikuliX's paste() puts the text on the clipboard and sends Ctrl+V, then returns
# without waiting for the target application to read it. Keystrokes are queued and
# drained by the application at its own pace, while the clipboard write is
# immediate and out of band, so a following paste() can replace the clipboard
# while the previous Ctrl+V is still unprocessed and both pastes then insert the
# same string. In App Tests run 33890588162 the PowerPoint bullets came out
# "First line" / "Third line" / "Third line" and the run failed three steps later
# at an image the wrong text could never match, pointing at the wrong step.
#
# Hold after the paste so the application has drained the clipboard before the
# next call moves it on. Do not read the clipboard back to confirm the write:
# reading it from inside the sikulixide container leaves the application's
# container pasting nothing at all (verified on os-test2, where the Office
# sign-in field came up empty on every attempt).
def paste_text(text, settle=1):
    paste(text)
    wait(settle)

# Put the account address into Microsoft's account sign-in page and confirm it
# went in.
#
# The page used to be proved ready by waiting for a crop of the address field's
# placeholder text ("Email or phone"). Microsoft draws that placeholder in more
# than one way for the same page, and picks the variant per page load rather
# than per machine or per account. In App Tests run 35654098667
# (microsoft_visio-plan2-x64) the first launch drew "Email or phone" and the
# relaunch two minutes later drew "Email or phone, including Gmail and iCloud"
# in a heavier face on a lower baseline - the shared "Email or phone" prefix
# scores 0.24 against the old crop, so not even the prefix survives - and in run
# 35678863980 the relaunch drew the field with no placeholder at all, an empty
# box with a caret in it, still that way 50 s later when the wait gave up. Both
# runs died at wait("office_signin_email.png") on a page that was up, painted
# and ready to be typed into. The placeholder has now moved under the tests
# twice (PR #162 recaptured it when "Email, phone, or Skype" became "Email or
# phone"), so stop keying on it.
#
# Wait on the furniture around the field instead, which was pixel-identical
# across both variants: the "No account? Create one!" line, which appears on the
# address page and nowhere else in this flow, and the "Next" button as a second,
# independent anchor should Microsoft reword that line too. Scored over the 42
# step frames of the two runs, "No account? Create one!" reaches 0.92 on every
# address-page frame and at most 0.49 on the other 30 (the password page, the
# "Sign in to set up Office" dialog, the device-registration prompt, the app
# itself); the Next button reaches 0.98 but also 0.74 on the "Sign in to all
# apps and websites on this device?" prompt, hence the raised similarity on it -
# at the default 0.7 it would match that prompt.
#
# Then check the outcome instead of trusting it. A wait that returns the moment
# the page paints can still be a step ahead of the field taking focus, and an
# address that does not go in leaves the page exactly as it was, so the failure
# surfaces at the password step with nothing to say why. Confirm the address
# page has gone, and retype if it has not - clearing the field first, since a
# partial value left by the lost attempt would otherwise be typed into.
def office_signin_address(username, done_image=None, attempts=3, timeout=60, settle=30):
    for attempt in range(attempts):
        if done_image and exists(done_image, 0):
            return
        anchor = _office_signin_address_page(timeout)
        if attempt:
            type("a", Key.CTRL)
        paste_text(username, 2)
        type(Key.ENTER)
        if waitVanish(anchor, settle):
            return
        # The page can be on its way out while still drawn; believe the next
        # page over the anchor.
        if done_image and exists(done_image, 0):
            return
        Debug.user("office_signin_address: the address page is still up after attempt %d of %d"
                   % (attempt + 1, attempts))
    raise FindFailed("office_signin_address: the sign-in page still wants an address after %d attempts"
                     % attempts)

# The anchor proving Microsoft's sign-in page is asking for an address, returned
# so the caller can wait for that same anchor to go away.
#
# The two anchors are tried one after the other rather than polled together: a
# loop that alternates between them saves a step screenshot per look (the
# capture hook only suppresses a repeat of the same target), and a minute of
# that buries the useful frames in the diagnostics artifact.
def _office_signin_address_page(timeout, fallback_timeout=5):
    if exists("office_signin_ready.png", timeout):
        return "office_signin_ready.png"
    fallback = Pattern("office_signin_next.png").similar(0.90)
    if exists(fallback, fallback_timeout):
        return fallback
    raise FindFailed("office_signin_address: the sign-in page did not ask for an address in %d s"
                     % timeout)

# Put a path into a Windows file dialog's "File name" field, leaving it there
# for the caller to confirm.
#
# wait(field_image) only proves the dialog is painted, not that it owns the
# keyboard. In App Tests run 33849047386 (videolan_vlc-x64) the first chord sent
# to the freshly opened Open dialog lost its modifier: paste()'s Ctrl+V arrived
# as a bare "v", which the dialog took for the whole file name. So click the
# field first, which both settles the dialog and puts the caret in it, and clear
# whatever a stray keystroke may already have typed before pasting.
#
# field_image is the "File name:" label; the click reaches past it into the
# field itself.
def paste_path_in_dialog(field_image, path):
    click(Pattern(field_image).targetOffset(40, 0))
    wait(0.5)
    type("a", Key.CTRL)
    paste_text(path)

# Put a path into a Windows file dialog's "File name" field and confirm it.
#
# Pastes as paste_path_in_dialog does, then confirms and retries if the dialog
# rejects the name -- which is how a dropped modifier showed itself in run
# 33849047386: Enter raised "v - File not found" and the test died three lines
# later at an image the wrong file could never match. The error box is checked
# for only briefly because VLC's title overlay, which the next wait() matches,
# is on screen for just a few seconds after playback starts.
def open_file_in_dialog(field_image, path, error_image="file_not_found.png", attempts=3):
    for attempt in range(attempts):
        paste_path_in_dialog(field_image, path)
        type(Key.ENTER)
        if not exists(error_image, 1):
            return True
        Debug.user("open_file_in_dialog: dialog rejected the path on attempt %d of %d" % (attempt + 1, attempts))
        type(Key.ENTER)  # OK is the default button of the "File not found" box
        wait(1)
    raise FindFailed("open_file_in_dialog: the dialog rejected '%s' %d times" % (path, attempts))

# Save the page a browser is showing as "Web Page, HTML only" through its
# Save As dialog, and prove the file landed.
#
# A Save As dialog gives a dropped modifier nowhere to show itself. The field
# opens with the app's suggested name selected, so a paste() whose Ctrl is lost
# types a bare "v" over it and the page saves as "v.htm" in whatever folder the
# dialog happens to be showing -- no error box, no failed match, the save
# genuinely succeeds under the wrong name in the wrong place. In App Tests run
# 34295135821 (mozilla_firefox) it went to Downloads\v.htm and the test spent
# 200 s in file_exists waiting for a Desktop file that was never going to
# appear, then died on a bare assert that said nothing about why.
#
# So paste through paste_path_in_dialog, and then check the outcome rather than
# trusting it: if the intended file is not there, the name did not go in, and
# reopening the dialog and redoing the save is the only thing that can help.
# Escape first on a retry to clear the download panel the wrong save popped up,
# which would otherwise swallow the Ctrl+S.
#
# The type only needs setting on the first attempt. A reopened Save As dialog
# comes up on the type it was last used with -- probe frame 019 for run
# 34295135821 shows the retry's dialog already on "Web Page, HTML only" -- so a
# retry inherits the right type and must leave the list alone. Stepping into it
# again is what broke the first cut of this retry: Down is relative, so from the
# remembered entry it landed on "Text Files" and attempt 2 saved a .txt. Picking
# the entry by image instead is no better; the wanted row matches at 0.757 when
# the list opens elsewhere, and the already-selected row is drawn highlighted
# and does not match at all.
def save_page_as_html(field_image, type_image, path, result_path, attempts=3):
    for attempt in range(attempts):
        if attempt:
            type(Key.ESC)
            wait(1)
        type("s", Key.CTRL)
        wait(field_image)
        paste_path_in_dialog(field_image, path)
        if attempt == 0:
            click(Pattern(type_image).targetOffset(39, 1))
            wait(2)
            type(Key.DOWN)   # "Web Page, complete" -> "Web Page, HTML only"
            wait(2)
            type(Key.ENTER)  # commit the file type
            wait(2)
        type(Key.ENTER)      # Save
        if file_exists(result_path, 2):
            return True
        Debug.user("save_page_as_html: '%s' was not written on attempt %d of %d" % (result_path, attempt + 1, attempts))
    raise FindFailed("save_page_as_html: '%s' was never written in %d attempts" % (result_path, attempts))

# Bring a window to the front and wait for something on it, re-asserting the
# focus between polls.
#
# App().focus(name) is not reliable on its own, and it reports nothing when it
# fails. In App Tests runs 34090380526..34090412066 (ggerganov_llama-cpp) a
# single App("conhost").focus() on a minimized console restored nothing and the
# wait that followed timed out against a bare desktop -- indistinguishable, from
# the log, from the window being up but the content not printed yet. So poll
# instead of trusting one call, and re-focus each round in case another window
# takes the foreground back.
#
# Returns True as soon as the image is found, False if it never appears; the
# caller decides whether that is fatal.
def focus_and_wait(window, image, attempts=30, poll=10):
    for attempt in range(attempts):
        App(window).focus()
        if exists(image, poll):
            return True
    Debug.user("focus_and_wait: %s not found on '%s' after %d attempts" % (image, window, attempts))
    return False

# The running instances of an executable, as {pid: window title}.
#
# tasklist /V reports each process's main window title, and "N/A" for a process
# that has none, so the same call answers both "did it start" and "did it put up
# a window". A test that hands a launch to an application (Power BI's Help >
# Support starts msedge.exe itself) can tell the two failures apart with it: no
# new process means the request never reached the launch, while a new process
# with no window means the launch happened and the application did not come up.
def list_processes(executable):
    processes = {}
    for line in run('tasklist /V /FO CSV /NH /FI "IMAGENAME eq ' + executable + '"').splitlines():
        fields = re.findall(r'"([^"]*)"', line)
        if len(fields) >= 9 and fields[0].lower() == executable.lower():
            processes[fields[1]] = fields[-1]
    return processes

# Stop every running instance of an executable, gracefully if it will go.
#
# taskkill without /F asks each process's windows to close (WM_CLOSE), which is
# what closing the app by hand does and lets it save its state. A process that
# has no window, or ignores the request, is still there after `grace` seconds
# and is then terminated with /F. Returns list_processes() for whatever is left.
def stop_processes(executable, grace=20, force_grace=10, poll=2):
    running = list_processes(executable)
    if not running:
        return running
    Debug.user("stop_processes: stopping %s %s" % (executable, running))
    run("taskkill /T /IM " + executable)
    waited = 0
    while running and waited < grace:
        wait(poll)
        waited += poll
        running = list_processes(executable)
    if running:
        Debug.user("stop_processes: %s %s did not close in %d s; terminating" % (executable, sorted(running), grace))
        run("taskkill /F /T /IM " + executable)
        waited = 0
        while running and waited < force_grace:
            wait(poll)
            waited += poll
            running = list_processes(executable)
    Debug.user("stop_processes: %s left running: %s" % (executable, running or "none"))
    return running

# focus_and_wait() for a window that another application launches, which also
# records every instance of the executable that was not in `baseline` (a
# list_processes() snapshot taken before the launch) into `seen` as it goes.
# A process that starts and dies between two polls can be missed, but a crash
# of that kind leaves a WER dump that the crash-dump gate reports anyway.
def wait_launched_window(window, image, executable, baseline, seen, attempts, poll=10):
    for attempt in range(attempts):
        App(window).focus()
        if exists(image, poll):
            return True
        for pid, title in list_processes(executable).items():
            if pid not in baseline:
                seen[pid] = title
    Debug.user("wait_launched_window: %s not found on '%s' after %d attempts; new %s: %s"
               % (image, window, attempts, executable, seen or "none"))
    return False

# Drive a browser to a URL through its address bar, and prove it got there.
#
# Alt+D, the paste and Enter only reach the browser if the browser still holds
# the foreground when they are sent, and a container the test launched moments
# earlier can take it away. In App Tests run 34398082628 (opensearch_opensearch)
# the curl container's console -- started one line earlier as
#   turbo try base -n=curl ... --startup-file=cmd -- /C put.bat
# -- raised itself *after* App().focus("Edge") and covered Edge's address bar,
# so all three went to cmd.exe instead. Step frame 005 catches it mid-paste with
# that console, titled "cmd.exe @curl#0cd0d95f", on top and focused; the FAILED
# frame four lines later still shows the address bar on the previous URL.
# Padding the wait() before the focus cannot fix that -- the console's timing is
# the thing that varies -- so re-assert the focus each round and check the
# outcome instead of trusting it.
#
# One retry is normally enough: that console is transient (cmd /C exits when the
# batch does), and keystrokes that land in it are harmless -- the URL arrives at
# a prompt, Enter reports an unrecognised command, and the window closes. The
# check also covers the slower failure where the browser reaches the URL before
# the container it is reporting on has finished its work, since a page that
# renders the wrong thing fails done_image just as an unfocused browser does.
#
# Ctrl+A before the paste is belt and braces. Alt+D already selects the bar, but
# if it went astray the paste would append to whatever is sitting there rather
# than replace it. FindFailed on exhaustion keeps the suite's usual failure
# signature, as open_file_in_dialog and save_page_as_html do.
def navigate_browser(window, url, done_image, attempts=3, settle=3, timeout=30):
    for attempt in range(attempts):
        App(window).focus()
        wait(settle)
        type("d", Key.ALT)
        wait(0.5)
        type("a", Key.CTRL)
        paste_text(url)
        type(Key.ENTER)
        if exists(done_image, timeout):
            return True
        Debug.user("navigate_browser: '%s' did not reach '%s' on attempt %d of %d"
                   % (url, done_image, attempt + 1, attempts))
    raise FindFailed("navigate_browser: '%s' never loaded in %d attempts" % (url, attempts))

# Open a Windows Settings page through the Settings search box, and prove it opened.
#
# Settings does not navigate on Enter by itself. Enter activates the highlighted
# row of the search suggestion list, so it does nothing at all when that list has
# not been drawn yet, and paste() returns as soon as the clipboard is written --
# the fixed wait that used to follow it was a bet on how fast Settings renders.
# In App Tests run 34423171312 (mozilla_firefox-nl) the bet lost: step frame 026,
# taken just before the Enter, shows the box holding "Default apps" with no list
# under it, and frame 027 -- three seconds after the Enter -- shows the list
# finally opening with Settings still on its Home page.
#
# Nothing downstream noticed, which is what made it expensive. The test went on
# clicking, the page it wanted was never on screen, and the run died four lines
# later at an image that page was the only thing that could have shown. So check
# that the page actually opened and redo the search if it did not: by the retry
# the list is up, and the Enter lands on it.
#
# The anchor has to be an image that only the wanted page can show, and it has to
# be matched tightly enough that nothing else on screen can satisfy it -- the
# verification is worth nothing if a stray match elsewhere passes for the page.
# See the search-apps.png note in the firefox tests for what that costs when the
# threshold is left at the default.
#
# search_box_image is the empty box's placeholder ("Find a setting"), which stops
# matching once the box has text in it (0.99 empty, 0.58 typed in). That is why the
# Match used to be taken once up front and reused for every attempt -- and that
# reuse is what broke App Tests run 34925411368 (mozilla_firefox-esr-x64). Settings
# had not finished its entrance animation when the box was first matched, so the
# Match recorded the window 32 px below where it came to rest: all three attempts
# clicked L[476,88] while the settled box is centred on L[476,56], which is exactly
# where all 13 firefox variants that passed the same run clicked. The click landed
# in the blank band under the box.
#
# Missing is not the damaging part. Settings opens with the search box already
# focused, so the stray click took the focus away: the Ctrl+A, the paste and the
# Enter all went nowhere and the box was still empty three attempts later. Step
# frame 026 shows the box with its focus underline and a caret in it, frame 029 --
# taken after the click and the paste -- shows the underline gone and the box empty.
# A retry cannot help with any of this, because the one thing it repeats unchanged
# is the coordinate that is wrong.
#
# So re-find the box on every attempt, and find it settled: find_settled wants the
# same position three polls running, which no entrance animation lasts long enough
# to satisfy. Being findable at all means the box has to be empty first, and the
# Ctrl+A + Delete that empties it is right either way -- if the last attempt typed
# the query then the box still holds the focus and the text goes, and if the click
# missed then nothing was ever typed and the box is already empty.
#
# The up-front wait stays: it is what produces the FAILED-<image> step frame if
# Settings never opens at all, which find_settled's own raise would not.
#
# Returns the anchor's Match so the caller can click it without searching for it a
# second time.
def open_settings_page(search_box_image, query, anchor, attempts=3, timeout=20):
    type("i", Key.WIN)
    wait(search_box_image)
    for attempt in range(attempts):
        if attempt > 0:
            type("a", Key.CTRL)
            type(Key.DELETE)
        box = find_settled(search_box_image)
        click(box)
        wait(0.5)
        type("a", Key.CTRL)
        paste_text(query)
        type(Key.ENTER)
        found = exists(anchor, timeout)
        if found:
            return found
        Debug.user("open_settings_page: '%s' did not open on attempt %d of %d"
                   % (query, attempt + 1, attempts))
    raise FindFailed("open_settings_page: '%s' never opened in %d attempts" % (query, attempts))

# Give a container's console window the keyboard, and check that it took.
#
# StandardTest -> HidePowerShellWindow (Test.ps1) ends with
# Shell.Application.MinimizeAll() and an ESC keystroke, and nothing after that
# hands the container's console window the foreground. Whether it happens to own
# the keyboard when a test starts typing is a race, and on the win11-arm pool the
# nodejs arm64 tests lost it in 13 of the 15 App Tests results between 2026-09-06
# and 09-09: every keystroke went to the taskbar Search box instead, Edge opened
# on a Bing search for the run of concatenated commands, and the console sat at
# its prompt untouched until the test gave up 4 minutes later. Waiting for an
# image on the window cannot catch this - the console is visible the whole time,
# it just is not focused - which is why the wait("node-cmd-prompt.png") those
# tests already did passed and then typed into nothing.
#
# App(title).focus() is no help here either: a container console's title changes
# while the test runs (cmd.exe -> node-gyp -> cmd.exe for nodejs), and App() name
# matching on container consoles is already unreliable under xvm 26.9.x - a lone
# App("conhost").focus() restored nothing in the ggerganov_llama-cpp runs above.
# So click the window instead, located by an image the caller supplies, and then
# ask which window is actually in front before trusting it.
#
# Returns the Match that was clicked so the caller can go on using it as an
# anchor. Raises FindFailed only if the image never appears: once the window is
# on screen the click is the fix, and the confirmation is a diagnostic that must
# not itself be the reason a test fails.
def focus_console(image, attempts=10, poll=3):
    match = None
    for attempt in range(attempts):
        match = exists(image, poll)
        if match is None:
            continue
        click(match.getTarget())
        # A click in a console with QuickEdit mode on (the Windows 11 default)
        # leaves a zero-width selection anchor; ESC drops it so that it cannot
        # later grow into a selection, which would suspend the console's output.
        type(Key.ESC)
        # Let the activation land before asking what is in front, or the common
        # case - the first click works - still reads the old foreground window
        # and clicks again.
        wait(1)
        if _foreground_covers(match):
            return match
        Debug.user("focus_console: %s is on screen but another window is in front (attempt %d of %d)"
                   % (image, attempt + 1, attempts))
    if match is None:
        raise FindFailed("focus_console: %s never appeared" % image)
    Debug.user("focus_console: could not confirm focus on %s; typing anyway" % image)
    return match

# True when the foreground window's rectangle covers `region`.
#
# This only decides whether focus_console clicks again, so "cannot tell" counts
# as good enough: a SikuliX build that will not report the focused window must
# not turn into a test failure.
def _foreground_covers(region):
    try:
        win = App.focusedWindow()
    except:
        Debug.user("focus_console: cannot read the foreground window: %s" % sys.exc_info()[1])
        return True
    if win is None:
        return False
    return (win.getX() <= region.getX()
            and win.getY() <= region.getY()
            and win.getX() + win.getW() >= region.getX() + region.getW()
            and win.getY() + win.getH() >= region.getY() + region.getH())

# Locate an image only once it has stopped moving, and return that match.
#
# A find that lands mid-animation returns coordinates that are already stale by
# the time the click's mouse-down arrives, and nothing about the result says so:
# the match score is perfect, because the content is identical and only its
# position has changed.
#
# RStudio's New Project Wizard slides each page in horizontally, and the
# "Package name" field of the Create R Package page is the first thing the
# r-project_rtools / rstudio_rstudio tests look for after triggering that slide
# - every other step in the wizard has a wait() on the line before the click,
# which burns enough time for the page to come to rest, so only this one is
# exposed. In App Tests runs 34423171312, 34295135821, 34097555049 and
# 34097578991 it was found mid-slide and clicked 180-245 px right of where it
# settled (1145 / 1159 / 1173 / 1208 against a settled 963), which is outside
# the field: the caret never landed in it, the package name stayed empty and
# Create Project answered "Invalid package name ''". The x offset differed every
# run and y never did - the signature of a horizontal slide - and a run that
# happened to catch the page at rest passed.
#
# So poll until the match sits in the same place `stable` times running and hand
# the caller that one. A settle long enough to cover the animation would do the
# same job only for as long as the animation stays as short as it is today;
# asking the screen whether it has stopped moving does not have to guess.
def find_settled(image, timeout=30, stable=3, poll=0.4):
    deadline = time.time() + timeout
    where = None
    repeats = 0
    while time.time() < deadline:
        match = exists(image, 0)
        if match is None:
            where, repeats = None, 0
        else:
            here = (match.getX(), match.getY())
            repeats = repeats + 1 if here == where else 1
            where = here
            if repeats >= stable:
                return match
        wait(poll)
    raise FindFailed("find_settled: %s never held still for %.1f s" % (image, timeout))

# Click a target whose position may still be shifting, then confirm the click
# actually did something.
#
# find_settled alone closes most of the window but not all of it: it returns a
# match that has held still, and the mouse-down still arrives a few hundred ms
# later, so a one-off relayout can always fall in that last gap. Where the click
# has a visible outcome, checking for it is what makes the step reliable - and on
# a retry the page has had time to come to rest, so the second click lands.
#
# The about:preferences sidebar is the case this was written for. Firefox paints
# the sidebar with a "Firefox Labs" category and then removes it once the
# experimental-feature list resolves empty, which shifts every row below it up by
# one row height (39 px at 1080p). In App Tests run 34558812671 the firefox-x64-fr
# help row was found at y=902 and clicked 595 ms later, by which time Labs was
# gone and the row had moved to y=864: the click landed 38 px below it in empty
# sidebar space, no tab opened, and the following wait("help_page.png") spent its
# full 30 s on a page that was never going to change. The passing en variant in
# the same run had its second tab already loading in the frame after the click,
# and the passing de variant - same click coordinate - simply had not hit the
# relayout yet, so which locale loses the race is luck rather than anything about
# the locale.
def click_settled(target, done_image, attempts=3, timeout=30):
    for attempt in range(1, attempts + 1):
        click(find_settled(target, timeout))
        # The last check is a wait(), not an exists(), so that a step that is
        # really broken still fails the way an unwrapped wait would: the step
        # hook saves a FAILED-<done_image> frame - the screen the investigation
        # starts from, and what diagnosed this defect in the first place - and
        # the error carries SikuliX's own match detail. exists() returns None
        # instead of raising, which would have left neither.
        if attempt == attempts:
            wait(done_image, timeout)
            return
        if exists(done_image, timeout) is not None:
            return
        Debug.user("click_settled: %s did not reach %s on attempt %d of %d"
                   % (target, done_image, attempt, attempts))

# Click a control that is expected to disappear as a result of the click, and
# say so when it does not.
#
# click_settled is the version for a click with a visible outcome elsewhere on
# screen. This is the other shape: the button is its own witness, because acting
# on it dismisses the surface it lives on. A Send button on an open compose is
# the case this was written for - once the message goes out the compose closes
# and the button goes with it, so "still there" is exactly "the click did not
# take".
#
# The point is not the retry. It is that the step stops being unverified.
# click() reports success as soon as the mouse-down is delivered, so a click
# that lands on an unfocused or covered surface leaves the test carrying on with
# a compose still open behind it - and the outlook test would then go looking for
# the calendar, find it in the left rail, print a calendar and pass, having never
# sent the mail it claims to test.
#
# The target must be one that cannot match anything on the screen the click
# leads to, or the loop reads its own success as a failure and clicks again.
#
# Returns True once the target is gone. On False the caller's own assertion is
# what fails; the log now says how many clicks the control absorbed.
def click_until_gone(target, attempts=3, grace=15, poll=2):
    for attempt in range(attempts):
        click(target)
        waited = 0
        while waited < grace:
            if not exists(target, 0):
                if attempt:
                    Debug.user("click_until_gone: %s went away after %d clicks"
                               % (target, attempt + 1))
                return True
            wait(poll)
            waited += poll
        Debug.user("click_until_gone: %s still on screen %d s after the click "
                   "(attempt %d of %d)" % (target, grace, attempt + 1, attempts))
    return False

# Raw pixels of a screen region, for comparing the same region at two moments.
# A reference image cannot express "this counter has moved on from whatever it
# read before": the value is not known when the test is written. A snapshot taken
# at run time can.
def region_pixels(region):
    img = SCREEN.capture(region).getImage()
    w, h = img.getWidth(), img.getHeight()
    return list(img.getRGB(0, 0, w, h, None, 0, w))

# Wait for a region to differ from an earlier region_pixels() snapshot of it.
#
# Written for Outlook's "Items: N" status-bar counter: a mail the test sends to
# itself is only in the Inbox once N moves, and until then the top of the list
# is somebody else's mail (see the o365 tests). `nudge` is a key sent once after
# `nudge_after` seconds (F9 = Send/Receive All) in case delivery needs a poll.
#
# Returns True once the region changed, False when the budget ran out.
def wait_region_change(region, before, timeout=120, poll=2, nudge=None, nudge_after=30,
                       label="region"):
    start = time.time()
    nudged = False
    while True:
        elapsed = time.time() - start
        if region_pixels(region) != before:
            Debug.user("wait_region_change: %s changed after %d s" % (label, elapsed))
            return True
        if elapsed >= timeout:
            Debug.user("wait_region_change: %s unchanged after %d s" % (label, elapsed))
            return False
        if nudge and not nudged and elapsed >= nudge_after:
            Debug.user("wait_region_change: %s unchanged after %d s, nudging" % (label, elapsed))
            type(nudge)
            nudged = True
        wait(poll)

# ---------------------------------------------------------------------------
# VS Code
# ---------------------------------------------------------------------------
# The x64 and arm64 VS Code tests are the same test twice, and every helper
# below was duplicated in both. They drifted: arm64 was missing the workspace
# trust grant, the retrying file open, the trust-aware window wait, the
# session-aware relaunch, the verified extension install and the Python and
# Java run guards, which is most of what made it fail where x64 passed. One
# copy here, called from both.
#
# These live in util rather than a vscode-specific module on purpose:
# pre_test() installs the per-step screenshot hooks into the calling test's
# namespace and util's own, so a helper defined anywhere else would silently
# stop producing step frames.

# Opening a folder raises the workspace-trust modal, and without trust the C#
# Dev Kit refuses to run ("Unable to execute C# Dev Kit command. Some features
# execute code and can only run in a trusted workspace") - the window stays in
# Restricted Mode and the run produces no output at all, so no wait length can
# rescue it. Key on the button, and fall back to the Restricted Mode banner if
# the modal has already been dismissed.
def vscode_grant_workspace_trust(timeout=30):
    if exists("trust_folder_yes.png", timeout):
        click("trust_folder_yes.png")
        wait(3)
        return True
    # No modal: the folder opened straight into Restricted Mode, either because
    # VS Code remembers a previous decline or because it never prompted.
    # restricted_mode_banner.png is the *file* wording ("Trust this window") and
    # cannot match the folder banner ("Trust this folder"), so key on the Manage
    # link, which is common to both, and grant trust in the editor it opens.
    if exists("restricted_mode_manage.png", 10):
        click("restricted_mode_manage.png")
        if exists("workspace_trust_window.png", 20):
            click("workspace_trust_button.png")
            wait(5)
            if exists("workspace_trust_window.png", 3):
                type("w", Key.CTRL)   # close the Workspace Trust tab
                wait(2)
    # Trust is granted once the Restricted Mode banner is gone.
    return not exists("restricted_mode_manage.png", 5)

# The file-trust prompt only appears while the folder is still untrusted; once
# trust has been granted VS Code remembers it, so it must be optional.
def vscode_dismiss_file_trust():
    if exists("remember-checkbox.png", 5):
        click("remember-checkbox.png")
        type(Key.TAB)
        type(Key.SPACE)
        if exists("trust-continue.png", 20):
            click("trust-continue.png")

# Ctrl+O opens the file dialog, but the pasted path is intermittently swallowed:
# the autocomplete list takes the Enter and navigates into the folder instead of
# opening the file, leaving the dialog up with an empty File name box, and the
# tab wait that follows then fails. Confirm the tab actually opened and retry
# once. Paths are normalised because the dialog resolves ".." oddly.
def vscode_open_file(path, tab_image, timeout=60):
    path = os.path.normpath(path)
    for attempt in range(2):
        if not exists("open_location.png", 2):
            type("o", Key.CTRL)
            wait("open_location.png")
        wait(2)
        paste(path)
        wait(2)
        type(Key.ENTER)
        vscode_dismiss_file_trust()
        if exists(tab_image, timeout):
            return True
    return False

# turbo try -d launches VS Code detached and Windows does not always grant it
# the foreground. When it does not, the taskbar shows the VS Code button
# flashing for attention while the keyboard focus ring sits on the Start button,
# and a keystroke never reaches the app - the frames either side of the ESC
# differ by 0 px and the modal is still up.
#
# Do NOT dismiss this by clicking vscode-signin.png. That image is the modal's
# "Continue without Signing In" button, and clicking it ADVANCES the wizard to
# its "Make It Yours" theme page rather than closing it, so code_window_2 never
# matches afterwards. ESC cancels the wizard outright.
def vscode_dismiss_signin():
    for attempt in range(3):
        activate_app_window("Visual Studio Code", 3)
        type(Key.ESC)
        if not exists("vscode-signin.png", 5):
            return True
        Debug.user("vscode_dismiss_signin: the sign-in modal survived ESC "
                   "(attempt %d)" % (attempt + 1))
    return False

# Re-send the caller's close keystroke after a modal has eaten it. Editors are
# closed one at a time until the watermark shows, so a caller that sent two
# Ctrl+W does not have to know how many of them the modal actually swallowed.
def vscode_close_editors(attempts=3):
    for attempt in range(attempts):
        if exists("code_window_2.png", 5):
            return True
        type("w", Key.CTRL)
    return exists("code_window_2.png", 5)

# The C# section closes the whole workspace folder rather than an editor, so its
# recovery is Ctrl+K F, not Ctrl+W.
def vscode_close_folder():
    type("k", Key.CTRL)
    type("f")
    return exists("code_window_2.png", 5)

# C# Dev Kit now opens a "C# Doctor" editor tab by itself once the project has
# loaded, which is often after the test has already focused Program.cs. The
# Doctor tab takes the editor area, so the editor Run button (run_1.png) is not
# drawn and the run wait times out. App Tests run 47996093871 lost vscode-arm64
# this way: frame 079 shows Program.cs focused and frame 080 shows the C# Doctor
# tab active, still reading "Loading workspace information...". It then flagged
# ".NET 10.0 Missing" because it ignores the csproj's RollForward=LatestMajor;
# the program itself runs fine on the newer runtime.
#
# Wait for run_1 in slices. Between slices, if the Doctor tab is up, close it
# and put Program.cs back in front. Returns whether run_1 appeared in time.
def vscode_wait_csharp_run(run_pattern, tab_image, timeout=240, step=30):
    for attempt in range(max(1, timeout // step)):
        if exists(run_pattern, step):
            return True
        if exists("csharp-doctor-tab.png", 1):
            Debug.user("vscode_wait_csharp_run: closing the C# Doctor tab "
                       "(attempt %d)" % (attempt + 1))
            click("csharp-doctor-tab.png")
            wait(1)
            type("w", Key.CTRL)
            wait(2)
        if exists(tab_image, 5):
            click(tab_image)
            wait(3)
    return exists(run_pattern, 5)

# VS Code modals are input-modal: while one is up, keystrokes sent to the window
# are swallowed. The folder-trust dialog ("Trust Folder & Continue") can surface
# tens of seconds after a file is opened - well after vscode_open_file's own
# 20 s window on trust-continue.png has closed - so it routinely lands on top of
# the Ctrl+W a caller has just sent to close an editor.
#
# Clearing the dialog is therefore not enough on its own, which is what this
# helper used to do. The editor the caller meant to close is still open, and
# code_window_2.png is the watermark VS Code draws only in an EMPTY editor area,
# so it can never match however long the wait runs. Run 34873394316 lost the x64
# test exactly this way: frames 048 and 049 of the diagnostics artifact are
# md5-identical, the Ctrl+W between them having changed nothing at all, and the
# 60 s wait that followed was doomed before it started.
#
# So clear the dialog AND redo the keystroke it ate.
#
# The re-send is deliberately NOT conditional on having found a modal. A modal
# is only the commonest way a keystroke goes missing in this suite - an unfocused
# window loses them just as easily - and the re-send is safe either way, because
# vscode_close_editors checks for the watermark before it types anything, and
# because the only state this function accepts is "no editor open" regardless.
def vscode_wait_code_window(timeout=60, retry=vscode_close_editors):
    if exists("code_window_2.png", 10):
        return True
    # A modal, if one is up, has to go first: it is both covering the window and
    # swallowing everything sent to it.
    if exists("trust-continue.png", 3):
        Debug.user("vscode_wait_code_window: a folder-trust modal is covering "
                   "the window; clearing it")
        click("trust-continue.png")
        wait(3)
        if exists("code_window_2.png", 10):
            return True
    # Whatever the caller sent to close its editor plainly did not take effect.
    # Send it again.
    Debug.user("vscode_wait_code_window: the caller's close keystroke never "
               "took effect; re-sending it")
    if retry and retry():
        return True
    return exists("code_window_2.png", timeout)

# The extension install runs in a container whose cmd.exe crashes often enough
# to cost a run: Turbo logged "Application exited: -1073741819" (0xC0000005)
# 17 s in, and the dump was an NX execute fault at an address inside no loaded
# module. Nothing checked that return value, so the run carried on with no
# extensions and died 40 lines later on a missing Run button. merge-user puts
# container writes in the real profile - the tests already lean on that for
# hello_world.py - so the extension folders can be checked from here.
def vscode_install_extensions(turbocmd, extensions, marker="ms-python.python",
                              attempts=2):
    extensions_dir = os.path.join(os.environ["USERPROFILE"], ".vscode",
                                  "extensions")
    for attempt in range(attempts):
        run(turbocmd + extensions)
        if find_file(extensions_dir, marker):
            return True
        Debug.user("vscode_install_extensions: %s is not in %s after attempt "
                   "%d - the install container most likely crashed; retrying"
                   % (marker, extensions_dir, attempt + 1))
    return False

# Alt+F4 closes an app's window, but its Turbo session can outlive it and a
# launch that lands in that gap dies with "Failed to start application in
# already running session" on a bare desktop: the client logs "Existing session
# with same sandbox is not running" and then switches to LaunchInSession anyway,
# hangs ~36 s and gives up. Wait for the session and the process to go quiet
# first, and if the error dialog still appears, clear it and launch again.
#
# Not VS Code specific: any test that closes an app and relaunches it through
# the file association can land in the same gap.
def reopen_in_new_window(path, tab_image, executable, attempts=3):
    for attempt in range(attempts):
        # A lingering process keeps the session alive, so this closes the most
        # common part of the window. It cannot close all of it: the client can
        # have already decided the sandbox is dead while the stale session
        # record outlives the process, and only the retry below saves that case.
        wait_app_quiet(executable, 120)
        run("explorer " + path)
        # Wait for whichever lands first: the client blocks ~36 s before giving
        # up and a healthy launch beats that easily, so polling for both avoids
        # paying either timeout in the common case.
        for poll in range(60):
            if exists(tab_image, 2):
                return True
            if exists("turbo-session-error.png", 1):
                Debug.user("reopen_in_new_window: Turbo refused the launch into "
                           "a session it had already logged as not running; "
                           "clearing the error and retrying")
                click(Pattern("turbo-session-error.png").targetOffset(145, 34))
                wait(5)
                break
    return False

# Save the foreground Office document to an exact path through the classic
# Save As dialog, and prove the file landed.
#
# Ctrl+S in an Office app lands on one of TWO different surfaces, and which one
# appears varies from run to run: the modern "Save this file" mini-dialog (a
# "Choose a Location" dropdown) or the full Save As backstage (a Recent /
# Favorites / Older list). A test written for one of them does not merely fail
# on the other - in App Tests run 35002942472 the backstage appeared, the Word
# test's generic folder icon matched an unrelated OneDrive "recent folder" row
# in it, and the click opened a browse dialog into OneDrive. The step did the
# WRONG thing rather than failing cleanly, and the run died 20 s later on the
# location image with no sign of why.
#
# F12 opens the same classic Save As dialog from either state, and typing a
# full path into it makes the save independent of whatever the account's
# OneDrive folder list happens to contain.
#
# The field opens focused with the suggested name selected, so Ctrl+A + paste
# replaces it. A paste whose Ctrl is dropped types a bare "v" and the document
# saves under the wrong name with no error box at all (see save_page_as_html),
# so the outcome is checked against the path itself and the whole attempt
# retried - never trusted because the keystrokes were sent.
#
# polls is a file_exists try count, not seconds: each poll is 10 s.
def save_as_path(path, attempts=3, polls=2):
    for attempt in range(attempts):
        type(Key.F12)
        wait(2)
        type("a", Key.CTRL)
        paste_text(path)
        type(Key.ENTER)
        if file_exists(path, polls):
            return True
        Debug.user("save_as_path: '%s' has not appeared after attempt %d of %d"
                   % (path, attempt + 1, attempts))
        type(Key.ESC)   # close whatever is still open before trying again
        wait(1)
    raise FindFailed("save_as_path: '%s' never appeared after %d attempts"
                     % (path, attempts))

# Type a column of values into a spreadsheet starting at A1, and prove the sheet
# ended up the way the caller expects.
#
# The obvious "paste, ENTER, paste, ENTER" does not survive a dropped ENTER, and
# the failure is silent and confusing rather than loud: in App Tests run
# 35022917000 the ENTER after the second value never landed, so the cell stayed
# in edit mode and the NEXT paste overwrote it. The formula ended up one row high
# in A2 referring to A2, and Excel sat there with "Circular References: A2" in
# the status bar while the test waited 20 s for a result row that could no longer
# appear.
#
# Nothing here tries to detect which ENTER went missing. The whole block is
# cheap, so on a mismatch the sheet is cleared and the values are re-entered
# from A1 - Ctrl+A + Delete first, because a dropped ENTER leaves a value in a
# row the retry would not otherwise overwrite, and ESC first because the cell
# may still be in edit mode or a circular-reference warning may be up.
#
# The successful path sends exactly the keystrokes it always did and leaves the
# cursor in the same cell, so an existing result image keeps matching unchanged.
def enter_spreadsheet_column(values, result_image, attempts=3, grace=10):
    for attempt in range(attempts):
        type(Key.ESC)             # leave cell-edit mode / dismiss a warning box
        type("a", Key.CTRL)
        type(Key.DELETE)
        type(Key.HOME, Key.CTRL)  # back to A1 with the selection collapsed
        for value in values:
            paste_text(value)
            type(Key.ENTER)
        if exists(result_image, grace):
            return True
        Debug.user("enter_spreadsheet_column: %s did not appear after attempt %d of %d"
                   % (result_image, attempt + 1, attempts))
    raise FindFailed("enter_spreadsheet_column: %s never appeared after %d attempts"
                     % (result_image, attempts))

# Wait for something that only appears once a slow launch has finished, for as
# long as the launch is visibly still working.
#
# A fixed wait() budget is a guess at how long a launch takes, and it is only a
# safe guess while the launch cost is under the test's control. GIMP on ARM64 is
# the standing counter-example: its whole startup is spent on "Querying new
# Plug-ins", walking ~150 plug-in binaries and spawning a child process for each,
# and under Turbo on ARM64 that walk has been measured at 134, 157, 188, 210 and
# 224 s on runs that passed and past 300 s on the one that did not (App Tests
# 35063730062, xvm 26.9.48), against 6-40 s for the same image on x64. Nothing was
# wrong in that run - no crash dump, and the splash in the FAILED frame was down
# to file-another-rawtherapee.exe, near the end of a reverse-alphabetical walk.
# The budget here has already gone 90 -> 300, and a 600 s attempt was overtaken
# too; each new number only moves where the coin flip lands.
#
# The screen already distinguishes a slow launch from a dead one: while the splash
# is up, the app is making progress. So wait for `target` and treat every sighting
# of `busy` as permission to keep waiting, giving up as soon as neither has been
# on screen for `grace` seconds. A launch that never starts, or dies partway, now
# fails in about `grace` seconds instead of sitting out the whole budget, which is
# the half of this that a bigger number cannot buy. `timeout` remains only as a
# backstop against a splash that is itself stuck, so it is set far beyond any
# launch ever observed rather than tuned to one.
#
# Polling uses SCREEN.exists rather than the hooked exists() on purpose: two
# lookups every couple of seconds across a ten-minute wait would exhaust the run's
# step-frame budget (_STEP_MAX_FRAMES) and bury the frames that matter, and the
# two targets alternating means the repeat suppression in _step_capture would
# never fire. One frame a minute is saved instead - enough to read the splash's
# progress line afterwards, which is what made the measurements above possible -
# plus the usual FAILED frame.
def wait_while_busy(target, busy, timeout=1800, grace=120, poll=2, frame_interval=60):
    start = time.time()
    last_busy = start
    last_frame = 0.0
    tag = "wait_while_busy-" + (_step_label(target) or "target")
    while True:
        now = time.time()
        if now - last_frame >= frame_interval:
            last_frame = now
            _step_capture(tag)
        match = SCREEN.exists(target, 0)
        if match is not None:
            return match
        if SCREEN.exists(busy, 0) is not None:
            last_busy = time.time()
        elif time.time() - last_busy > grace:
            _step_capture("FAILED-" + tag)
            raise FindFailed(
                "wait_while_busy: neither %s nor %s on screen for %d s (gave up after %d s)"
                % (target, busy, grace, time.time() - start))
        if time.time() - start >= timeout:
            _step_capture("FAILED-" + tag)
            raise FindFailed("wait_while_busy: %s did not appear within %d s"
                             % (target, timeout))
        wait(poll)

# Retire any notification banner sitting in the bottom-right corner.
#
# Opening the notification centre moves the banners that are still on screen
# into its list, and Esc then puts the centre itself away, so the corner is
# clear without having to recognise each kind of toast. It also light-dismisses
# any tray flyout that happened to be open - callers that want one must reopen
# it after this returns, which is what show_tray_icon does.
def dismiss_notifications(settle=1):
    type("n", Key.WIN)
    wait(settle)
    type(Key.ESC)
    wait(settle)

# Open the system-tray overflow flyout with `icon` visible in it, and return
# that match.
#
# A Windows notification banner renders in the same bottom-right corner as the
# flyout and on top of it. In App Tests run 35063712843 a Windows Security
# "Turn on Windows Firewall" toast (x 1545-1900, y 812-1013) covered the whole
# flyout, including the Zoom tray icon that sits at its centre (1745, 996), so
# the icon the zoom tests right-click was simply not on screen - and the toast
# carries a blue Windows Security shield of its own, which zoom-systray.png
# (a blue rounded square) matched at 0.742, over SikuliX's 0.7 default. The
# right-click went to the toast, opened *its* context menu ("Turn off all
# notifications for Windows Security") and exit-zoom.png then FindFailed. The
# real icon scores 0.964-0.976 in the runs that pass, so callers should pin the
# pattern well above the banner's 0.74; this helper only handles the occlusion.
#
# Clear the corner first, then open the flyout: doing it the other way round
# closes the flyout that was just opened.
def show_tray_icon(icon, arrow="systray-arrow.png", attempts=3, settle=5):
    for attempt in range(attempts):
        match = exists(icon, 0)
        if match is not None:
            return match
        dismiss_notifications()
        if exists(arrow, 5):
            click(arrow)
            wait(settle)
        match = exists(icon, 10)
        if match is not None:
            return match
        Debug.user("show_tray_icon: %s not in the tray flyout after attempt %d of %d"
                   % (icon, attempt + 1, attempts))
    raise FindFailed("show_tray_icon: %s never appeared in the system tray after %d attempts"
                     % (icon, attempts))

# ---------------------------------------------------------------------------
# SQL Server Management Studio
# ---------------------------------------------------------------------------
# SSMS 22 opens a "What's new" document on the first launch after an install,
# which in CI is every run. It is an ordinary full-width document tab, and it
# can re-activate itself seconds after the test has already moved on into a
# query window. When it comes forward the query editor, its results pane and
# the query tab's own label all leave the screen, so every image the test is
# looking for is simply not there and no wait length can rescue it.
#
# App Tests run 35063730062 (xvm 26.9.48) died exactly that way at line 36. The
# step frame taken as wait("query_result_1.png") began already shows the
# What's new page in front of a dirty SQLQuery1 tab, the FAILED frame 30 s
# later shows the same page, and query_result_1.png scores 0.45 against both -
# absent, not a near miss. The reference image is right: the 26.9.47 sibling in
# the same sweep matched it at 0.96 one second after its own F5. The query
# document has to be brought back, not waited on for longer.
#
# query_area.png is the probe for "the query document is on screen": it is a
# crop of the active (bold, white) SQLQuery tab label plus the line-1 gutter
# under it, and it scores 0.92-0.96 while that tab is active and 0.54 once the
# What's new document covers it. query_tab.png is the same label in its
# inactive (regular weight, blue) rendering - 0.92 when the tab is buried,
# 0.67 when it is the active one - so it is what there is to click on.

# Close the What's new document before the test starts using the editor. Best
# effort by design: if it is not there, or will not close, the run proceeds
# exactly as it did before and ssms_run_query still covers the steal.
def ssms_close_whats_new(timeout=30):
    if not exists("whats_new_tab.png", timeout):
        Debug.user("ssms_close_whats_new: no What's new document to close")
        return False
    click("whats_new_tab.png")   # focus the document so Ctrl+F4 acts on it
    type(Key.F4, Key.CTRL)
    for _ in range(5):
        if not exists("whats_new_tab.png", 1):
            return True
    Debug.user("ssms_close_whats_new: What's new document did not close")
    return False

# Bring the SQLQuery document back to the front. Returns whether it is there.
def ssms_query_to_front(timeout=10):
    if exists("query_area.png", 0):
        return True
    tab = exists("query_tab.png", timeout)
    if tab is None:
        Debug.user("ssms_query_to_front: no SQLQuery tab on screen")
        return False
    click(tab)
    return exists("query_area.png", 5) is not None

# Clear the editor, ready for the next statement.
def ssms_clear_query():
    ssms_query_to_front()
    type("a", Key.CTRL)
    type(Key.DELETE)

# Type a statement into the query editor, run it with F5 and wait for its
# result image.
#
# The recovery runs in two stages because the steal can land in two places. If
# it lands after the F5 the statement has already run and its result is sitting
# behind the What's new page, so re-activating the query tab is the whole fix.
# If it lands while the statement is still being typed then the tail of it, and
# possibly the F5, went to the What's new page instead, nothing ran, and the
# editor has to be cleared and the statement re-entered. Retyping is safe in
# both orders: a statement that did run is found by the cheap check above and
# never reaches the retype, and one that did not run left nothing behind.
def ssms_run_query(sql, result_image, timeout=30):
    wait("query_area.png", timeout)
    type(sql + Key.F5)
    if exists(result_image, timeout):
        return
    Debug.user("ssms_run_query: %s did not appear in %d s - bringing the query document back"
               % (result_image, timeout))
    if ssms_query_to_front() and exists(result_image, 10):
        return
    Debug.user("ssms_run_query: re-entering the statement for %s" % result_image)
    ssms_clear_query()
    wait("query_area.png", timeout)
    type(sql + Key.F5)
    wait(result_image, timeout)

# Dismiss Google's cookie-consent prompt if it is up. Depending on where the
# runner's egress IP geolocates, google.com sometimes opens behind a
# "Before you continue" consent dialog; left up, it covers the page that later
# steps (save, print) work on. Clicks "Reject all" when it appears within
# `timeout` seconds and returns True; returns False when there is no prompt.
def dismiss_google_consent(timeout=5):
    button = exists("google_reject_all.png", timeout)
    if not button:
        return False
    Debug.user("google consent prompt found (score %.2f), clicking Reject all" % button.getScore())
    click(button)
    waitVanish("google_reject_all.png", 10)
    return True

# Open `target` (a URL or a file path) through explorer.exe with the quotes kept.
# SikuliX's run() drops the quotes from its command line, and Java adds them back
# only around an argument that contains a space. So
# run('explorer "https://www.google.com/?hl=en"') reached explorer as
# `explorer https://www.google.com/?hl=en`. Unquoted, explorer does not hand a
# URL with a query string to the default browser: it opens an empty Documents
# folder instead (App Tests runs 47388897530 and 47388925432). Java passes an
# argument that is already wrapped in quotes through as-is, so build the
# process here with the quotes in place.
#
# Jython does not expand Java varargs, so ProcessBuilder("explorer", arg) fails
# with "expected 1 args; got 2" (runs 47391812128, 47391837311). Hand it the
# command as a java.util.List instead.
def explorer_open(target):
    from java.lang import ProcessBuilder
    from java.util import ArrayList
    command = ArrayList()
    command.add("explorer")
    command.add('"' + target + '"')
    ProcessBuilder(command).start().waitFor()

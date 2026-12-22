# Import the package "util" which contains common operations.
# More information: https://sikulix-2014.readthedocs.io/en/latest/scripting.html#importing-other-sikuli-scripts-reuse-code-and-images.
script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path) # This is needed to include screenshots from "util".

# Set the default waiting time.
setAutoWaitTimeout(30)

# Operations before running individual test.
util.pre_test()

# Read credentials from the secrets file.
credentials = util.get_credentials(os.path.join(script_path, os.pardir, "resources", "secrets.txt"))
username = credentials.get("username")
password = credentials.get("password")

# The location to save a file in the test.
save_location = os.path.join(util.desktop, "Special_Offers_Deck.pdf")

# Acrobat 2026.001.21771 puts a "Set up Acrobat" onboarding modal over the first
# document view. It is never shown on the Home screen, so nothing before the
# conversion sees it, and it breaks the page check two ways at once: the modal
# dims the page behind it to about 9% brightness (the point-2-point logo region
# reads 0..28 where the reference reads 31..255) and its top edge cuts off the
# bottom 21% of the logo. point-2-point.png scores 0.34 against SikuliX' 0.7
# threshold, so the wait timed out in every App Tests run since 2026-09-01 --
# 34295135821 (xvm 26.9.26), 34295107851 (xvm 26.9.29) and the dedicated
# 34366434740 failed there pixel for pixel the same.
#
# Not a slow VM: the conversion had finished in each of them, the PDF is open
# and rendered in the failure frame. The modal has to be cleared, so no longer
# wait could have helped.
#
# get-started.png is the modal's heading and matches it at 0.9998, so finding it
# was never the problem -- dismissing it is. The three ESC presses this test
# already had were never reached (it died at the conversion check every time),
# so ESC has never been shown to close this modal. Click its X instead, 391 px
# right and 33 px above the centre of the heading match, and confirm the modal
# is gone; keep ESC only as the fallback.
def dismiss_setup_acrobat(timeout=1):
    m = exists("get-started.png", timeout)
    if not m:
        return False
    click(m.getTarget().offset(391, -33))
    for _ in range(10):
        wait(1)
        if not exists("get-started.png", 0.5):
            return True
    # The X was missed - the modal moved, or the click landed on the dimmed
    # page instead. Try the keyboard before giving up on it.
    type(Key.ESC)
    wait(2)
    if exists("get-started.png", 0.5):
        Debug.user("dismiss_setup_acrobat: modal still on screen after X and ESC")
    return True

# Wait for the converted page, clearing the onboarding modal whenever it turns
# up. The modal appears with the document view, which lands somewhere inside the
# conversion wait, so poll for both rather than dismissing once up front. The
# last attempt falls through to a plain wait() so a real failure still raises the
# usual FindFailed on point-2-point.png and leaves the standard FAILED step frame
# to investigate from.
#
# The page can be drawn at two sizes. When Acrobat opens its "Ask AI Assistant"
# side pane (~400 px on the right), it rescales the page to 0.926, and
# point-2-point.png then scores only 0.69, under the 0.7 threshold.
# App Tests run 50849184961 (2026-12-21) failed at the last reopen this way:
# the PDF was open and fully rendered, with the pane and the "long document ...
# View Summary" banner. point-2-point-ai-pane.png is the same logo cut from that
# FAILED frame (583,206 351x101). It scores 0.99 or more on pane-open frames and
# 0.29-0.34 on the desktop, Home and the conversion dialog. The close step below
# already anchors on the tab for the same reason (#322).
def wait_page_rendered(attempts=12, poll=10):
    for _ in range(attempts):
        dismiss_setup_acrobat()
        if exists("point-2-point.png", poll):
            return
        if exists("point-2-point-ai-pane.png", 0):
            return
    if exists("point-2-point-ai-pane.png", 0):
        return
    wait("point-2-point.png", 5)


# Alt+F4 closes Acrobat's window, but the container session outlives it: the
# session's root `turbo run` only reports "Application exited" seconds later, and
# the session is torn down at that point. Reopening the PDF inside that window is
# fatal - `turbo execute` finds the session still listed, logs
#   Existing session with policy: "Default"
#   Existing session with different args, switching to LaunchInSession
# and returns 0, but the Acrobat it just started dies with the session moments
# later. Run 34421003089 attached at 17:45:23 and the root app exited at 17:45:26,
# and the screen then stayed pixel-identical (mean frame diff 0.00) for the whole
# 120 s wait - no window, no error. Run 34421011469 did the same LaunchInSession
# but had 42 s before its root app exited, so it survived. It is a race with the
# teardown, not a slow launch, which is why widening the wait to 120 s in #195
# changed nothing.
#
# So let the session finish dying before relaunching; the reopen then starts a
# fresh container. Returns False rather than asserting - the page wait that
# follows stays the assertion, and a session that never clears should show up
# there with a screenshot rather than here.
def wait_session_gone(attempts=20, delay=3):
    for _ in range(attempts):
        if "Running" not in run("turbo sessions -l"):
            return True
        wait(delay)
    Debug.user("wait_session_gone: a session is still Running after %d s" % (attempts * delay))
    return False

# Login to Adobe Creative Cloud Desktop
util.launch_adobe_cc(username, password)

# Test turbo run
run("explorer " + os.path.join(util.start_menu,"System Tools","Command Prompt.lnk"))
wait(5)
# Run 34420994008 lost this paste outright: the prompt is empty in the step frame
# before the paste and still empty before the Enter, and the console shows two
# bare prompts 120 s later - so the window had the keyboard (it took the Enter)
# but Ctrl+V never produced anything, and the text never arrived at all. Pressing
# Enter on the empty line then leaves the container unstarted and the test waits
# out the launch it never asked for.
#
# So check the command is on the prompt before submitting it, and re-send it if
# not. Esc clears cmd's input line first, so a retry - including one caused by
# this image going stale - can only ever leave a single copy of the command on
# the line. The wait for the app below stays the assertion.
turbo_run = ('turbo run acrobatpro --using=isolate-edge-wc,creativeclouddesktop'
             ' --offline --enable=disablefontpreload --name=test' + util.read_extra())
for attempt in range(3):
    type(Key.ESC)
    util.paste_text(turbo_run, 2)
    if exists("turbo-run-pasted.png", 2):
        break
    Debug.user("turbo run: the paste did not reach the prompt on attempt %d of 3" % (attempt + 1))
type(Key.ENTER)
if exists("adobe_login_signout_others.png",60):
    click(Pattern("adobe_login_signout_others.png").targetOffset(2,55))
    click(Pattern("adobe_login_continue.png").similar(0.80))
if exists("adobe_login_team.png",10):
    click(Pattern("adobe_login_continue.png").similar(0.80))
# The turbo run keeps this console in the foreground, and Acrobat does not
# reliably raise itself above it. pdf_window.png anchors on the window's top-left
# chrome at (6,4) 191x73, and in run 34529738531 the Command Prompt covered
# (52,52)-(1165,680) - so the bottom of the match region was behind the console
# and the wait timed out with Acrobat plainly up: the FAILED frame shows the
# command's full output ("Using VM 26.9.29.1055 ... Running new session
# test#f15a37e2") and the Acrobat window behind the console. Whether Acrobat wins
# the z-order race is chance, which is why this is not a budget - #197 already
# established that widening this wait changes nothing.
#
# So raise Acrobat before looking for it. focus() on a name that matches nothing
# is a no-op, so the worst case is the behaviour this replaces; the plain wait()
# below is still the assertion and still leaves the usual FAILED frame.
if not util.focus_and_wait("Acrobat", "pdf_window.png", attempts=6, poll=5):
    wait("pdf_window.png", 5)
run("turbo stop test")
closeApp("Command Prompt")

# Launch the app by Start menu shortcut.
run("explorer " + os.path.join(util.start_menu, "Adobe Acrobat Pro.lnk"))

# Basic operations.
# The window can arrive just past 60 s. Validation run 34412874934 gave up here
# and its FAILED frame already shows Acrobat: pdf_window.png scores 0.3542 when
# the wait starts and 0.9493 the moment it expires. Only this launch is widened -
# 120 s was tried at the first launch and at both reopens too and changed nothing
# there, because those failures are not slow launches (see runs 34420994008 and
# 34421003089).
# SikuliX's click() has no timeout argument: click(img, 120) passes 120 as the
# key-modifier mask and searches with the 30 s ambient timeout, so this launch
# never had 120 s. Runs 38442358723 and 38478061227 gave up ~30 s after the
# Start-menu launch with Acrobat's Home screen up in the FAILED frame ("seen at
# (6, 4) with 0.97"). Wait first, then click.
wait("pdf_window.png", 120)
click("pdf_window.png")
wait(5)
type(" ", Key.ALT)   # open system menu
wait(2)
type("x")            # maximize
wait(3)
wait("see-all-tools.png")
# Run 38808757196 lost this click: Acrobat went "Not Responding" just after the
# maximize, the click landed on the ghost window Windows paints over a hung app,
# and ghost windows drop clicks. The step frame right after the click shows the
# "(Not Responding)" caption. Acrobat came back within the 30 s wait, but on the
# Home page with no All tools pane, so create-a-pdf.png never appeared.
# So check that the pane opened, and click again if it did not. create-a-pdf.png
# does not match the Home page tile (0.30), so it only matches the open pane.
for attempt in range(3):
    if attempt and exists("create-a-pdf.png", 0):
        break
    click("see-all-tools.png")
    if exists("create-a-pdf.png", 20):
        break
    Debug.user("See all tools: the All tools pane did not open on attempt %d of 3" % (attempt + 1))
click("create-a-pdf.png")
wait("create-pdf-doc-icon.png")
click("create-pdf-doc-icon.png")
wait("create_file_location.png")
# App Tests run 40982316528 (2026-10-30) lost this paste's Ctrl: the step frame
# before the paste shows the Open dialog still populating (blank navigation
# pane), the frame before the Enter shows File name "v", and Enter raised
# "v - File not found". The test then clicked Create behind that box and spent
# two minutes in wait_page_rendered() failing on point-2-point.png with nothing
# pointing at the dialog. Same race as powerbi in run 38988963564: a freshly
# opened comdlg does not yet own the keyboard. open_file_in_dialog clicks into
# the field, clears it and pastes; attempts=1 so a rejected name fails right here
# at the dialog instead of being retried.
util.open_file_in_dialog("create_file_location.png",
                         os.path.join(script_path, os.pardir, "resources", "get-started-acrobat-dc", "Special_Offers_Deck.pptx"),
                         attempts=1)
wait(5)
wait("create-button.png",120)
click("create-button.png")
wait_page_rendered()
type("s", Key.CTRL + Key.SHIFT)
wait("save_file_location.png")
# Same dropped-Ctrl race as the Open dialog above. Here it would be silent: a
# bare "v" replaces the suggested name and Acrobat saves v.pdf wherever the
# dialog points, so click into the field and clear it before pasting.
util.paste_path_in_dialog("save_file_location.png", save_location)
wait(2)
type(Key.ENTER)
wait(5)
type("p", Key.CTRL)
wait("blue-print-button.png")
type(Key.ESC)
wait(3)
type(Key.F4, Key.ALT)
wait_session_gone()

run("explorer " + save_location)
wait("default_dialog.png")
click("default_acrobat_pro.png")
click("default_always.png")
wait_page_rendered(3)
type(Key.F4, Key.ALT)
wait_session_gone()

run("explorer " + save_location)
wait_page_rendered(3)

# Check the "help" of the app.
type(Key.F1)
# Edge has to cold-start and fetch helpx.adobe.com, which does not fit the 30 s
# ambient timeout. Run 34539270110 gave up here with the page already up: the
# FAILED frame scores 0.9210 against help_url.png (0.3822 when the wait started),
# i.e. it landed just past the deadline. Same shape as the keeper help wait and
# the opensearch green-open wait, so use the same helper - it also brings Edge to
# the front, which the close_app below then acts on.
if not util.focus_and_wait("Edge", "help_url.png", attempts=9, poll=10):
    wait("help_url.png", 5)
util.close_app("Edge")
# closeApp only asks Edge to close and returns before its window is gone, and
# Edge is the foreground window until it is. In App Tests run 38432578750 the
# step frame taken right before the Alt+F4 below still shows the help page in
# front, so the Alt+F4 closed Edge instead of Acrobat, Acrobat stayed up with the
# document open, and the run failed 90 s later in check_running ("still Running
# after 60 s") with nothing pointing at the cause. Wait for the help page to be
# gone - force it if Edge ignored the request.
if not waitVanish("help_url.png", 20):
    Debug.user("help page still up 20 s after closeApp('Edge'); killing msedge.exe")
    run("taskkill /F /IM msedge.exe")
    if not waitVanish("help_url.png", 20):
        raise FindFailed("Edge help page still in front after closeApp and taskkill")

# With Edge gone, Acrobat's document is on top but the keyboard does not
# necessarily go back to its main window: validation run 38442347572 had the help
# page gone and only Acrobat on screen in the frame before the Alt+F4 (after an
# App("Acrobat").focus(), which can pick another of Acrobat's top-level windows),
# and Acrobat still ignored the keystroke. Click the page to activate the main
# window, then check the document actually went away, so a lost close fails here
# instead of 90 s later in check_running.
#
# Anchor on the document's tab, not on the page. From 2026-11-06 Acrobat
# sometimes opens its "Ask AI Assistant" side pane on this second view of the
# document (3 of 4 App Tests passes: 42303157923, 42303167629, 42303187524). The
# pane takes ~400 px on the right and Acrobat rescales the page to fit, so the
# logo is drawn smaller than point-2-point.png and the click raised FindFailed -
# "seen at (912, 153) with 1.00" is SikuliX' cached lastSeen from the earlier
# view, not a live match. The tab title stays the same size wherever the panes
# are (pdf-tab.png scores 1.00 with the pane open, 0.95 on the plain view, and
# <= 0.41 once Acrobat is gone). The click is on the title, well clear of the
# tab's close button. Move the mouse off the tab before Alt+F4 so the hover
# highlight cannot change what waitVanish compares against.
def close_acrobat(attempts=3):
    for attempt in range(attempts):
        click("pdf-tab.png")
        wait(2)
        hover(Location(960, 600))
        type(Key.F4, Key.ALT)
        if waitVanish("pdf-tab.png", 20):
            if attempt:
                Debug.user("close_acrobat: Acrobat closed on attempt %d" % (attempt + 1))
            return
        Debug.user("close_acrobat: document still up 20 s after Alt+F4 (attempt %d)" % (attempt + 1))
    raise FindFailed("close_acrobat: Acrobat ignored Alt+F4 %d times" % attempts)

close_acrobat()
wait(30)

# Check if the session terminates after closing the app.
util.check_running()
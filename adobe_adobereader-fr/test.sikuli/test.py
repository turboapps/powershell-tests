# The tests for adobe/adobereader and adobe/adobereader-x64 are almost the same except for the shortcut path.

script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
import time
reload(util)
addImagePath(include_path)

save_location = os.path.join(util.desktop, "test.pdf")
# Remove a leftover from a previous run: an existing file triggers an
# overwrite-confirmation in the Save As dialog that the script does not handle.
if os.path.exists(save_location):
    os.remove(save_location)

setAutoWaitTimeout(30)
util.pre_test()

# Reader 26.001+ opens an AI panel over documents at unpredictable times; its
# prompt box swallows keystrokes (save/print/help shortcuts). The panel header
# reads "Ask AI Assistant" at first and flips to "Generative summary" once
# Reader starts summarizing the open file, sometimes within a second of
# appearing. Both headers share the close-button geometry (148x24 captures,
# close button 64 px left of center), so one offset serves both.
# ai_summary_close.png is only captured for some locales; missing captures
# are skipped so the helper degrades to the assistant-header check.
AI_PANEL_HEADERS = [img for img in ("ai_assistant_close.png", "ai_summary_close.png")
                    if os.path.exists(os.path.join(script_path, img))]

def find_ai_panel(timeout):
    for img in AI_PANEL_HEADERS:
        m = exists(img, timeout)
        if m:
            return m
    return None

# Close the AI panel whenever it is present before keyboard-driven steps.
# Click the match that was actually seen instead of re-searching by image: a
# re-search races the header flip and throws FindFailed on a panel that is
# still open.
def dismiss_ai_assistant():
    m = find_ai_panel(3)
    if not m:
        return
    click(m.getTarget().offset(-64, 0))
    for _ in range(10):
        wait(1)
        if not find_ai_panel(0.5):
            break
    wait(1)

# Reader (free) shows an "Unlock premium tools" upsell modal at random
# moments; it is web content, so its ADOBE ACROBAT header is the same in every
# locale. Close it via its window X (fixed offset from the header) when seen.
def dismiss_upsell():
    m = exists("upsell_acrobat.png", 1)
    if m:
        click(m.getTarget().offset(722, -69))
        wait(2)

# Keyboard shortcuts only reach Reader while its main window is active; other
# top-level windows (sign-in host, Explorer, coach marks) can take the focus
# between steps, and Reader hides its floating tool strip when that happens.
# Click an empty stretch of the title bar (right of the Create button, left of
# the help icon in every locale) to make the main window active again.
def focus_reader():
    bar = exists("reader_opened.png", 5)
    if bar:
        click(bar.getTarget().offset(500, 0))
        wait(1)

# Reader's toolbar is not visible while another window covers it, and then
# focus_reader() cannot click anything: F1 went to that window instead and
# Edge answered it with its own help page. Close whatever is on top until
# Reader's toolbar is reachable again.
def ensure_reader_front(attempts=3):
    for _ in range(attempts):
        focus_reader()
        if exists("reader_opened.png", 2):
            return True
        type(Key.F4, Key.ALT)
        wait(2)
    return False

# The 32-bit Reader offers an upgrade to the 64-bit build in a modal that can
# appear minutes after a document was opened, not only right after launch.
# The two buttons are right-aligned at fixed positions in every locale, so the
# capture is the boundary between the outlined "remind me later" button and
# the blue "yes" button; "remind me later" is 74 px to the left of it.
#
# The capture also matches the tools rail at the left edge of Reader's window
# (its outlined border next to the blue Select tool), and with the window near
# the left of the screen the offset then lands off the screen: App Tests
# 38684125927 (-de) logged "[error] Location: outside any screen (-29, 158)"
# there, which failed a run that passed every step. A target off the screen
# cannot be the prompt's button, so skip it.
def dismiss_upgrade_prompt(timeout=1):
    m = exists("upgrade-to-64.png", timeout)
    if m:
        target = m.getTarget().offset(-74, 0)
        if not SCREEN.contains(target):
            return
        click(target)
        wait(2)

# Reader's window can take a long time to come up when the shell association
# starts it cold, and modals (the 64-bit upgrade prompt, the premium upsell)
# land on top of it while it does. Keep clearing them while waiting instead of
# waiting once and failing on whatever happened to be in the way.
def wait_reader_window(timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if exists("reader_opened.png", 3):
            return True
        dismiss_upgrade_prompt()
        dismiss_upsell()
    return False

# The help page opens in Edge at a localized URL (helpx.adobe.com/<lang>/...),
# so the browser is recognised by the address-bar prefix that every locale
# shares. SikuliX's App("Edge") is not usable for this: matched by process
# name it also hits the msedgewebview2 runtime behind Reader's sign-in and AI
# panes (closing that killed the sign-in dialog), and App("Microsoft Edge")
# did not resolve the browser window at all. Closing goes through the window
# itself: click the address bar to focus Edge, then Alt+F4.
def help_browser():
    return exists("help_url_prefix.png", 1)

# On a localized help page Edge opens a "Translate page from ...?" bubble that
# takes the keyboard focus, and then Alt+F4 and Ctrl+Shift+W only close the
# bubble: App Tests 37392493739 (-es) left the help window over Reader, Sign in
# was never found behind it, and the test failed at the sign-in assert. Escape
# clears such a bubble (and is a no-op in the address bar), and the window is
# looked for again after every attempt instead of being assumed closed.
def close_help_browser():
    if not exists("help_url_prefix.png", 10):
        return
    for _ in range(3):
        bar = exists("help_url_prefix.png", 2)
        if not bar:
            return
        click(bar)
        wait(1)
        type(Key.ESC)
        wait(1)
        type(Key.F4, Key.ALT)
        wait(3)
        if not exists("help_url_prefix.png", 2):
            return
        type(Key.ESC)
        type("w", Key.CTRL + Key.SHIFT)
        wait(3)
    if exists("help_url_prefix.png", 2):
        Debug.user("close_help_browser: the help window is still open after 3 attempts")

# Read credentials from the secrets file.
credentials = util.get_credentials(os.path.join(script_path, os.pardir, "resources", "secrets.txt"))
username = credentials.get("username")
password = credentials.get("password")

# Test of `turbo run`.
wait("pdf_example.png",90)
util.stop_session("test")

# Launch the app.
run("explorer " + os.path.join(util.start_menu, "Acrobat Reader.lnk"))
wait("pdf_example.png",90)

# Basic operations.
# Reader's home view keeps rendering for a while after pdf_example.png shows,
# and a Ctrl+O sent then is dropped: App Tests 38775114983 (-x64) sat on the
# home view for the whole 60 s wait with no Open dialog. Send it again until
# the dialog comes up.
for _ in range(4):
    type("o", Key.CTRL)
    if exists("open-file.png", 15):
        break
wait("open-file.png", 5)
click("open-file.png")
document = os.path.join(script_path, os.pardir, "resources", "homeacrordrunified18_2025.pdf")
paste(document)
wait(2)
type(Key.ENTER)
# The Open dialog can be "Not Responding" for a moment right after it appears,
# and then it drops what it is sent: App Tests 37392538932 (-x64) lost the Enter
# with the path already in the box, 37392506243 (-x64-de) lost the paste too,
# and both sat on the dialog until the 120 s window wait gave up. If the dialog
# is still up once Reader has had time to open the file, put the path in again
# and confirm it. open-file.png is the "File name:" label and the empty box
# beside it; with a path typed in it scores 0.68 (next best 0.47), hence 0.60.
opened = wait_reader_window(60)
for _ in range(2):
    if opened:
        break
    field = exists(Pattern("open-file.png").similar(0.60), 2)
    if not field:
        break
    Debug.user("Open dialog still up after Enter - entering the path again")
    click(field)
    wait(1)
    type("a", Key.CTRL)
    paste(document)
    wait(2)
    type(Key.ENTER)
    opened = wait_reader_window(60)
assert opened, "Reader did not open the document"
wait(3)
dismiss_ai_assistant()
doubleClick("welcome-orig.png")
wait(2)
click("highlight.png")
wait("welcome_highlighted.png")
wait(3)
# Fill & Sign: open the tool from the strip, then its "add a signature" dialog.
# Both clicks land where they should and the dialog still does not always come
# up inside the 30 s default - two CI runs ended with the window dimmed behind a
# modal that never rendered, and the tool strip gone. Give the dialog longer and
# start the pair of clicks over if nothing arrives, clearing whatever is on top
# first (the upsell and the AI rail both take clicks meant for the strip).
sign_dialog = None
for _ in range(3):
    dismiss_upsell()
    dismiss_ai_assistant()
    strip = exists("toolbar.png", 10)
    if strip:
        click(strip.getTarget().offset(0, 107))
        tool = exists("tool_sign.png", 10)
        if tool:
            click(tool.getTarget().offset(1, -34))
            sign_dialog = exists("sign_window.png", 40)
            if sign_dialog:
                break
    # Escape closes a half-opened panel or flyout so the next attempt starts
    # from the same state the first one did.
    type(Key.ESC)
    wait(2)
assert sign_dialog is not None, "Fill & Sign did not open its signature dialog"
type("turbo" + Key.ENTER)
wait(3)
click("sign_before.png")
type(Key.ESC)
wait("sign_after.png")
# Leave the Fill & Sign tool before using keyboard shortcuts: while it is the
# active tool (seen on x64 locales) Ctrl+Shift+S is swallowed and the Save As
# dialog never opens. Switching back to the Select tool restores them.
select_tool = exists("arrow_tool.png", 5)
if select_tool:
    click(select_tool)
    wait(1)
    # The Select button carries a flyout chevron (Select / Pan); the small
    # glyph match can land on it and open the menu, which would swallow the
    # next shortcut. Escape closes the flyout and is a no-op otherwise.
    type(Key.ESC)
    wait(1)
dismiss_ai_assistant()
# Reader's left rail - the "All tools" list, or the AI "Read" panel with its
# suggestion pills - can hold the keyboard focus, and then Ctrl+Shift+S goes to
# the rail instead of the document and the Save As sheet never opens. Two CI
# runs failed that way with the Read panel on screen. The rail's close button
# sits at a fixed offset from the toolbar anchor in every locale and in both
# builds, so look for it there (and only there, so the bare X cannot match
# something else) and close the rail when it is open.
def close_side_panel():
    bar = exists("reader_opened.png", 2)
    if not bar:
        return
    anchor = bar.getTarget()
    spot = Region(max(0, anchor.x + 150), max(0, anchor.y + 60), 70, 70)
    m = spot.exists("panel_close.png", 1)
    if m:
        click(m)
        wait(1)

# The blue "Choose a different folder" button now has a capture in its own
# language in every folder, so it is matched at the normal 0.70 rather than the
# 0.50 a foreign label needed - the AI rail's suggestion pills, which used to
# win that search at 0.517 and send a prompt to the AI Assistant instead of
# opening the file dialog, cannot reach it any more. The search stays confined
# to the document area as a second line of defence.
def reader_content_region():
    bar = exists("reader_opened.png", 3)
    if not bar:
        return SCREEN
    anchor = bar.getTarget()
    x = max(0, min(anchor.x + 250, SCREEN.getW() - 200))
    y = max(0, anchor.y - 40)
    return Region(x, y, min(1000, SCREEN.getW() - x), min(1000, SCREEN.getH() - y))

# Save As: Reader's own "Save as" sheet first, then "Choose a different
# folder" opens the system file dialog. A Reader upsell modal ("Unlock premium
# tools") can pop up at any point and swallow the sheet, so dismiss it and
# retry the whole sequence once before giving up.
save_dialog = None
for _ in range(3):
    dismiss_upsell()
    dismiss_upgrade_prompt()
    # The AI panel takes the keystroke as prompt text while it is open, so
    # it has to be cleared on every attempt, not only before the first one.
    dismiss_ai_assistant()
    close_side_panel()
    ensure_reader_front()
    type("s", Key.CTRL + Key.SHIFT)
    if exists("cannot-save-ok.png", 10):
        click("cannot-save-ok.png")
    sheet = reader_content_region().exists(
        Pattern("choose_diff_folder.png").similar(0.70), 40)
    if sheet:
        click(sheet)
        save_dialog = exists("save_location.png", 40)
        if save_dialog:
            break
    # Nothing came up. Escape closes a panel or flyout that took the shortcut
    # and is a no-op otherwise, so the next attempt starts from a clean window.
    type(Key.ESC)
    dismiss_upsell()
if not save_dialog:
    wait("save_location.png", 5)
wait(3)
paste(save_location)
type(Key.ENTER)
# Check the outcome rather than trusting the paste. On os-test3 (2026-10-06) the
# paste replaced the suggested name with nothing - the clipboard came up empty -
# and Enter on an empty File name box does nothing, so the dialog stayed up and
# the test died a step later at print_window.png. If test.pdf has not landed and
# a File name box is still on screen, put the path in again. open-file.png (the
# Open dialog's "File name:" label and empty box) scores 0.69 on the Save As
# dialog's empty box and at most 0.47 elsewhere on that screen, hence 0.60.
for _ in range(2):
    if util.file_exists(save_location, 2):
        break
    field = exists(Pattern("open-file.png").similar(0.60), 2)
    if not field:
        break
    Debug.user("Save As: %s not written - entering the path again" % save_location)
    click(field)
    wait(1)
    type("a", Key.CTRL)
    paste(save_location)
    wait(2)
    type(Key.ENTER)
dismiss_upsell()
dismiss_upgrade_prompt()
dismiss_ai_assistant()
focus_reader()
type("p", Key.CTRL)
wait("print_window.png",60)
type(Key.ESC)
type(Key.F4, Key.ALT)
wait(15)
# Closing Reader can bring up "Update to the 64-bit version of Acrobat?"
# instead of closing it (os-test3, 2026-10-06). Left up, the prompt sits over
# the Desktop and the Open with flow below fails at choose-another-app.png.
dismiss_upgrade_prompt()
run("explorer " + util.desktop)
# The saved file shows Reader's icon once the app owns the .pdf association,
# but the stock Edge PDF icon when it does not yet (seen on x64 locales);
# accept either row rendering.
#
# The row must be located again right before it is right-clicked. The Explorer
# window is still settling into place when the first match comes back, and the
# harness writes its own <app>-test.log and <app>-executor.log onto the same
# Desktop while the test runs, so rows appear and the list shifts under a
# position captured a moment earlier - a stale match right-clicks a log file
# and the Open with flow then runs against the wrong file type. Wait until the
# same row matches twice in the same place before using it.
def find_pdf_row(timeout=45):
    deadline = time.time() + timeout
    previous = None
    while time.time() < deadline:
        # Score both renderings and take the better one rather than the first
        # that clears the threshold: whichever icon the row is actually showing
        # matches near 1.0, while the other one can still find a weak match
        # somewhere else in the list (a log file whose name also ends in
        # "test") and win purely by being checked first.
        candidates = [m for m in (exists("test-pdf-file.png", 1),
                                  exists("test-pdf-file-edge.png", 1)) if m]
        if candidates:
            row = candidates[0]
            for other in candidates[1:]:
                if other.getScore() > row.getScore():
                    row = other
            here = row.getTarget()
            if previous and abs(here.x - previous.x) < 3 and abs(here.y - previous.y) < 3:
                return row
            previous = here
        wait(1)
    return None

pdf_row = find_pdf_row()
assert pdf_row is not None, "test.pdf row not found on the Desktop"
rightClick(pdf_row)
click("open-with.png")
click("choose-another-app.png")
click("open-with-adobe.png")
click("always.png")
assert wait_reader_window(), "Reader did not open the file from the Desktop"
type(Key.F4, Key.ALT)
wait(15)
run("explorer " + save_location)
assert wait_reader_window(), "Reader did not reopen the saved file"

# Check "help". Close the AI Assistant panel first so F1 reaches the app.
# Depending on whether GenAI is active, F1 either opens the help page in the
# system browser or submits a help query to the in-app AI Assistant.
# Accept both outcomes.
dismiss_upsell()
dismiss_upgrade_prompt()
dismiss_ai_assistant()
ensure_reader_front()
type(Key.F1)
help_result = None
for attempt in range(30):
    if attempt in (10, 20):
        # Nothing showed up yet. Reader does not always act on F1 (a modal may
        # have taken the keystroke, or the window was still settling), so
        # clear what is on screen, refocus and send it again.
        dismiss_upsell()
        dismiss_upgrade_prompt()
        dismiss_ai_assistant()
        ensure_reader_front()
        type(Key.F1)
    if help_browser():
        help_result = "browser"
        break
    if find_ai_panel(1):
        help_result = "assistant"
        break
assert help_result is not None, "F1 opened neither browser help nor AI Assistant"
# F1 can produce both outcomes at once: the AI panel is already open (summary
# mode after reopening the file) and the help page still opens in Edge a few
# seconds later. Whichever was detected first, clear both before moving on;
# an Edge window left open would cover Reader's Sign in button.
wait(3)
dismiss_ai_assistant()
close_help_browser()

# Test Adobe Login.
#
# Adobe shows a "set up a passkey" interstitial after some - not all - of these
# sign-ins, and that is what the account_icon timeouts in CI were: the
# interstitial was still on screen and nothing was going to move it. It has to
# be dismissed to finish signing in, it can arrive well after the password is
# submitted, and the Skip button sits at a locale-dependent height, so the
# interstitial is polled for alongside the account icon (rather than looked for
# once, before it) and clicked by its own capture where one exists. The rest of
# the exchange re-locates every anchor right before using it, because the page
# keeps rendering while it is being clicked, and the whole thing is retried once
# if it does not finish.
PASSKEY_SKIP = "passkey_skip.png" if os.path.exists(
    os.path.join(script_path, "passkey_skip.png")) else None

# Reaching Skip without a capture of it. What changes between locales is the
# words on the buttons and how far down the card they sit; what does not change
# is the shape of the row - an outlined Skip pill, an 18 px gap, then the blue
# "Set up passkey" button. passkey_primary_left.png is that blue button's
# rounded left corner, cropped short of the first glyph, so it is geometry
# rather than text and matches in any language; Skip is 38 px to its left.
#
# The search has to be confined to the card, anchored on the wand: Reader's own
# blue pills match the same corner just as well (the Free trial button in the
# tools rail scores 0.994, Share in the toolbar 0.845), and they sit outside
# that region.
PASSKEY_PRIMARY = "passkey_primary_left.png"

# The card has two layouts. The older one leads with a wand illustration
# (passkey_prompt.png). The newer one, seen from 2026-12-12 in nl (a full-bleed
# photo behind the card, "De veiligere, eenvoudigere manier om je aan te
# melden", Overslaan / Een passkey instellen), has no wand: the wand scored
# 0.35 on it, so the card was never recognised and the sign-in waited out its
# whole budget behind it (App Tests 48942366166 x64-nl, 49440938179 nl).
# Instead it lists three features, each with a line icon, and the first icon -
# a shield with a check - is the same in every language. passkey_prompt_shield.png
# is that icon, cropped 1:1 from the nl failure screenshot; it scores 0.98-1.00
# on the card and at most 0.39 anywhere else in Reader or the sign-in host. The
# button row sits inside the same card region below it, so click_passkey_skip
# works from either anchor; the blind offsets are measured from the wand and
# are only used with it.
PASSKEY_WAND = "passkey_prompt.png"
PASSKEY_SHIELD = Pattern("passkey_prompt_shield.png").similar(0.85)

def find_passkey_card(seconds):
    """(match, is_wand) for the passkey interstitial, or (None, False)."""
    wand = exists(PASSKEY_WAND, seconds)
    if wand:
        return wand, True
    shield = exists(PASSKEY_SHIELD, 0)
    if shield:
        return shield, False
    return None, False

# A target worked out from an offset can fall off the screen when the anchor
# behind it is a stray match, and SikuliX then logs "[error] Location: outside
# any screen" - which fails the run even though nothing was clicked. In App
# Tests 37525933279 (-de) that happened while the sign-in host was fading out
# after a good password, and the run signed in and passed every step but was
# reported as a script error. Treat such a target as "button not found".
def click_on_screen(target):
    if not SCREEN.contains(target):
        Debug.user("passkey: not clicking (%d,%d), it is off the screen" % (target.x, target.y))
        return False
    click(target)
    return True

def click_passkey_skip(anchor):
    """Click Skip using the blue primary button as the anchor. True if clicked."""
    left = max(0, anchor.x - 60)
    top = max(0, anchor.y - 20)
    card = Region(left, top,
                  min(700, SCREEN.getW() - left), min(720, SCREEN.getH() - top))
    m = card.exists(Pattern(PASSKEY_PRIMARY).similar(0.80), 1)
    if not m:
        return False
    return click_on_screen(m.getTarget().offset(-38, 0))

# Last-resort offsets from the wand, for a card whose primary button cannot be
# found either. They only ever step left and down - "Set up passkey" is
# immediately to the right of Skip, and clicking that would start creating a
# passkey instead.
PASSKEY_SKIP_OFFSETS = ((149, 354), (131, 400), (131, 446), (105, 400))

# login-password.png (the password-row capture; es, fr and nl have their own,
# the rest carry the English one) is 85% empty rounded box, and the label above
# it is too thin to tell the password row from the EMAIL row. Measured on the
# 2026-09-07 step frames: it scores 0.705-0.723 on the email page (es and en,
# right where the email field is) against 0.938 on the real password page - and
# the English capture only reaches 0.742 on the German password page. So it
# false-matches the email page about half the time at the 0.70 default, which is
# how App Tests 34097555049/34097578991 (-x64-es, both runs) typed the account
# password into the email box and then appended the username on the retry. It
# is kept only as one of the "is the sign-in host up at all" anchors, where a
# hit on the email page is a true positive anyway; it decides nothing else.
LOGIN_PASSWORD = Pattern("login-password.png").similar(0.70)

# The label above the password box is localized, and the show/hide eye at the
# right end of the box is not - it is the same glyph in every language. It is
# therefore the one thing that decides whether the password step is on screen,
# and the only anchor for clicking into the box, whose centre is 178 px to its
# left.
#
# The capture is the glyph alone. It used to take in the box's grey border,
# and Adobe now opens the page with the password box focused, which draws that
# border blue: the old capture stayed under its 0.90 bar on 238 of the 259
# password-page step frames of App Tests 37392258876..37392589723 (mostly 0.85-
# 0.90), and the test never typed the password - the -x64 line-590 failures.
# The glyph alone scores 0.85-1.00 on the password page whenever the eye is not
# covered, focused or not, and at most 0.64 anywhere else in the 4,316 frames.
LOGIN_PASSWORD_EYE = Pattern("login_password_eye.png").similar(0.85)

# The email box is found from the Google "G" on the "Continue with Google"
# button below it. The box itself cannot be matched: it is an empty rounded
# rectangle, and the old capture of it (login-email.png) matched the real box
# only while it was unfocused - Adobe now opens the page with it focused - but
# scored 0.70-0.75 on the Windows taskbar Search box on all 3,789 step frames
# that show it. So enter_email() clicked the taskbar and typed the account email
# into Windows Search, which opened it in a Bing tab, in every one of the 30
# runs of App Tests 37392258876..37392589723. The G is the same in every
# language and layout, and the box is 183 px above its centre in the wide 32-bit
# layout, the compact localized one and the x64 one alike; the G's x always
# falls inside the box. It scores 0.90-1.00 on the email page (159 frames) and
# at most 0.72 on any other of the 4,316 frames.
LOGIN_GOOGLE = Pattern("login_google_g.png").similar(0.85)
EMAIL_ABOVE_GOOGLE = 183

def find_email_box():
    """Where to click to put the caret in the email field, or None."""
    g = exists(LOGIN_GOOGLE, 0)
    if g:
        return g.getTarget().offset(0, -EMAIL_ABOVE_GOOGLE)
    return None

# Signed in = Reader's account icon in the strip along the top of the screen,
# where the Sign in button was. Looked for anywhere on screen, the capture also
# scored 0.709 on a taskbar icon (os-test3) and 0.72-0.82 on the Microsoft logos
# of the Bing page the mis-typed email had opened, and every one of the 11 runs
# that "passed" in App Tests 37392258876..37392589723 passed on such a match
# without ever signing in. In the top 110 px it scores 1.00 on the real icon and
# at most 0.59 on anything else in the 4,316 frames.
SIGNED_IN_ICON = Pattern("account_icon.png").similar(0.85)

def account_icon(timeout):
    band = Region(0, 0, SCREEN.getW(), 110)
    icon = band.exists(SIGNED_IN_ICON, timeout)
    if icon:
        Debug.user("signed in: account icon %.2f at (%d,%d)" % (icon.getScore(), icon.getTarget().x, icon.getTarget().y))
    return icon

# Adobe sometimes answers the email step with "Verify your identity" instead of
# the password page: it wants a one-time code that it emails to the test
# mailbox, and the page offers no way back to the password. App Tests
# 44239792357 hit it on all four 32-bit locales (en, de, fr, es), while the five
# x64 runs signed in with the same account minutes later. The test cannot read
# that mailbox, so waiting only used up the sign-in budget and ended in "the
# account icon never appeared", which reads like a Reader bug. Stop with the
# real reason as soon as the page is on screen instead.
#
# The anchor is the envelope illustration above the heading: the same glyph in
# every locale and in both the wide and the compact sign-in layout. It scores
# 1.00 on the en, de, fr and es challenge screens of that run and at most 0.50
# on the 310 step frames of it that do not show the page.
IDENTITY_CHALLENGE = Pattern("identity_verify.png").similar(0.85)

def check_identity_challenge():
    if exists(IDENTITY_CHALLENGE, 0):
        raise AssertionError("Adobe sign-in blocked: Adobe asked to verify the "
            "account with a code emailed to the test mailbox ('Verify your "
            "identity'). This is an Adobe account check the test cannot "
            "complete, not a Reader failure.")

def find_password_box():
    """Where to click to put the caret in the password field, or None."""
    eye = exists(LOGIN_PASSWORD_EYE, 0)
    if eye:
        return eye.getTarget().offset(-178, 0)
    return None

# Anchors that only ever appear on the sign-in host. The Google G is the one the
# English layout (no Adobe wordmark, no password box yet) has.
def signin_anchored():
    return (exists(LOGIN_GOOGLE, 0) or exists("adobe_signin_logo.png", 0)
            or exists(LOGIN_PASSWORD, 0) or exists(LOGIN_PASSWORD_EYE, 0)
            or exists(PASSKEY_WAND, 0) or exists(PASSKEY_SHIELD, 0))

def signin_visible():
    return signin_anchored()

# Bring the sign-in host up (or back): Reader reuses the existing window, on the
# page it was left on, when its Sign in button is clicked again. The host takes
# its time to render, so click once and then wait for it rather than clicking
# again every few seconds.
def open_signin(timeout=60):
    if signin_anchored():
        return True
    button = exists(Pattern("sign_in_button.png").similar(0.70), 5)
    if not button:
        return False
    click(button)
    deadline = time.time() + timeout
    while time.time() < deadline:
        check_identity_challenge()
        if signin_visible():
            return True
        wait(2)
    return False

def enter_email():
    # The dialog keeps rendering after the anchor first appears and shifts as
    # it settles, so let it settle and locate the anchor again before clicking.
    # Without the G there is no email page to type into: say so rather than
    # clicking somewhere else on the screen.
    target = None
    for _ in range(30):
        check_identity_challenge()
        target = find_email_box()
        if target:
            break
        wait(1)
    if not target:
        return False
    wait(5)
    target = find_email_box() or target
    click(target)
    wait(2)
    # Select whatever is already in the box first. A retry lands in a field
    # that still holds the previous attempt's text, and typing would append.
    type("a", Key.CTRL)
    type(username)
    wait(3)
    type(Key.ENTER)
    return True

def enter_password():
    # The page offers "Sign in with a code" (the primary button) or a
    # "Continue with password" field; use the password path. A click that
    # misses the field leaves the box empty, and Enter on an empty box does
    # nothing at all, so locate the field again once the page has settled.
    target = None
    for _ in range(20):
        check_identity_challenge()
        target = find_password_box()
        if target:
            break
        wait(1)
    if not target:
        return False
    wait(2)
    target = find_password_box() or target   # the page shifts while it settles
    click(target)
    wait(2)
    type("a", Key.CTRL)
    # SikuliX logs every keystroke it sends, and <app>-test.log is uploaded as a
    # diagnostics artifact on every failed run of a public repository, so the
    # account password was going out in clear text. Turn the action log off
    # around the one line that carries it.
    Settings.ActionLogs = False
    type(password)
    Settings.ActionLogs = True
    wait(3)
    type(Key.ENTER)
    return True

# Wait for the account icon while clearing whatever Adobe puts in the way. The
# passkey interstitial is anchored on its locale-independent wand
# illustration; the Skip button below it is not (the localized body text wraps
# differently, moving the button row), so click the button itself where a
# capture of it exists and fall back to the offset elsewhere.
def wait_signed_in(timeout=240):
    deadline = time.time() + timeout
    tried = 0
    scrolled = 0
    while time.time() < deadline:
        if account_icon(2):
            return True
        check_identity_challenge()
        # Look for the Skip button before the wand: once the card has been
        # scrolled the wand can be off the top while the buttons are finally in
        # view, and the button is the thing worth clicking either way.
        skip = exists(PASSKEY_SKIP, 1) if PASSKEY_SKIP else None
        if skip:
            click(skip)
            wait(3)
            continue
        passkey, is_wand = find_passkey_card(1)
        if passkey:
            if not is_wand and tried == 0 and scrolled == 0:
                Debug.user("passkey: card without the wand (shield layout) at (%d,%d)"
                           % (passkey.x, passkey.y))
            anchor = passkey.getTarget()
            if click_passkey_skip(anchor):
                wait(3)
                continue
            # Neither capture matched, so the button row is not on screen: the
            # 32-bit sign-in host is shorter than the card and cuts the row off
            # below the fold, where no offset can reach it either. Scroll the
            # card and look again; the blind offsets are only for a card whose
            # primary button still cannot be found after that.
            if scrolled < 4:
                wheel(anchor, WHEEL_DOWN, 5)
                scrolled += 1
                wait(2)
                continue
            if is_wand and tried < len(PASSKEY_SKIP_OFFSETS):
                click_on_screen(anchor.offset(*PASSKEY_SKIP_OFFSETS[tried]))
                tried += 1
                wait(3)
                continue
            # Nothing found the button. The password was already accepted at
            # this point, so close the interstitial and let the outer retry see
            # whether Reader came out of it signed in.
            type(Key.ESC)
            wait(3)
            continue
        if not signin_visible():
            # The host is gone and Reader is still signed out: nothing more is
            # going to happen on its own, so stop waiting and let the caller
            # start the exchange again.
            return False
        wait(2)
    # Signing in has been seen to take over 150 s on a loaded pool VM; give the
    # icon one last look before reporting failure.
    return account_icon(10) is not None

signed_in = False
for attempt in range(2):
    dismiss_upsell()
    dismiss_upgrade_prompt()
    dismiss_ai_assistant()
    if account_icon(1):
        signed_in = True
        break
    if not open_signin():
        continue
    # The email page and the password page are told apart by the eye glyph
    # alone - see the notes above LOGIN_PASSWORD (why the password-row capture
    # cannot make this call) and LOGIN_PASSWORD_EYE (why the eye can).
    if exists(LOGIN_PASSWORD_EYE, 2):
        submitted = enter_password()
    else:
        submitted = enter_email() and enter_password()
    if submitted and wait_signed_in():
        signed_in = True
        break
if not signed_in:
    signed_in = account_icon(30) is not None
if not signed_in and find_passkey_card(0)[0]:
    assert False, ("Adobe sign-in did not complete: the passkey interstitial "
                   "could not be dismissed (no Skip button found on the card)")
assert signed_in, "Adobe sign-in did not complete: the account icon never appeared"

# Quit the application. After sign-in a hidden helper window (the sign-in
# host) can still own the keyboard focus, so Alt+F4 closes that instead of
# Reader and the session stays up. Focus the main window, then use the
# app-level Exit shortcut Ctrl+Q; fall back to Alt+F4 if the document window
# is still there.
wait(3)
focus_reader()
type("q", Key.CTRL)
wait(30)
if exists("reader_opened.png", 3):
    type(Key.F4, Key.ALT)
    wait(30)
# The session check that follows only allows 60 s for the session to go away,
# so do not start counting until the window has actually gone.
for _ in range(20):
    if not exists("reader_opened.png", 1):
        break
    wait(3)

# Check that the session can be ended. Acrobat Reader closes its window on
# Ctrl+Q but its process tree - AcroRd32 itself, the AcroCEF sign-in/AI hosts
# and AdobeCollabSync - can stay resident for minutes (App Tests 33849047386,
# 33949816065, 34004340665, and 34097578991 where 3 min was still not enough;
# the diagnostic run's VM log had every process alive 366 s after the quit and
# new RdrCEF renderers still spawning). On the runs that pass the session is
# gone at the first poll, so this is bimodal and no budget is safe. Give Reader
# a minute to leave on its own, then stop the session and require that to work.
util.end_sessions(on_linger="stop")

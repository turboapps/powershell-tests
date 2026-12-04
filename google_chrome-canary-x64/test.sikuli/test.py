# The tests for google/chrome and google/chrome-x64 are the same.

script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(30)
util.pre_test()

save_location = os.path.join(util.desktop, "print.pdf")
html_location = os.path.join(util.desktop, "name with space.html")

# Remove leftover output files from a previous run. The save-as and the print step
# are each verified with util.file_exists against a fixed path, so a stale file
# satisfies the assert even when the current save failed: the test then limps past
# the real failure and dies later at an unrelated step (the saved page reopening
# blank). A leftover .html also stops the Save As dialog on an overwrite prompt.
for leftover in [save_location, html_location]:
    if os.path.exists(leftover):
        os.remove(leftover)

# Ask Google for its English interface (hl=en) on every google.com load. Google
# picks the page language from the egress IP's location, and HV2's egress started
# geolocating to France around Dec 2 2026 (App Tests runs 46807287620,
# 47043097620): google.com came back in French behind an EU cookie-consent wall.
# The wall alone is harmless - its dim overlay is a linear brightness change, so
# anchors still match through it (Edge's did, on HV2, in run 47043097620) -
# but the French page is not: Chrome auto-opens its Translate bubble over
# "Gmail Images" (webpage.png scored 0.50), and the "Sign in" button reads
# "Connexion" (google-signin.png scored 0.50). With hl=en the page is English,
# so no Translate bubble and the English anchors hold wherever the runner is.
GOOGLE_URL = "https://www.google.com/?hl=en"

# Test of `turbo run`.
wait("chrome_window.png")
wait(5)
util.close_app("Chrome")
run("turbo stop test")

# Launch the app.
run("explorer " + os.path.join(util.start_menu, "Google Chrome Canary.lnk"))
wait("chrome_window.png")

# Activate and maximize the app window.
app_window = App().focus("Chrome")
if app_window.isValid():
    type(Key.UP, Key.WIN)

# Basic operations.
type("l", Key.CTRL)
paste(GOOGLE_URL)
wait(3)
type(Key.ENTER)
wait("webpage.png")
util.dismiss_google_consent()
wait(3)
type("s", Key.CTRL)
wait("save_type.png")
wait(3)
paste(os.path.join(util.desktop, "name with space"))
click("save_type.png")
click("save_type_correct.png")
type(Key.ENTER)
assert(util.file_exists(html_location, 10))
type(Key.ESC)
type("l", Key.CTRL)
paste("chrome://settings/")
type(Key.ENTER)
wait("settings_page.png")

# Check "help".
type(Key.F1)
wait("help_page.png")
util.close_app("Chrome")
util.wait_app_quiet("chrome.exe")

# Set default browser.
type("i", Key.WIN)
wait("windows_setting_window.png")
paste("Default apps")
wait(3)
type(Key.ENTER)
click(Pattern("search-apps.png").targetOffset(-91,30))
paste("google")
wait(5)
click("windows_setting_default_browser_chrome.png")
wait("set-default.png")
click("set-default.png")
wait(5)
type(Key.F4, Key.ALT)
run('explorer "' + html_location + '"')
wait("webpage.png")
util.dismiss_google_consent()
util.close_app("Chrome")
util.wait_app_quiet("chrome.exe")
run('explorer "' + GOOGLE_URL + '"')
wait("webpage.png") # To gain focus.
util.dismiss_google_consent()
wait(2)
App().focus("Google Chrome")
wait(5)
type("n", Key.CTRL)
wait(5)
paste(GOOGLE_URL)
type(Key.ENTER)
wait(5)
util.dismiss_google_consent()
type("p", Key.CTRL)
# print_window.png is the Destination row on its own, not the whole settings
# column, because the rest of that column is not invariant.
#
# Chrome adds a "See more" destination link under the Destination row once
# printer enumeration finishes, which pushes Pages / Layout / Color / More
# settings down ~50 px, and the heading counts the sheets the page being printed
# needs - "1 sheet of paper" for google.com against the "11 sheets" of the
# capture the old reference came from. A reference spanning all of that scored
# only 0.78 against a settled dialog whose enumeration had not finished yet and
# 0.45 against one where it had, so whether this wait won that race decided the
# run.
#
# It lost in App Tests runs 35678863980 and 35685507781 (canary): both failure
# screenshots show the print dialog fully open with the See more link, both
# score the old reference at 0.45 and the new one at 0.94, and both spent the
# whole 60 s budget on an image that layout can no longer match. Run 35168175666
# (chrome) died at this same line on this same image; its artifact has expired,
# so only the two canary runs are confirmed by picture.
#
# The Destination row sits above the insertion point and carries no counted
# text, so it scores 0.94 against both layouts and 0.45-0.55 while the dialog is
# still painting its spinner - which is the "the dialog is up and ready" signal
# this wait wanted, and the old reference only ever gave by accident.
wait("print_window.png",60)
# Print only once the preview has rendered. Clicking Print while the preview
# still says "Loading preview" makes Chrome defer the job until the preview is
# ready and then close the dialog, so a preview that never finishes leaves no
# trace: the dialog just goes away and print_location.png FindFails 30 s later
# on a bare page (App Tests run 38432578750, google_chrome-x64 155.0.8059.40:
# the frames before and after the click both show "Loading preview", the
# failure screenshot shows google.com with no dialog). In passing runs the
# preview finishes within a few seconds of the dialog opening, so waiting for
# it costs nothing and turns a stalled preview into a failure at this step,
# with the dialog still on screen.
loading_preview = Pattern("loading_preview.png").similar(0.85)
loading = exists(loading_preview, 0)
if loading:
    Debug.user("print preview loading (score %.2f), waiting for it" % loading.getScore())
if not waitVanish(loading_preview, 60):
    raise Exception("print preview still 'Loading preview' after 60 s")
click(Pattern("print_print.png").targetOffset(-28,8))
wait("print_location.png")
paste(save_location)
type(Key.ENTER)
assert(util.file_exists(save_location, 5))

type(Key.ESC)
util.close_app("Google Chrome")
util.close_app("Chrome")
wait(5)

# Check if the session terminates.
util.check_running()
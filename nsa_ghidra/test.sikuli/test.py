script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

import time
setAutoWaitTimeout(60)
project_path = os.path.join(util.desktop, "ghidra-test")
project_path_headless = os.path.join(util.desktop, "ghidra-test-headless")
# Normalize away the "..": the current Ghidra file chooser does not resolve it in
# a typed path and keeps only the base name, so "...\test.sikuli\..\resources\
# HelloWorld.exe" became "File does not exist: C:\Users\admin\HelloWorld.exe"
# (App Tests runs 43516590656, 43564803913, 43681518116, 43812146021).
import_path = os.path.normpath(os.path.join(script_path, os.pardir, "resources", "HelloWorld.exe"))

# The "Filename:" label of Ghidra's own file chooser (both the project-directory
# chooser and the import chooser); scores 0.95 on both and <= 0.74 elsewhere.
CHOOSER_FILENAME = Pattern("chooser_filename.png").similar(0.85)

# Under full-suite load Ghidra's Swing fields lose keystrokes that type() sends.
# In App Tests run 49440933503 (frame 021) the project chooser's Filename field
# held "\Users\admin\Desktop\ghidra-test": the leading "C:" never arrived, Enter
# did nothing useful, and the following Tab and "ghidra-test" went into the
# chooser ("t" auto-completed to Templates), so the test died at Finish. Single
# runs never show it. So paste instead of typing, and read the field back
# (Ctrl+A, Ctrl+C) before trusting it; retry, then fail here, at the cause.
def field_text(target):
    App.setClipboard("")
    click(target)
    wait(0.5)
    type("a", Key.CTRL)
    type("c", Key.CTRL)
    wait(0.5)
    return (App.getClipboard() or "").strip()

def same_text(got, want, is_path):
    if is_path:
        return os.path.normcase(got.rstrip("\\")) == os.path.normcase(want.rstrip("\\"))
    return got == want

def enter_field(target, text, what, is_path=True, attempts=3):
    for attempt in range(attempts):
        click(target)
        wait(0.5)
        type("a", Key.CTRL)
        # PROBE (not for merge): drop the leading "C:" on the first attempt, as run 49440933503 did.
        util.paste_text(text[2:] if attempt == 0 and text[1:2] == ":" else text)
        got = field_text(target)
        if same_text(got, text, is_path):
            return
        Debug.user("%s: field holds '%s' instead of '%s' (attempt %d of %d)"
                   % (what, got, text, attempt + 1, attempts))
    raise FindFailed("%s: could not get '%s' into the field in %d attempts" % (what, text, attempts))

# A Ghidra chooser opens on C:\Users\admin with an empty file list and fills it in
# the background. If the path and Enter go in before that finishes, Ghidra resolves
# only the file name against C:\Users\admin ("File does not exist: C:\Users\admin\
# HelloWorld.exe"; full-suite runs 48884892122, 48942363234, 48942366166,
# 48942368692). Wait until the list area above "Filename:" has content.
def chooser_list_loaded(anchor):
    img = SCREEN.capture(Region(anchor.x + 20, anchor.y - 400, 600, 380)).getImage()
    dark = 0
    for y in range(0, img.getHeight(), 4):
        for x in range(0, img.getWidth(), 4):
            rgb = img.getRGB(x, y)
            if max((rgb >> 16) & 0xFF, (rgb >> 8) & 0xFF, rgb & 0xFF) < 200:
                dark += 1
    return dark > 50

def wait_chooser(what, timeout=120):
    label = wait(CHOOSER_FILENAME, 60)
    deadline = time.time() + timeout
    while not chooser_list_loaded(label):
        if time.time() > deadline:
            raise FindFailed("%s did not list C:\\Users\\admin within %d s" % (what, timeout))
        wait(1)
    return label.getTarget().offset(100, 0)  # into the Filename field

util.pre_test()

# `turbo run` should launch the app.
if exists("agreement.png"):
    click(Pattern("agreement.png").targetOffset(-52,212))
if exists("tips.png"):
    click(Pattern("tips.png").targetOffset(-122,-19))
    click(Pattern("tips.png").targetOffset(92,23))
wait("ghidra_window.png")
wait("help.png")
wait(5)
click(Pattern("help.png").targetOffset(130,-24))
type(Key.F4, Key.ALT)
run("turbo stop test")
wait(10)

# Launch the app by Start menu shortcut.
run("explorer " + os.path.join(util.start_menu, "Ghidra.lnk"))
if exists("agreement.png"):
    click(Pattern("agreement.png").targetOffset(-52,212))
if exists("tips.png"):
    click(Pattern("tips.png").targetOffset(-122,-19))
    click(Pattern("tips.png").targetOffset(92,23))
wait("ghidra_window.png")

# Check the "help" of the app. In the new version, the first launch opens the help automatically.
wait("help.png")
wait(5)
click(Pattern("help.png").targetOffset(130,-24))
type(Key.F4, Key.ALT)

# Basic operations.
click("ghidra_window.png") # To gain focus.
type("n", Key.CTRL)
wait("new_project_1.png")
click("new_project_next.png")
# The "..." button opens the project-directory chooser. Enter on a directory path
# opens that directory (the field empties); Enter on the empty field selects it.
click("new_project_2.png")
filename = wait_chooser("Project directory chooser")
enter_field(filename, project_path, "Project directory chooser")
type(Key.ENTER)
deadline = time.time() + 30
while exists(CHOOSER_FILENAME, 0):
    if field_text(filename) == "":
        type(Key.ENTER)
        break
    if time.time() > deadline:
        raise FindFailed("Project directory chooser did not open '%s' within 30 s" % project_path)
    wait(1)
if not waitVanish(CHOOSER_FILENAME, 30):
    raise FindFailed("Project directory chooser did not close after selecting '%s'" % project_path)

# Back in the wizard: prove the directory arrived, then name the project. The
# fields sit left of the "..." button (directory) and one row below it (name).
browse = wait("new_project_2.png", 30).getTarget()
got = field_text(browse.offset(-157, 0))
if not same_text(got, project_path, True):
    raise FindFailed("New Project wizard: Project Directory is '%s', expected '%s'" % (got, project_path))
enter_field(browse.offset(-137, 30), "ghidra-test", "New Project wizard: Project Name", is_path=False)
click("new_project_finish.png")

wait("new_project_created.png")
type("i")
wait("import_location.png")
filename = wait_chooser("Import file chooser")
enter_field(filename, import_path, "Import file chooser")
type(Key.ENTER)
if not waitVanish("import_location.png", 30):
    raise FindFailed("Import file chooser did not accept '%s' within 30 s" % import_path)
# Ghidra 12.2 reworked this dialog ("Program Name" -> "Name", destination "/"
# instead of "ghidra-test:/", new "Mirror Filesystem" row), so the image was
# re-cropped and the OK offset moved (App Tests run 44019054739).
click(Pattern("import_details.png").targetOffset(-37,86))
wait("import_summary.png",120)
type(Key.ENTER)
wait("import_imported.png")
type(Key.F4, Key.ALT)

# Test of headless mode.
run('turbo run nsa/ghidra --using eclipse/temurin --isolate=merge-user --trigger headless' + util.read_extra() + ' -- ' + project_path_headless + ' ghidra-project-headless -import ' + import_path + ' -processor x86:LE:64:default -overwrite')
assert(util.file_exists(os.path.join(project_path_headless, "ghidra-project-headless.gpr"), 5))

# Check if the session terminates after closing the app.
util.check_running()
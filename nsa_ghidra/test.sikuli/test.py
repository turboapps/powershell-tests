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
click("new_project_2.png")
wait(5)
#type("a", Key.CTRL)
type(project_path)
wait(2)
type(Key.ENTER)
wait(2)
type(Key.ENTER)
wait(2)
type(Key.TAB)
wait(2)
type("ghidra-test")
click("new_project_finish.png")

wait("new_project_created.png")
type("i")
chooser = wait("import_location.png")
# The chooser opens on C:\Users\admin with an empty file list and fills it in the
# background. If the path and Enter go in before that finishes, Ghidra resolves
# only the file name against C:\Users\admin ("File does not exist: C:\Users\admin\
# HelloWorld.exe", line 74; full-suite runs 48884892122, 48942363234, 48942366166,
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
deadline = time.time() + 120
while not chooser_list_loaded(chooser):
    if time.time() > deadline:
        raise FindFailed("Import file chooser did not list C:\\Users\\admin within 120 s")
    wait(1)
type(import_path + Key.ENTER)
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
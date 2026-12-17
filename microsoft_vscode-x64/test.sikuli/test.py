script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(50)
util.pre_test()

# Test of `turbo run`.
if exists("vscode-signin.png",60):
    util.vscode_dismiss_signin()
wait("code_window_2.png",20)
util.stop_session("test")

# Install the extensions
extensions = "code --install-extension ms-python.python --install-extension ms-vscode.cpptools --install-extension ms-vscode.cpptools-extension-pack --install-extension vscjava.vscode-java-pack --install-extension ms-dotnettools.csdevkit --install-extension dbaeumer.vscode-eslint --install-extension golang.go --install-extension shopify.ruby-extensions-pack --force"
turbocmd = "turbo run vscode-x64 --isolate=merge-user --using=python/python-x64,eclipse/temurin-lts,microsoft/dotnet-sdk-x64 --startup-file=cmd -- /C "
# The install runs in a container whose cmd.exe crashes often enough to cost a
# run: in run 34510865844 Turbo logged "Application exited: -1073741819"
# (0xC0000005) 17 s in, and the dump in that artifact is an NX execute fault
# (parameter[0]=8) at 0x1941F60C0 - an address inside no loaded module, the
# XVM 26.9.x signature. Nothing checked that return value, so the run carried on
# with no extensions and died 40 lines later on a missing Run button, with VS
# Code still offering to install Python. merge-user puts container writes in the
# real profile - the test already leans on that for hello_world.py below - so
# the extension folders can be checked from here.
#
# The --using list matches Executor.ps1, which pre-pulls those images. It used
# to name microsoft/dotnet-sdk-x64:8, left over from when the executor ran
# .NET 8 (8ae7dd9 moved it to the untagged image). Nothing pulls :8, so this
# run asked the hub for it, and Turbo Client 26.10 does that unsigned - the
# harness's sign-in is a TURBO_ACCESS_TOKEN that this process does not
# inherit - so the hub answered 403 and the client quit in under a second
# with "Please login to complete this operation" (App Tests runs
# 38988242019 etc., 5/5 on client 26.10.1552).

if not util.vscode_install_extensions(turbocmd, extensions):
    raise FindFailed("the VS Code extensions never installed: the install "
                     "`turbo run` failed or its container crashed - see the "
                     "Turbo client log for that run")
            
# Launch the app.
run("explorer " + os.path.join(util.start_menu, "Visual Studio Code", "Visual Studio Code.lnk"))
if exists("vscode-signin.png",60):
    util.vscode_dismiss_signin()
wait("code_window_2.png",20)
click("code_window_2.png")
# Activate and maximize the app window.
app_window = App().focus("Visual Studio Code")
if app_window.isValid():
    type(Key.UP, Key.WIN)

# Extension for Python and shell extension.
python_save_path = os.path.join(util.desktop, "hello_world.py")
type("n", Key.CTRL)
paste('print("Hello World!")')
wait(2)
type("s", Key.CTRL)
wait("save_location.png")
paste(python_save_path)
wait(2)
type(Key.ENTER)
assert(util.file_exists(python_save_path, 5))
click("tab_python.png")
type(Key.F4, Key.ALT)
if not util.reopen_in_new_window(python_save_path, "tab_python.png", "Code.exe"):
    raise FindFailed("hello_world.py never reopened in a new window")
wait("restricted_mode_banner.png")
wait(2)
click(Pattern("restricted_mode_banner.png").targetOffset(219,2))
wait("restricted_mode_window.png")
type(Key.ENTER, Key.CTRL)
wait("restricted_mode_button.png")
click("tab_python.png")
wait("code_python.png")
# No Run affordance here means the Python extension is not in this window rather
# than that the button is slow: VS Code is still offering "Do you want to install
# the recommended 'Python' extension" (run 34510865844, where the editor actions
# carried only split and "..."). Name that, instead of failing on a missing image.
python_run = Pattern("run_1.png").similar(0.60).targetOffset(-28,0)
if not exists(python_run, 120) and exists("python-extension-recommendation.png", 5):
    raise FindFailed("the Python extension is missing from this window - VS Code "
                     "is still recommending it, so no Run button was contributed")
# The Run button appears before the Python extension can act on it. Until the
# extension has picked an interpreter, a click on Run does nothing: in run
# 48921328242 Run was clicked while the status bar read "Activating
# Extensions...", then "Discovering Python Interpreters", and no output ever came.
# The button looked the same as in the passing runs. Wait for the interpreter
# ("Python 3.15 (64-bit)") in the status bar before clicking. The image is just
# "(64-bit)", so a Python version bump doesn't break it. It sits on the
# right-aligned side of the status bar, where the commit label can't shift it:
# 1.00 at x=1830 whenever it is there, at most 0.49 when it is not.
if not exists(Pattern("python_interpreter_64bit.png").similar(0.8), 180):
    raise FindFailed("the Python extension never selected an interpreter (no "
                     "'(64-bit)' in the status bar after 180 s) - Run does "
                     "nothing until it has one")
click(python_run)
wait("result_python.png")
type("w", Key.CTRL) # Python window.
wait(2)
type("w", Key.CTRL) # Restricted Mode window.
wait(2)
if not util.vscode_wait_code_window():
    raise FindFailed("code_window_2.png never appeared")

# Extension for C/C++.
if not util.vscode_open_file(os.path.join(script_path, os.pardir, "resources", "hello_world.c"),
                 "tab_c.png", 60):
    raise FindFailed("hello_world.c never opened")
click("tab_c.png")
wait("code_c.png")
type("w", Key.CTRL) # C window.
wait(2)
if not util.vscode_wait_code_window():
    raise FindFailed("code_window_2.png never appeared")

# Extension for Java.
if not util.vscode_open_file(os.path.join(script_path, os.pardir, "resources", "hello_world.java"),
                 "tab_java.png", 240):
    raise FindFailed("hello_world.java never opened")
click("tab_java.png")
# Anchor on the main() line alone. Once the Java extension finishes activating
# it redraws the editor: a "Run | Debug" CodeLens row pushes main() down and an
# "x:" inlay hint lands inside println(. A crop of the whole five-line file only
# matched before that (0.63 after it), so the wait passed or failed on whether it
# beat activation. This line reads the same either side of it.
wait("code_java_main.png")
# The Run affordance appears before the Java extension pack has finished
# activating ("Java: Activating..." / "Run: Importing projects"). A click then
# is not lost: the run starts once the language server is ready, 41-131 s later
# across 11 CI runs. The old "re-click after 120 s" fallback fired on the
# 131 s case, after the output was already there, and failed because the
# Run button had changed state. Wait for "Java: Ready" in the status bar
# (absent before it: <= 0.55), then click once.
java_run = Pattern("run_1.png").similar(0.60).targetOffset(-28,0)
wait(java_run,240)
if not exists(Pattern("java_ready.png").similar(0.8), 300):
    raise FindFailed("the Java extension never became ready (no 'Java: Ready' "
                     "in the status bar after 300 s)")
click(java_run)
wait("result.png",240)
type("w", Key.CTRL) # Jave window.
wait(2)
if not util.vscode_wait_code_window():
    raise FindFailed("code_window_2.png never appeared")

# Extension for C#.
type("k", Key.CTRL)
type("o", Key.CTRL)
wait("open_folder.png")
paste(os.path.join(script_path, os.pardir, "resources", "Hello World"))
wait(2)
type(Key.ENTER)
wait("open_folder_select_folder.png")
type(Key.ENTER)
if not util.vscode_grant_workspace_trust(30):
    raise FindFailed("workspace trust was never granted - the C# run cannot "
                     "produce output in Restricted Mode")
# Let the C# Dev Kit finish loading the solution before anything else. Until it
# has, the editor Run button takes the click and only queues it: in run
# 38808757196 the folder opened at 15:37:23, Run was clicked at 15:38:26 while the
# C# output channel was still streaming its first-run activation, and the program
# printed at ~15:44 - past the 240 s result wait. Passing runs clicked Run after
# the load (10-13: loaded 13:04:25, clicked 13:04:44, printed within 36 s). The
# status bar shows "Solution: Hello World.sln" once the load is done, and absent
# that it scores at most 0.55 on any earlier frame.
# The required score is 0.7, not 0.85. Left of that text the status bar shows the
# powershell-tests commit the runner checked out ("e8cc5216*", "81737b29*"). It is
# drawn in a proportional font, so each commit moves the solution text by a
# fraction of a pixel, and ClearType then draws its letters differently. With
# the same VM (26.12.11.1574) and the same test code, the loaded state scored
# 0.894 at e8cc521 and 0.776-0.808 at 81737b2. 81737b2 failed here every time
# (runs 48906709743, 48910191410, 48915888333) even though the status bar
# already read "Solution: Hello World.sln". 0.7 stays well above the 0.55
# pre-load maximum.
if not exists(Pattern("csharp_solution_loaded.png").similar(0.7), 600):
    raise FindFailed("the C# Dev Kit never loaded Hello World.sln (600 s) - "
                     "a C# run cannot start before it does")
# The release announcement (below) opens as the load completes; let it land
# before closing it.
wait(5)
# The C# Dev Kit opens its release-announcement markdown preview as the active
# tab the first time it activates, and it sits in front of the code. Its title
# carries the release name, so it cannot be matched reliably - close every
# editor instead, and let the test open the tab it wants next.
type("k", Key.CTRL)
type("w")
wait(3)
# The Explorer tree does not always populate. The pane shows the folder root
# expanded with not a single row under it, and no wait rescues it: in arm64 run
# 34520054848 solution_c_sharp.png still scored 0.34 in the final screenshot,
# taken after a 180 s wait had already expired, and x64 runs 34510877179 and
# 34510888131 sat in the same state. The tree is only a means of opening
# Program.cs, so do not depend on it - fall back to opening the file by path,
# the way every other language in this test opens its own.
if exists(Pattern("solution_c_sharp.png"), 180):
    doubleClick(Pattern("solution_c_sharp.png").targetOffset(-20,17))
else:
    Debug.user("the Explorer tree never populated; opening Program.cs by path")
    if not util.vscode_open_file(os.path.join(script_path, os.pardir, "resources",
                                  "Hello World", "Program.cs"),
                     "tab_c_sharp.png", 60):
        raise FindFailed("Program.cs never opened: the Explorer tree never "
                         "populated and opening it by path failed too")
click("tab_c_sharp.png")
wait(3)
# The editor Run button is unreliable here: the click lands on it - the hover
# highlight paints, and that 30x21 box is the only thing on the whole screen that
# changes - but VS Code never acts on it and no run starts, even given 900 s.
# The keyboard still works, so fall back to Ctrl+F5. Because this workspace
# carries no launch.json, that walks two quick picks in turn.
csharp_run = Pattern("run_1.png").similar(0.60).targetOffset(-28,0)
# C# Dev Kit's "C# Doctor" tab can open over Program.cs; the helper closes it.
if not util.vscode_wait_csharp_run(csharp_run, "tab_c_sharp.png", 240):
    raise FindFailed("the C# Run button (run_1.png) never appeared")
click(csharp_run)
if not exists("result.png",60):
    # Move off the button first: the click leaves the cursor on it, and that hover
    # drops run_1.png from 0.63 to 0.555 - under its own similar(0.60) - so it can
    # no longer be re-found while the mouse rests there.
    mouseMove(Location(960,400))
    wait(2)
    type(Key.F5, Key.CTRL)
    # Pick each quick-pick row by typing its text, never by DOWN. "Select
    # debugger" has opened both with NO active row (a bare Enter was a no-op) and
    # with ".NET 5+ and .NET Core" already active (run 38808757196), where DOWN
    # chose "More Node.js options..." and launched a JavaScript Debug Terminal.
    # Typing filters the list and activates the first match in either case.
    if exists(Pattern("select-debugger.png").similar(0.70),60):
        paste(".NET 5+ and .NET Core")
        wait(2)
        type(Key.ENTER)
    # "Select Launch Configuration" follows; "C#: Hello World" is the entry
    # observed to actually print. Keyed on its own reference: the debugger one
    # cannot tell these two apart reliably, both being "Select ..." in the same box.
    if exists(Pattern("select-launch-config.png").similar(0.70),60):
        paste("C#: Hello World")
        wait(2)
        type(Key.ENTER)
# The C# run needs a first dotnet restore and build; 20 s is the odd one out
# here, every other language run in this test allows 240 s.
wait(Pattern("result.png").similar(0.80),240)
wait(10)
type("k", Key.CTRL)
type("f")
if not util.vscode_wait_code_window(retry=util.vscode_close_folder):
    raise FindFailed("code_window_2.png never appeared")
# Extension for JavaScript/TypeScript.
if not util.vscode_open_file(os.path.join(script_path, os.pardir, "resources", "hello_world.ts"),
                 "tab_typescript.png", 60):
    raise FindFailed("hello_world.ts never opened")
click("tab_typescript.png")
wait("code_typescript.png")
type("w", Key.CTRL) # TypeScript window.
if not util.vscode_wait_code_window():
    raise FindFailed("code_window_2.png never appeared")

# Extension for Go.
if not util.vscode_open_file(os.path.join(script_path, os.pardir, "resources", "hello_world.go"),
                 "tab_go.png", 60):
    raise FindFailed("hello_world.go never opened")
if exists("no_go.png",15):
    click(Pattern("no_go.png").targetOffset(205,-10))
click("tab_go.png")
wait("code_go.png")
type("w", Key.CTRL) # Go window.
wait(2)
type("w", Key.CTRL) # Go for VS Code window.
if not util.vscode_wait_code_window():
    raise FindFailed("code_window_2.png never appeared")

# Extension for Ruby.
if not util.vscode_open_file(os.path.join(script_path, os.pardir, "resources", "hello_world.rb"),
                 "tab_ruby.png", 60):
    raise FindFailed("hello_world.rb never opened")
click("tab_ruby.png")
wait("code_ruby.png")
type("w", Key.CTRL) # Ruby window.
if not util.vscode_wait_code_window():
    raise FindFailed("code_window_2.png never appeared")

# Check "help".
click("menu_help.png")
click("menu_help_doc.png")
wait("help_url.png")
wait(5)
if App("Edge").isRunning(10):
    util.close_app("Edge")
type(Key.F4, Key.ALT)
wait(20)
# Check if the session terminates.
util.check_running()

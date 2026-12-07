# The tests for microsoft/office-o365business-x64 and microsoft/office-o365proplus-x64 are the same.

script_path = os.path.dirname(os.path.abspath(sys.argv[0])) 
include_path = os.path.join(script_path, os.pardir, os.pardir, "!include", "util.sikuli")
sys.path.append(include_path)
import util
reload(util)
addImagePath(include_path)

setAutoWaitTimeout(20)

util.pre_test()

# Remove leftover output files from a previous run so the Save As dialogs do not
# stop on an overwrite-confirmation prompt (a clean VM has none of these).
documents_dir = os.path.join(os.environ["USERPROFILE"], "Documents")
for output_file in ["First line.docx", "Book1.xlsx", "Title.pptx", "Database1.accdb", "Publication1.pub"]:
    output_path = os.path.join(documents_dir, output_file)
    if os.path.exists(output_path):
        os.remove(output_path)

# Read credentials from the secrets file.
credentials = util.get_credentials(os.path.join(script_path, os.pardir, "resources", "secrets.txt"))
username = credentials.get("username")
password = credentials.get("password")

# Test of `turbo run` and log in. The Microsoft sign-in prompt does not appear
# when the VM is already signed in, so only run the sign-in steps if it shows;
# otherwise carry on. (If the app is genuinely not signed in and thus not
# functional, a later step fails.)
if exists("office_signin.png",120):
    click(Pattern("office_signin.png").targetOffset(-114,106))
    # util.office_signin_address confirms the address actually went in. A bare
    # paste + ENTER does not: in App Tests run 35935367711 the ENTER here was
    # lost (step frame 008 still shows the address page with the address typed
    # into it), the password page never came, and this block quietly signed
    # nobody in. That moves the real sign-in - and the prompts that trail it -
    # to the Word launch below. The helper anchors on the page furniture rather
    # than the "Email or phone" placeholder, which is also the one string on
    # this page that can go unpainted (runs 35774940564 and 35774950776).
    util.office_signin_address(username, "office_signin_password.png")
    if exists("office_signin_password.png",10):
        util.paste_text(password)
        type(Key.ENTER)
    if exists("yes-all-apps.png",10):
        click("yes-all-apps.png")
    if exists("device-reg-done.png",15):
        click("device-reg-done.png")
    if exists("office_signin_wrong.png",15):
        type(Key.ENTER)
    if exists("office_signin_all_set.png",10):
        type(Key.ENTER)
    if exists("privacy-close.png",20):
        click("privacy-close.png")
wait(10) # wait for welcome window to go away
wait("word_window.png",15)
type(Key.F4, Key.ALT)
run("turbo stop test")


# Word.
save_location = os.path.join((os.environ["USERPROFILE"]), "Documents", "First line.docx")

run("explorer " + os.path.join(util.start_menu, "Word.lnk"))
if exists("office_signin.png",30):
    click(Pattern("office_signin.png").targetOffset(-114,106))
    # util.office_signin_address confirms the address actually went in. A bare
    # paste + ENTER does not: in App Tests run 35935367711 the ENTER here was
    # lost (step frame 008 still shows the address page with the address typed
    # into it), the password page never came, and this block quietly signed
    # nobody in. That moves the real sign-in - and the prompts that trail it -
    # to the Word launch below. The helper anchors on the page furniture rather
    # than the "Email or phone" placeholder, which is also the one string on
    # this page that can go unpainted (runs 35774940564 and 35774950776).
    util.office_signin_address(username, "office_signin_password.png")
if exists("office_signin_password.png",10):
    util.paste_text(password)
    type(Key.ENTER)
# The single-sign-on prompts follow whichever sign-in actually asks for the
# password, and that is not always the first one: `turbo stop test` above
# resets the container, so this launch can be the one that authenticates. Only
# the block above used to clear them, and in App Tests run 35777114121 the
# "Sign in to all apps and websites on this device?" modal came up here
# instead, sat on top of Word and failed the next wait. Mirror the two prompts
# from that block - both optional, both no-ops when the sign-in above was a
# no-op.
if exists("yes-all-apps.png",10):
    click("yes-all-apps.png")
if exists("device-reg-done.png",15):
    click("device-reg-done.png")
if exists("privacy-close.png",10):
    click("privacy-close.png")
wait(10) # wait for welcome window to go away
wait("word_window.png",15)
click("word_window.png")
# The prompts above can come later than their windows allow, and the one that
# matters here is "Your privacy matters": it is app-modal, so it swallows the
# click on Blank document while word_window.png still matches around it (0.98).
# In App Tests run 35935367711 this launch was the one that authenticated, the
# "One moment..." device step ran past the 15 s device-reg-done window, and the
# privacy prompt landed 19-39 s after the yes-all-apps click - after the 10 s
# check above had already given up (0.26 at the check, 0.96 twenty seconds
# later) - so the wait below timed out on a document that was never opened.
# Keep clearing the optional prompts until the new document is up, and repeat
# the Blank document click whenever one of them was in the way of it.
#
# "New document is up" is the status bar's "Page 1 of 1  0 words", which Word
# draws in the UI font. The old anchor was the "Normal" tile of the Styles
# gallery, which Word draws in the document's body font - Aptos, a cloud font.
# When Aptos is available the tile renders in it (tailed "l", wider "N") and
# the old crop, taken from the fallback rendering, scores 0.58: App Tests runs
# 40980991791 and 40982316528 (proplus) waited 60 s on a blank document that
# had opened in ~5 s. Run 40982308340 got the fallback font and passed. The
# status-bar crop scores 0.99 in both renderings and 0.34 on Word's Home page.
for _ in range(12):
    if exists("word_new_doc_status.png", 5):
        break
    for prompt in ["yes-all-apps.png", "device-reg-done.png", "privacy-close.png"]:
        if exists(prompt, 0):
            Debug.user("Word launch: closing a late %s" % prompt)
            click(prompt)
            if exists("word_window.png", 10):
                click("word_window.png")
            break
else:
    wait("word_new_doc_status.png", 0)
wait(3)
type("First line")
type(Key.ENTER)
util.paste_text("Second line")
type(Key.ENTER)
util.paste_text("Third line")
type(Key.ENTER)
util.paste_text("Fourth line")
type(Key.HOME, Key.CTRL) # Move the cursor to the start of the document.
type(Key.DOWN, Key.SHIFT) # Select the whole line.
type("b", Key.CTRL) # Bold text.
type(Key.RIGHT) # Move the cursor to the next line.
type(Key.DOWN, Key.SHIFT)
type("i", Key.CTRL) # Italic text.
type(Key.RIGHT)
type(Key.DOWN, Key.SHIFT)
click(Pattern("word_paragraph_menu.png").targetOffset(-102,-16))
type(Key.RIGHT)
type(Key.DOWN, Key.SHIFT)
click(Pattern("word_paragraph_menu.png").targetOffset(-60,-15))
type(Key.RIGHT)
wait("word_result_1.png")

type(Key.ENTER + Key.ENTER)
type(Key.ALT)
type("N")
type(Key.ALT)
click(Pattern("word_insert_menu.png").targetOffset(-53,-15))
wait(2)
click(Pattern("word_insert_table_menu.png").targetOffset(-18,-55))
wait(2)
click(Pattern("word_insert_table_window.png.png").targetOffset(-13,114))
wait("word_result_2.png")

type(Key.ALT)
type("N")
type(Key.ALT)
click(Pattern("word_insert_menu.png").targetOffset(4,-15))
wait(2)
click("word_insert_picture_menu.png")
wait("word_file_name.png")
# paste() alone loses its Ctrl on a freshly opened file dialog often enough
# to matter: the bare "v" becomes the whole file name and the dialog answers
# "v - File not found". open_file_in_dialog clicks into the field first and
# retries on that error box.
util.open_file_in_dialog("word_file_name.png", os.path.join(script_path, os.pardir, "resources", "red fox.jpg"))
wait("word_result_3.png")

# Ctrl+S reaches either the modern "Save this file" mini-dialog or the full
# Save As backstage, and the folder icon this used to click matches an
# unrelated OneDrive row on the backstage - so the wrong surface silently
# saved somewhere else. save_as_path takes the classic dialog (F12) from
# either state and proves the file landed.
util.save_as_path(save_location)
type("w", Key.CTRL)
wait(5)
run("explorer " + save_location)
wait("word_result_3.png")

type("p", Key.CTRL)
wait("word_print.png")
type(Key.ESC)
wait("word_result_5.png")

type(Key.F1)
wait("word_help.png")
# F1 leaves the keyboard focus in the Help pane, which is a WebView2 hosted
# out of process and swallows Alt+F4 whole; click back into the document
# before closing (see util.close_window).
util.close_window("word_result_5.png", refocus="word_result_5.png")
os.system('cmd /c taskkill /f /im "smartscreen.exe" /t')

# Check if the session terminates.
util.check_running(12, 5) # retry 12 times and delay 5s

# Excel.
save_location = os.path.join((os.environ["USERPROFILE"]), "Documents", "Book1.xlsx")

run("explorer " + os.path.join(util.start_menu, "Excel.lnk"))
wait("excel_window.png",60)
wait(5)
doubleClick("excel_window.png")
wait("excel_new_document.png")
# A dropped ENTER here leaves the cell in edit mode so the next paste
# overwrites it, sliding the formula up into A2 where it refers to itself
# ("Circular References: A2"). enter_spreadsheet_column re-enters the block
# from a cleared sheet if the result row does not show up.
util.enter_spreadsheet_column(["1", "2", "=sum(A1, A2)"], "excel_result.png")

# more-options.png is a link that exists ONLY on the modern "Save this file"
# mini-dialog. When Ctrl+S opens the Save As backstage instead - as it did in
# App Tests run 35022937873, where the backstage came up reading "You have no
# recent folders" - there is nothing for this to click. save_as_path takes the
# classic dialog (F12) from either surface.
util.save_as_path(save_location)
type("w", Key.CTRL)
# Prove the workbook actually closed. If Excel drops the Ctrl+W, nothing below
# notices: the reopen's wait("excel_result.png") matches the window that never
# closed, the csv opens in a second window, and the test fails 60 s later in
# check_running with Book1 still on screen - App Tests run 40980991791
# (business), where both Ctrl+W here were ignored (step frames 107-110 show
# Book1 unchanged; in passing runs the sheet is gone 1 s after Ctrl+W, and
# excel_result.png scores 0.93 on Book1 vs 0.25 on the empty window). A lost
# Ctrl+W is a finding, not something to re-send: fail here, naming it.
def assert_workbook_closed(where):
    if not waitVanish("excel_result.png", 15):
        raise FindFailed("Excel ignored Ctrl+W (%s): Book1.xlsx is still open 15 s later" % where)
assert_workbook_closed("after Save As")

# Reopening the saved workbook through the shell has to cover Excel loading
# the file back into an empty window; the default 20 s has no slack for it
# on a loaded pool VM. The app launch above already budgets 60 s.
run("explorer " + save_location)
wait("excel_result.png", 60)
type("w", Key.CTRL)
assert_workbook_closed("after the reopen")
# Same reopen into an empty Excel window as the workbook above (2026-10-17:
# still empty at 20 s), so the same budget.
run("explorer " +os.path.join(script_path, os.pardir, "resources", "csv.csv"))
wait("excel_csv.png", 60)

type("p", Key.CTRL)
wait("excel_print.png")
type(Key.ESC)
wait("excel_csv.png")

util.close_window("excel_csv.png", refocus="excel_csv.png")
os.system('cmd /c taskkill /f /im "smartscreen.exe" /t')

# Check if the session terminates.
util.check_running(12, 5) # retry 12 times and delay 5s


# Outlook.
run("explorer " + os.path.join(util.start_menu, "Outlook (classic).lnk"))
wait("outlook_add_account_1.png",60)
click("outlook_add_account_1.png")
click(Pattern("outlook_add_account_2.png").targetOffset(-198,13),10) # Get focus.
click(Pattern("outlook_add_account_2.png").targetOffset(-182,-14),10)
click(Pattern("outlook_add_account_2.png").targetOffset(0,14),10)

wait(20)
if exists("outlook_got_it.png",15):
    click("outlook_got_it.png")
if exists("outlook_got_it.png",15):
    click("outlook_got_it.png")
# The mail sent below is in the Inbox only once the status bar's "Items: N"
# counter moves. Snapshot it now, while nothing is in flight, so the wait after
# Send can tell "delivered" from "still on its way" (see the comment there).
items_label = wait(Pattern("outlook_items.png").similar(0.9), 10)
items_counter = Region(items_label.getX() - 2, items_label.getY() - 2, 64, items_label.getH() + 4)
items_before = util.region_pixels(items_counter)
# New message by shortcut, not the "New Email" button image: its icon-to-label
# spacing differs between Outlook builds (the business VM's button only
# matched 0.59 in App Tests run 43958416050).
type("m", Key.CTRL + Key.SHIFT)
if exists("outlook_got_it.png",15):
    click("outlook_got_it.png")
wait("outlook_compose.png")
wait(15) # For the task bar popup.
util.paste_text(username)
type(Key.TAB)
wait(1)
type(Key.TAB + Key.TAB)
util.paste_text("subject")
type(Key.TAB)
wait(1)
util.paste_text("content")
click("outlook_send.png")

# Open the mail just sent, not whatever the list had selected. The click below
# used to come ~1 s after Send, long before Exchange delivers the mail back, so
# it always opened an OLDER "subject" mail left by an earlier run; the real one
# then landed while the Ctrl+P print backstage was open, and Outlook came back
# from the backstage with the reading pane cleared ("Select an item to read"),
# failing the wait after ESC (App Tests run 38432578750, business, line 269).
# Wait for the item counter to move, then select the newest mail (Home = first
# row of the date-sorted list) before printing and deleting it.
if not util.wait_region_change(items_counter, items_before, 120, nudge=Key.F9,
                               label="Outlook 'Items:' counter"):
    raise FindFailed("Outlook: the sent mail never reached the Inbox ('Items:' unchanged for 120 s)")
click("outlook_new_email_1.png")
type(Key.HOME)
wait("outlook_new_email_2.png")
type("p", Key.CTRL)
wait("outlook_print.png")
type(Key.ESC)
# The business and proplus tests share one mailbox and run side by side, so the
# OTHER test's mail can still land while this one is in the print backstage,
# which leaves the reading pane cleared the same way. Reselect the newest mail
# once (with nothing selected, the click alone lands on an arbitrary old row).
if not exists("outlook_new_email_2.png", 10):
    Debug.user("outlook: reading pane empty after the print backstage, reselecting the mail")
    click("outlook_new_email_1.png")
    type(Key.HOME)
wait("outlook_new_email_2.png")
type(Key.DELETE)
wait(15)
# Close on the status-bar "Items:" label, not on a mail row. After DELETE the
# selection moves to the next-newest mail, and that is usually NOT a "subject"
# mail: microsoft_outlook sends "sikulix test email" mails to the same mailbox
# and never deletes them. With no "subject" row left on screen the refocus
# click had nothing to hit (App Tests 2026-10-17, 9/10 jobs, line 298), and the
# witness was absent before Alt+F4 was even sent.
outlook_window = Pattern("outlook_items.png").similar(0.9)
util.close_window(outlook_window, refocus=outlook_window)
os.system('cmd /c taskkill /f /im "smartscreen.exe" /t')
util.check_running(12, 5) # retry 12 times and delay 5s


# PowerPoint.
save_location = os.path.join((os.environ["USERPROFILE"]), "Documents", "Title.pptx")

run("explorer " + os.path.join(util.start_menu, "PowerPoint.lnk"))
wait("ppt_window.png",60)
wait(2)
click("ppt_window.png")
if exists("ppt_choose_theme.png",5):
    click(Pattern("ppt_choose_theme_ok.png").targetOffset(43,2))
if exists("ppt_got_it.png",5):
    click("ppt_got_it.png")
if exists("ppt_designer.png",5):
    click(Pattern("ppt_designer.png").targetOffset(152,-14))
# PowerPoint now opens a new presentation with the Copilot pane docked on the
# right. It narrows the slide area, so the slide is drawn smaller (95% zoom)
# and the title/subtitle references no longer match. Close the pane (X at the
# right end of its header) so the slide fits the full window again.
if exists("ppt_copilot_pane.png",5):
    click(Pattern("ppt_copilot_pane.png").targetOffset(187,0))
    wait(2)

click("ppt_title_subtitle_1.png")
type("Title")
click("ppt_title_subtitle_2.png")
util.paste_text("Subtitle")
wait("ppt_title_subtitle_3.png")

# Exit the subtitle text box, then add a new slide with Ctrl+M. After a Title
# slide this inserts the Title and Content layout the rest of the block needs.
# (Clicking the New Slide split button via automation is unreliable: the click
# is frequently swallowed as a hover, and the layout dropdown will not open.)
type(Key.ESC)
type(Key.ESC)
type("m", Key.CTRL)
wait(2)
if exists("ppt_got_it.png",5):
    click("ppt_got_it.png")
click(Pattern("ppt_slide_created.png").targetOffset(-175,49))
util.paste_text("First line")
type(Key.ENTER)
util.paste_text("Second line")
type(Key.ENTER)
util.paste_text("Third line")
type(Key.HOME, Key.CTRL) # Move the cursor to the start of the document.
type(Key.DOWN, Key.SHIFT) # Select the whole line.
type("b", Key.CTRL) # Bold text.
type(Key.RIGHT) # Move the cursor to the next line.
type(Key.DOWN, Key.SHIFT)
type("i", Key.CTRL) # Italic text.
type(Key.RIGHT)
type(Key.DOWN, Key.SHIFT)
type("u", Key.CTRL) # Underline text.
type(Key.RIGHT)
wait("ppt_result_1.png")

type(Key.ENTER + Key.ENTER)
# Open the Insert tab by keytip (Alt, N, Alt), as the Word block does. The
# ribbon tab strip is restyled often (tab spacing, selected-tab underline), so
# matching "File Home Insert" as an image breaks with Office updates.
type(Key.ALT)
type("N")
type(Key.ALT)
if exists("ppt_got_it.png",5):
    click("ppt_got_it.png")
# Table > Insert Table... by keytip (N, T, I). Clicking the Table button and
# then the menu item is unreliable: the grid dropdown can commit a table of
# whatever size is under the cursor before "Insert Table..." is clicked.
type(Key.ALT)
type("N")
type("T")
type("I")
wait("ppt_table_insert.png")
type(Key.ENTER)
wait("ppt_result_2.png")

type(Key.ALT)
type("N")
type(Key.ALT)
click("ppt_pictures.png")
wait(2)
click("ppt_pictures_menu.png")
wait("ppt_file_name.png")
# paste() alone loses its Ctrl on a freshly opened file dialog often enough
# to matter: the bare "v" becomes the whole file name and the dialog answers
# "v - File not found". open_file_in_dialog clicks into the field first and
# retries on that error box.
util.open_file_in_dialog("ppt_file_name.png", os.path.join(script_path, os.pardir, "resources", "red fox.jpg"))
wait(Pattern("ppt_result_3.png").similar(0.60))

# more-options.png is a link that exists ONLY on the modern "Save this file"
# mini-dialog. When Ctrl+S opens the Save As backstage instead - as it did in
# App Tests run 35022937873, where the backstage came up reading "You have no
# recent folders" - there is nothing for this to click. save_as_path takes the
# classic dialog (F12) from either surface.
util.save_as_path(save_location)
type("w", Key.CTRL)
run("explorer " + save_location)
wait("ppt_result_4.png")

type("p", Key.CTRL)
wait("ppt_print.png")
type(Key.ESC)
wait("ppt_result_4.png")

util.close_window("ppt_result_4.png", refocus="ppt_result_4.png")
os.system('cmd /c taskkill /f /im "smartscreen.exe" /t')

# Check if the session terminates.
util.check_running(12, 5) # retry 12 times and delay 5s


# OneNote.
run("explorer " + os.path.join(util.start_menu, "OneNote.lnk"))
wait("onenote-launched.png",60)
if exists("notebooks-cancel.png",15):
    click("notebooks-cancel.png")
if exists("onenote_not_now.png",15):
    click("onenote_not_now.png")
wait("onenote_add_page.png")
util.close_window("onenote_add_page.png")
os.system('cmd /c taskkill /f /im "smartscreen.exe" /t')


# Check if the session terminates.
util.check_running(12, 5) # retry 12 times and delay 5s


# Access.
save_location = os.path.join((os.environ["USERPROFILE"]), "Documents", "Database1.accdb")

run("explorer " + os.path.join(util.start_menu, "Access.lnk"))
wait("access_window.png",60)
wait(2)
click("access_window.png")
click(Pattern("access_create.png").targetOffset(-71,66))
click(Pattern("access_add_column_1.png").targetOffset(46,0))
click(Pattern("access_type.png").targetOffset(-5,-57))
wait("access_add_column_2.png")
type("Fruit")
type(Key.ENTER)
click(Pattern("access_type.png").targetOffset(-5,28))
wait("access_add_column_3.png")
type("Price")
type(Key.ENTER)
wait(2)
type(Key.ESC)
click(Pattern("access_add_row.png").targetOffset(-54,14))
type("Apple")
type(Key.ENTER)
wait(3)
type("1")
type(Key.ENTER)
wait(3)
type(Key.TAB)
type("Pear")
type(Key.ENTER)
wait(3)
type("2")
type(Key.ENTER)
wait(Pattern("access_result_1.png").similar(0.50))

type("s", Key.CTRL)
wait("access_save.png")
type(Key.ENTER)
assert(util.file_exists(save_location, 5))
# Alt+F4 closes Access itself, where Word/Excel/PowerPoint above only close
# the document with Ctrl+W and leave the app resident. That ends the session,
# so reopening the database through the shell is a cold container launch and
# the security bar cannot appear until Access is back up. The 20 s default has
# no slack for that: it ran out on a bare desktop in App Tests runs
# 35678863980 and 35654098667 (Access finished loading seconds later, with the
# bar on screen in the failure capture), and the passing sibling of the same
# build spent 16 s of the 20 s right here. Budget the reopen like the launch
# above, and click the match the wait already found rather than searching the
# screen a second time.
type(Key.F4, Key.ALT)
run("explorer " + save_location)
# A click that lands while Access is still finishing the load can be lost:
# the security bar stays up and Table1 keeps a focus outline, so the
# doubleClick below cannot match it (App Tests run 43971403086, proplus).
# Confirm the bar went away and click again if it did not.
for attempt in range(3):
    click(wait("access_open_enable.png", 60 if attempt == 0 else 10))
    if waitVanish("access_open_enable.png", 15):
        break
    Debug.user("Access: 'Enable Content' still showing after click %d" % (attempt + 1))
else:
    raise FindFailed("Access: the security bar did not close after 3 'Enable Content' clicks")
doubleClick("access_open_table1.png")
wait("access_result_1.png")

type("p", Key.CTRL)
wait("access_print.png")
type(Key.ESC)
wait("access_result_1.png")

util.close_window("access_result_1.png", refocus="access_result_1.png")
os.system('cmd /c taskkill /f /im "smartscreen.exe" /t')


# Check if the session terminates.
util.check_running(12, 5) # retry 12 times and delay 5s


# Publisher.
# Microsoft retired Publisher in October 2026 and current Microsoft 365 Apps
# builds (16.0.20625.20174 and later) no longer install it, so the shortcut is
# gone and `explorer Publisher.lnk` just opens Documents (App Tests
# 47205497638, 47487356433, 47605647071, 47747963530). Test Publisher only when
# the image still ships it.
publisher_lnk = os.path.join(util.start_menu, "Publisher.lnk")
if not os.path.exists(publisher_lnk):
    Debug.user("Publisher not installed (%s missing); Publisher not tested" % publisher_lnk)
else:
    save_location = os.path.join((os.environ["USERPROFILE"]), "Documents", "Publication1.pub")

    run("explorer " + publisher_lnk)
    wait("publisher_window.png",60)
    wait(2)
    click("publisher_window.png")
    wait(Pattern("publisher_new_file.png").similar(0.80))
    click("publisher_draw_text_box.png")
    dragDrop(Pattern("publisher_new_file.png").similar(0.80).targetOffset(-257,-14), Pattern("publisher_new_file.png").similar(0.80).targetOffset(3,78))
    wait(3)
    util.paste_text("first line")
    type(Key.ENTER)
    util.paste_text("second line")
    type(Key.ENTER)
    wait(3)
    util.paste_text("third line")
    wait(3)
    type("a", Key.CTRL) # Move the cursor to the start of the document.
    type("b", Key.CTRL) # Bold text.
    type("i", Key.CTRL) # Italic text.
    type("u", Key.CTRL) # Underline text.
    type(Key.RIGHT)
    type(Key.F9)
    wait("publisher_result_2.png")

    type(Key.ENTER + Key.ENTER)
    # Open Insert > Table by keytip rather than the tab-strip image, which breaks
    # whenever Office restyles the tabs. Publisher's Table keytip is "TA" ("TB" is
    # Draw Text Box), unlike PowerPoint's "T". "I" then picks Insert Table... (its
    # keytip badge covers the menu icon, so an image of the item does not match).
    type(Key.ALT)
    type("N")
    type("T")
    type("A")
    wait(2)
    type("I")
    wait("publisher_table_insert.png")
    type(Key.ENTER)
    wait("insert-table-publisher.png")

    type(Key.ALT)
    type("N")
    type(Key.ALT)
    click("publisher_pictures.png")
    wait(2)
    wait("publisher_file_name.png")
    # paste() alone loses its Ctrl on a freshly opened file dialog often enough
    # to matter: the bare "v" becomes the whole file name and the dialog answers
    # "v - File not found". open_file_in_dialog clicks into the field first and
    # retries on that error box.
    util.open_file_in_dialog("publisher_file_name.png", os.path.join(script_path, os.pardir, "resources", "red fox.jpg"))
    wait("publisher_result_4.png")

    type("s", Key.CTRL)
    click(Pattern("publisher_save.png").targetOffset(0,61))
    wait("publisher_save_location.png")
    util.paste_text(save_location)
    type(Key.ENTER)
    wait(5)
    assert(util.file_exists(save_location, 5))
    type(Key.F4, Key.ALT)
    wait(5)
    run("explorer " + save_location)
    wait(Pattern("publisher_saved_file.png").targetOffset(-202,130))
    # Reopening the publication can raise an "Account Issue" licensing box
    # (0x80004005, shared computer activation). Its focus starts on the "Get Help
    # Online" link, so dismiss it with Esc rather than Enter. Publisher then shows
    # "Sign in to get started with Publisher", which swallows the Ctrl+P below
    # (App Tests 42303157923, 42303167629, 42303177385, 42303187524: 4 of 4 on
    # xvm 26.11.2). Skip it, as microsoft_office-o365business-x64 does. Both
    # prompts are Office licensing, not the VM; once they have appeared the print
    # preview is unreachable, so print is only tested when Publisher came up
    # licensed.
    licensing_prompt = False
    if exists(Pattern("publisher_account_issue.png").similar(0.80), 10):
        licensing_prompt = True
        type(Key.ESC)
        if not waitVanish(Pattern("publisher_account_issue.png").similar(0.80), 10):
            raise FindFailed("Publisher's 'Account Issue' box did not close on Esc")
    if exists(Pattern("publisher_signin_skip.png").similar(0.80), 15):
        licensing_prompt = True
        click(Pattern("publisher_signin_skip.png").similar(0.80))
        if not waitVanish(Pattern("publisher_signin_skip.png").similar(0.80), 10):
            raise FindFailed("Publisher's 'Sign in to get started' prompt did not close on 'Skip for now'")

    if licensing_prompt:
        Debug.user("Publisher raised Office licensing prompts on reopen; print not tested")
    else:
        type("p", Key.CTRL)
        wait("publisher_print.png")
        wait(15) # Wait for the preview to load.
        type(Key.ESC)
    wait("publisher_saved_file.png")
    wait(5)

    type(Key.F4, Key.ALT)
    if exists(Pattern("publisher_save_changes.png"), 10):
        click(Pattern("publisher_save_changes.png").targetOffset(32,27))
    os.system('cmd /c taskkill /f /im "smartscreen.exe" /t')

    # Check if the session terminates.
    util.check_running(12, 5) # retry 12 times and delay 5s

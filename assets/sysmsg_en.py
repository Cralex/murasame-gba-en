# English text for the Famicom Mini emulator's system messages.
#
# Keyed by the ROM offset of the original Japanese string (see tools/sysmsg.py).
#   box:   (x, y, w, h) in tiles; w = 0 means no frame (omit to keep the original)
#   lines: (col, row, text); col/row are relative to the box, col "c" centres the
#          text in the box (or on the 30-column screen when the box has no frame)
#   pad:   minimum width in cells (spaces are appended to clear what was there)
#   overlay: text drawn over the box frame (skips the row check)
# Text markup: {1} pink, {2} white, {3} cyan, {4} cursor cell, <...> bold letters
# (only A C E F H L P R S T V W 1 2 4 7 + ? exist in bold).
#
# Messages a single-player game never shows (link cable / wireless adapter) are
# translated too, so that nothing Japanese is left in the table.
{
# ---- save data
0x2722: {"box": (0, 7, 0, 0), "lines": [            # saving (shown on every save)
    ("c", 1, "{1}Saving…"),
    ("c", 3, "{2}Please wait.")]},
0x261d: {"lines": [                                  # box (6,7,18,7)
    ("c", 2, "{1}Could not save."),
    ("c", 4, "{2}Press a button.")]},
0x1b14: {"box": (6, 7, 18, 7), "lines": [
    ("c", 1, "{1}The save data"),
    ("c", 2, "{1}is corrupted."),
    ("c", 4, "{2}Press a button.")]},
0x1bce: {"box": (5, 11, 20, 7), "lines": [
    ("c", 3, "Saving high score…")]},
0x25e6: {"box": (5, 7, 20, 7), "lines": [
    ("c", 2, "High score saved."),
    ("c", 4, "Press a button.")]},
0x270c: {"lines": [("c", 3, "Please wait…")]},

# ---- erase save data (hold buttons at power-on)
0x1a10: {"lines": [                                  # box (6,2,18,15)
    ("c", 1, "{1}Erase Data"),
    ("c", 4, "{2}Erase all"),
    ("c", 5, "saved data?")]},
0x1a4c: {"lines": [(4, 12, " {3}Yes {2}{4}{2}No")]},  # "No" selected
0x1a5c: {"lines": [(4, 12, "{4}     {3}No"),          # "Yes" selected
                   (5, 12, "{2}Yes")]},
0x1a70: {"lines": [                                  # box (6,7,17,7)
    ("c", 2, "Data erased."),
    ("c", 4, "Press a button.")]},
0x1a9f: {"lines": [                                  # box (5,5,19,12)
    ("c", 2, "{1}Erase failed."),
    ("c", 5, "{2}This cartridge"),
    ("c", 6, "cannot save data."),
    ("c", 9, "Press a button.")]},

# ---- pause menu (L+R) and sleep; item positions are fixed by the cursor code
0x1b56: {"lines": [                                  # box (6,2,18,16)
    (5, 1, "━ Menu ━"),
    (6, 3, "{3}Continue"),
    (6, 5, "Reset"),
    (6, 7, "Sleep Mode")]},
0x1b8a: {"lines": [                                  # box (6,11,18,7)
    ("c", 2, "To wake, press"),
    ("c", 4, "{1}<L>{2}<+>{1}<R>{2}<+>{1}<SELECT>")]},

# ---- cartridge errors
0x1bea: {"box": (0, 1, 0, 0), "lines": [
    ("c", 5, "Cartridge"),
    ("c", 7, "{1}Error")]},
0x2750: {"box": (4, 6, 22, 8), "lines": [
    ("c", 2, "{1}Cartridge Error"),
    ("c", 5, "{2}Turn the power off.")]},

# ---- link cable / wireless adapter (multiplayer titles only)
0x1c06: {"lines": [                                  # box (0,0,30,20)
    ("c", 4, "━ Wireless Play ━"),
    ("c", 8, "Checking the"),
    ("c", 9, "{1}Wireless Adapter{2}…")]},
0x1c4e: {"box": (1, 11, 28, 7), "lines": [
    ("c", 1, "Using the {1}Link Cable{2}."),
    ("c", 3, "Press {1}<START>{2}."),
    ("c", 5, "<2P> needs a cartridge too.")]},
0x1cc0: {"lines": [                                  # box (0,0,30,20)
    ("c", 4, "{1}Wireless Adapter{2} not found."),
    ("c", 7, "To retry, turn the power off"),
    ("c", 8, "and check the connection."),
    ("c", 11, "Press a button.")]},
0x1d48: {"box": (0, 11, 30, 7), "lines": [
    ("c", 1, "{1}Wireless Adapter{2} not usable."),
    ("c", 3, "To retry, turn the power off"),
    ("c", 4, "and check the connection.")]},
0x1db1: {"box": (0, 11, 30, 7), "lines": [
    ("c", 1, "Using the {1}Wireless Adapter{2}."),
    ("c", 3, "Press {1}<START>{2}."),
    ("c", 5, "<2P> needs a cartridge too.")]},
0x1e1d: {"lines": [(8, 1, "Signal off")], "pad": 15},  # over the top frame
0x1e36: {"lines": [(8, 1, "Signal on")], "pad": 15},
0x1e56: {"lines": [(8, 1, "")], "pad": 15},
0x1e76: {"lines": [                                  # box (0,0,30,20)
    ("c", 4, "━ Wireless Play ━"),
    ("c", 7, "Select {1}<1P>{2} or {1}<2P>{2}."),
    ("c", 9, "The game will be reset."),
    ("c", 10, "<2P> needs a cartridge too.")]},
0x1ef7: {"lines": [(7, 18, "{4}{2}<1P>{3}   <2P>   Cancel")]},
0x1f0d: {"lines": [(7, 18, "{3} <1P>  {4}{2}<2P>{3}   Cancel")]},
0x1f24: {"lines": [(7, 18, "{3} <1P>   <2P>  {4}{2}Cancel")]},
0x1f3a: {"lines": [
    ("c", 4, "━ Wireless Play ━"),
    ("c", 7, "You are <1P>."),
    ("c", 9, "Waiting for <2P>…"),
    ("c", 16, "Any button: {1}Cancel")]},
0x1f9b: {"lines": [
    ("c", 4, "━ Wireless Play ━"),
    ("c", 7, "You are <2P>."),
    ("c", 9, "Waiting for <1P>…"),
    ("c", 16, "Any button: {1}Cancel")]},
0x1ffc: {"lines": [
    ("c", 4, "━ Wireless Play ━"),
    ("c", 7, "You are <1P>."),
    ("c", 9, "Linking with <2P>…"),
    ("c", 10, "Please wait.")]},
0x2063: {"lines": [
    ("c", 4, "━ Wireless Play ━"),
    ("c", 7, "You are <2P>."),
    ("c", 9, "Linking with <1P>…"),
    ("c", 10, "Please wait.")]},
0x20ca: {"lines": [
    ("c", 7, "Linking…"),
    ("c", 8, "Please wait.")]},
0x20f4: {"lines": [("c", 1, "Linking…")]},           # box (9,7,12,3)
0x2103: {"box": (3, 2, 24, 16), "lines": [
    ("c", 1, "━ Link Play ━"),
    ("c", 3, "You are <1P>."),
    ("c", 5, "Press {1}<START>{2}."),
    ("c", 6, "The game will reset."),
    ("c", 9, "To play alone,"),
    ("c", 10, "unplug the {1}Link Cable{2}.")]},
0x21b4: {"box": (3, 2, 24, 16), "lines": [
    ("c", 1, "━ Link Play ━"),
    ("c", 3, "You are <2P>."),
    ("c", 5, "The game will reset."),
    ("c", 8, "To play alone,"),
    ("c", 9, "unplug the {1}Link Cable{2}.")]},
0x223d: {"box": (3, 3, 24, 14), "lines": [
    ("c", 1, "━ Link Play <1P> ━"),
    ("c", 3, "Quit link play?"),
    ("c", 6, "To quit, unplug the"),
    ("c", 7, "{1}Link Cable{2} or turn"),
    ("c", 8, "the power off.")]},
0x22cd: {"box": (3, 3, 24, 14), "lines": [
    ("c", 1, "━ Link Play <2P> ━"),
    ("c", 3, "Quit link play?"),
    ("c", 6, "To quit, unplug the"),
    ("c", 7, "{1}Link Cable{2} or turn"),
    ("c", 8, "the power off.")]},
0x235d: {"lines": [                                  # box (6,7,18,7)
    ("c", 2, "━ Link Play <1P> ━"),
    ("c", 4, "Standing by…")]},
0x238a: {"lines": [
    ("c", 2, "━ Link Play <2P> ━"),
    ("c", 4, "Standing by…")]},
0x23b7: {"lines": [                                  # box (0,0,30,20)
    ("c", 7, "Link play has {1}ended{2}."),
    ("c", 10, "Press a button.")]},
0x23f5: {"box": (3, 3, 24, 14), "lines": [
    ("c", 1, "━ Link Play <1P> ━"),
    ("c", 3, "Quit link play?"),
    ("c", 6, "To quit, press"),
    ("c", 7, "{1}<SELECT>{2}<+>{1}<START>{2} or"),
    ("c", 8, "turn the power off.")]},
0x2479: {"box": (3, 3, 24, 14), "lines": [
    ("c", 1, "━ Link Play <2P> ━"),
    ("c", 3, "Quit link play?"),
    ("c", 6, "To quit, press"),
    ("c", 7, "{1}<SELECT>{2}<+>{1}<START>{2} or"),
    ("c", 8, "turn the power off.")]},
0x24fd: {"box": (5, 16, 20, 4), "lines": [
    ("c", 2, "Any button: {1}Cancel")]},
0x2515: {"lines": [                                  # box (0,0,30,20)
    ("c", 4, "{1}Link Error"),
    ("c", 7, "{2}Check the connection"),
    ("c", 8, "and try again."),
    ("c", 11, "Press a button.")]},
0x256b: {"lines": [
    ("c", 4, "{1}Link Error"),
    ("c", 7, "{2}Move closer to the other"),
    ("c", 8, "player, facing each other."),
    ("c", 11, "Press a button.")]},
0x25cd: {"lines": [(1, 1, "No signal")], "pad": 11, "overlay": True},  # box (8,0,13,2)
0x2654: {"box": (0, 11, 30, 7), "lines": [
    ("c", 1, "Using the {1}Wireless Adapter{2}."),
    ("c", 3, "To use the {1}Link Cable{2},"),
    ("c", 4, "turn the power off.")]},
0x26b0: {"box": (0, 11, 30, 7), "lines": [
    ("c", 1, "Using the {1}Link Cable{2}."),
    ("c", 3, "To use the {1}Wireless Adapter{2},"),
    ("c", 4, "turn the power off.")]},
}

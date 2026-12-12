LAB LAUNCHER (live themes, mock PLAY)
=====================================

What this is
  A copy of the launcher for working on its new design. It uses the kit's own settings, pictures, songs and themes
  (config.json and everything else stays where it is), but PLAY is a mock-up: no database, no servers, no game.

How to start it
  1. Close the usual launcher (only one launcher can run at a time).
  2. Double-click "Start LAB launcher.bat". Windows asks for administrator rights, like the usual launcher.
  The title bar says "LAB launcher (live themes, mock PLAY)".

What is different from the usual launcher
  PLAY        Goes through what a real start shows (Starting the database... the login server... the world... Opening
              the game...) with the theme's own loading animation, then "Game is running (a mock-up)". STOP puts it
              back. DUALBOX says it is a mock-up too. Nothing is started and nothing is saved at PLAY.
  OPTIONS >   Drawn like dev\launcher-mockups\themes-live.html: a card per theme in its own colours, with what it
  Theme       brings (song, buttons, font, loading animation, home pictures). Hover = preview, click = wear it right
              away: the window is made again in the new theme, on the Theme page, so its buttons, colours, font,
              loading animation, home pictures and song all change, exactly as at a start. Left / right arrows
              flip through the themes.
              While the mock game "runs", a picked theme waits for STOP + the next start, like the real launcher.

  WORLD       The crystal menu (dev\launcher-mockups\world-crystal.html, Example 1), in launcher_crystal.py: the Home
              page's current picture stays faint behind it and follows the Home rotation; six categories on the left
              (a highlight glides to the one picked, a light opens from its centre); small ON / OFF toggles, flowing
              sliders for numbers, sliding choices. Every setting is the launcher's own, nothing new is saved. The top
              bar's active button has a light that opens from the centre. Check: launcher-lab\test_crystal_world.py

  RULES       The same crystal template: every rule (99 here) in eleven categories plus Rule set (Era Classic, Era+,
              Easy mode, My builds, the classic list): Experience & merits, Combat, Notorious monsters, Loot & treasure,
              Market & shops, Skills & crafting, Travel, Content & quests, Bags & storage, Squad, Hobbies. A rule added
              to the settings later shows under "More rules". Check: launcher-lab\test_crystal_rules.py

  SMOOTHNESS  The crystal pages run at 60 frames a second on a steady clock (Windows' timer is asked for 1 ms steps
              while they animate). Press F3 on WORLD or RULES for a readout: frames a second, the work each frame
              costs, the worst gap. Measure without opening it: launcher-lab\measure_crystal_fps.py

  THE EXE     "XI Forever Offline LAB.exe" in the kit folder (beside the usual exe) is the lab launcher packed like the
              real one: no Python needed, double-click it. It must stay in the kit folder (the kit's modules find the
              kit beside the exe); it still reads the lab's own launcher_*.py from launcher-lab, so those can change
              without a rebuild. Rebuild after changing launcher-lab\launcher_gui.pyw:
                powershell -ExecutionPolicy Bypass -File "launcher-lab\build_lab_exe.ps1"
              Its work files go to launcher-lab\build; the usual exe and build_release.ps1's files are never touched.

  OPTIONS     One crystal page (launcher_crystal_options.py), nine categories: Display, Second window, Controller,
              Shaders, DLSS 5, Addons, Plugins, Downloads (the old Other page), Theme. Display, Second window,
              Controller, Shaders and Theme are laid out by hand on the old pages' own settings and methods; DLSS 5,
              the add-on and plugin lists, More addons / plugins and the World monitor are read from the old pages and
              each crystal control works the real one; Downloads is read from the old page's grid, one row per tool.
              Checks: launcher-lab\test_crystal_options.py, launcher-lab\test_theme_switch_options.py

  LINUX       No exe there: the kit's own Linux program runs the lab with its built-in Python. Put launcher-lab in the
              kit folder (beside XI-Forever-Offline), close the usual launcher, then run launcher-lab/start-lab-linux.sh
              (or from the kit folder: ./XI-Forever-Offline --run launcher-lab/launcher_gui.pyw). Not tried on Linux yet.

Good to know
  - The theme you pick here is saved in the kit's config.json, so the usual launcher wears it too next time.
  - The usual launcher (XI Forever Offline.exe) and the kit's launcher files are not changed by this folder.
  - Files here: launcher_gui.pyw (the launcher, made from today's kit copy), launcher_theme.py (the Theme page and the
    live switching), launcher_widgets.py (colours that follow the theme), launcher_labmock.py (the mock PLAY).
    Any launcher_*.py placed here is used instead of the kit's own.
  - Checks, with the kit's build Python:
      build\venv\Scripts\python.exe launcher-lab\test_live_theme.py     (every switch gives what a fresh start gives)
      build\venv\Scripts\python.exe launcher-lab\test_lab_window.py     (Theme page, mock PLAY / STOP, a switch)
  - launcher-test\ (the Dec 10 copy) is still there, untouched.
  - To remove the lab launcher, delete this folder.

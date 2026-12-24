"""(2026-12-23) START WORLD, the button beside PLAY that starts the world without the game, in every look: the launcher's
own (assets\\ui) and each theme's folder in assets\\press. Only this button is drawn; the other pictures are not touched.

Usage:  python start_world_button.py [OUT]      OUT = a folder to write into instead of assets (a try-out)
Each look's own script draws it (the line 'start_world' in its BUTTONS), so it matches that look's other buttons."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, '..', '..'))
os.chdir(HERE)
sys.path.insert(0, HERE)
NAME = 'start_world'
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(KIT, 'assets')


def save(folder, normal, hover, off):
    path = os.path.join(OUT, *folder.split('/'))
    os.makedirs(path, exist_ok=True)
    for picture, ending in ((normal, ''), (hover, '_hover'), (off, '_off')):
        picture.convert('RGBA').save(os.path.join(path, NAME + ending + '.png'))
    print('ok', folder, normal.size)


def own_look():
    keep, sys.argv = sys.argv, sys.argv[:1]
    import build
    sys.argv = keep
    normal = build.make_button(NAME, 'dark')
    save('ui', normal, build.frame(build.hover_of(normal), 7, ((255, 244, 196), (230, 178, 70)), 2, hover=True, ink=(16, 12, 8)),
         build.grayscale_off(normal))


def main():
    own_look()                       # first: every theme reads the button's size from assets\ui
    os.environ.setdefault('XIFO_UI', os.path.join(OUT, 'ui') if len(sys.argv) > 1 else os.path.join(KIT, 'assets', 'ui'))
    for script, folder in (('chron_buttons', 'chronicle-ui'), ('vows_buttons', 'vows-ui'), ('wind_buttons', 'windurst-ui'),
                           ('chocobo_buttons', 'plume-ui'), ('vsr_buttons', 'vsr_remix-ui'), ('aero_buttons', 'aero-ui'),
                           ('vice_buttons', 'vaporwave-ui')):
        look = __import__(script)
        normal = look.make_button(NAME)
        off = getattr(look, 'off_of', None) or __import__('chron_buttons').off_of
        save('press/' + folder, normal, look.make_button(NAME, hover=True), off(normal))
    import bit_buttons
    save('press/8bit-ui', *(bit_buttons.make_button(NAME, state) for state in ('normal', 'hover', 'off')))
    import star_art
    normal = star_art.button(NAME, False)
    save('press/starlight-ui', normal, star_art.button(NAME, True), bit_buttons.greyed(normal))
    import playoffline_crystal
    save('press/playoffline-ui', *(playoffline_crystal.button(NAME, 'Start world', state) for state in ('normal', 'hover', 'off')))


if __name__ == '__main__':
    main()

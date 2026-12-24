# (2026-12-23, the text size on OPTIONS > Theme) Run by render_pages.py with the "text" flag, in its own names (app, settle,
# shot, out): every category of the crystal pages (WORLD, RULES, SQUADS, OPTIONS, CO-OP, SYSTEM) is opened and looked at
# for written lines that lie over each other, and for lines that run out of their box or under a control. A screenshot
# of each is kept. Meant for a larger text size, where a place that fits at 100% may not:
#     XIF_RENDER_TEXT=150 xvfb-run -a -s "-screen 0 1700x1300x24" python3 dev/launcher-tests/render_pages.py OUT player windows text
# At 100% it must find nothing either. Fonts differ a little from Windows, so the last look is always on Windows itself.


def _lines(canvas):
    """The written lines on a canvas that are shown: [(item, its box)]."""
    found = []
    for item in canvas.find_all():
        try:
            if canvas.type(item) != "text" or canvas.itemcget(item, "state") == "hidden" or not canvas.itemcget(item, "text").strip():
                continue
            box = canvas.bbox(item)
        except Exception:
            continue
        if box:
            found.append((item, box))
    return found


def _words(canvas, item, most=40):
    return " ".join(canvas.itemcget(item, "text").split())[:most]


def text_overlaps(canvas):
    """Pairs of written lines that lie over each other."""
    lines, out = _lines(canvas), []
    for a in range(len(lines)):
        for b in range(a + 1, len(lines)):
            A, B = lines[a][1], lines[b][1]
            wide, high = min(A[2], B[2]) - max(A[0], B[0]), min(A[3], B[3]) - max(A[1], B[1])
            if wide > 3 and high > 4:
                out.append(f"{_words(canvas, lines[a][0])!r} over {_words(canvas, lines[b][0])!r} ({wide} x {high})")
    return out


def text_spills(canvas):
    """Written lines that lie partly over a picture that is not their background: a label running under a control, words
    running out of their card. (A line wholly inside a picture is that picture's own: a button's word.)"""
    try:
        wide = canvas.winfo_width()
    except Exception:
        return []
    pictures = []
    for item in canvas.find_all():
        try:
            if canvas.type(item) not in ("image", "window") or canvas.itemcget(item, "state") == "hidden":
                continue
            box = canvas.bbox(item)
        except Exception:
            continue
        if box and 6 < box[2] - box[0] < wide * 0.55 and box[3] - box[1] < 400:
            pictures.append(box)
    out = []
    for item, T in _lines(canvas):
        for P in pictures:
            w_, h_ = min(T[2], P[2]) - max(T[0], P[0]), min(T[3], P[3]) - max(T[1], P[1])
            if w_ > 3 and h_ > 4:
                inside = T[0] >= P[0] - 2 and T[2] <= P[2] + 2 and T[1] >= P[1] - 3 and T[3] <= P[3] + 3
                covers = P[0] >= T[0] - 2 and P[2] <= T[2] + 2 and P[1] >= T[1] - 3 and P[3] <= T[3] + 3
                if not inside and not covers:
                    out.append(f"{_words(canvas, item)!r} runs {w_} x {h_} into a {P[2] - P[0]} x {P[3] - P[1]} picture")
    return out


_text_problems, _text_views = [], 0
for _name, _index in app.page_index.items():
    _page = app.nametowidget(app.tabs.tabs()[_index])
    if not callable(getattr(_page, "pick", None)) or not getattr(_page, "categories", None):
        continue
    app.select_tab(_index)
    for _cat in range(len(_page.categories)):
        _page.pick(_cat)
        settle(0.9)
        _label = f"text-{_name.lower().replace(' ', '-')}-{_cat:02d}"
        shot(_label)
        _text_views += 1
        for _attr in ("sheet", "cv"):
            _canvas = getattr(_page, _attr, None)
            if _canvas is not None:
                for _line in text_overlaps(_canvas) + text_spills(_canvas):
                    _text_problems.append(f"{_name} > {_page.categories[_cat][0]}: {_line}")
print(f"text check: {_text_views} views at {os.environ.get('XIF_RENDER_TEXT', '100')}%, {len(_text_problems)} place(s) where text lies over something")
for _line in _text_problems[:60]:
    print("   ", _line)
assert not _text_problems, "text lies over something (see above)"

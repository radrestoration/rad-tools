"""Screen comparison for the emulator checks (c64/vice_check.py, bbc/beebjit_check.py): a screen against the last good run's.

    r = compare(store, name, image, dots=None, save=False)   # image: a PIL image; r.ok, r.text

The last good screen is STORE/NAME.png.  None yet: this one is saved as it ('new').  The same pixels: 'same'.  Otherwise NAME.new.png
(this run) and NAME.diff.png (the last good one with the changed pixels in magenta) are written, and the changed pixels are grouped
into touching areas.  dots=N: up to N changed areas of 4 pixels or fewer each still count as the same (a starfield whose phase moved
when the code before it changed).  save: this run becomes the last good one."""
import os
from types import SimpleNamespace


def blobs(diff, w):
    """the changed pixel indices grouped into touching areas (8 directions): a list of pixel counts"""
    left, out = set(diff), []
    while left:
        stack, n = [left.pop()], 0
        while stack:
            i = stack.pop(); n += 1
            x, y = i % w, i // w
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    j = (y + dy) * w + x + dx
                    if 0 <= x + dx < w and j in left: left.remove(j); stack.append(j)
        out.append(n)
    return out


def compare(store, name, image, dots=None, save=False):
    from PIL import Image
    os.makedirs(store, exist_ok=True)
    good, new = os.path.join(store, name + '.png'), os.path.join(store, name + '.new.png')
    image.save(new)
    if not os.path.exists(good):
        os.replace(new, good); return SimpleNamespace(ok=True, text='new')
    was = Image.open(good)
    a, b = image.convert('RGB'), was.convert('RGB')
    if a.size != b.size:
        if save: os.replace(new, good)
        return SimpleNamespace(ok=False, text=f'DIFFERENT: {a.size[0]}x{a.size[1]}, was {b.size[0]}x{b.size[1]}')
    pa, pb = a.tobytes(), b.tobytes()
    if pa == pb:
        os.remove(new); return SimpleNamespace(ok=True, text='same')
    w = a.size[0]
    diff = [i for i in range(len(pa) // 3) if pa[3 * i:3 * i + 3] != pb[3 * i:3 * i + 3]]
    mark = b.copy(); px = mark.load()
    for i in diff: px[i % w, i // w] = (255, 0, 255)
    mark.save(os.path.join(store, name + '.diff.png'))
    bl = blobs(diff, w)
    if dots is not None and max(bl) <= 4 and len(bl) <= dots:
        os.remove(new); return SimpleNamespace(ok=True, text=f'same but {len(bl)} dots (stars)')
    if save: os.replace(new, good)
    xs, ys = [i % w for i in diff], [i // w for i in diff]
    return SimpleNamespace(ok=False, text=f'DIFFERENT: {len(diff)} pixels in {len(bl)} places (the largest {max(bl)}), '
                                          f'x {min(xs)}-{max(xs)} y {min(ys)}-{max(ys)}')

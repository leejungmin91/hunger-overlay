import numpy


def span(values, share):
    found = numpy.where(values > share)[0]
    return (int(found.min()), int(found.max()) + 1) if len(found) >= 50 else None


def parchment(image, level=150, share=0.5):
    bright = image[:, :, :3].mean(axis=2) > level
    height, width = bright.shape
    for first in (0, 1):
        outer = span(bright.mean(axis=first), share)
        if outer is None:
            continue
        inner = bright[:, outer[0] : outer[1]] if first == 0 else bright[outer[0] : outer[1], :]
        cross = span(inner.mean(axis=1 - first), share)
        if cross is None:
            continue
        (left, right), (top, bottom) = (outer, cross) if first == 0 else (cross, outer)
        square = 0.9 <= (right - left) / (bottom - top) <= 1.1
        if square and left > 0 and top > 0 and right < width and bottom < height:
            return left, top, right, bottom
    return None


def title_area(box):
    left, top, right, bottom = box
    return left, top, left + int((right - left) * 0.4), top + int((bottom - top) * 0.12)

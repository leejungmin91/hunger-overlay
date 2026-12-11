import math

import numpy

from . import store, wiki

WIDTH = 960
REF = 1024
MIN_PAIRS = 25
MAX_TURN = 0.05
SCREEN_FEATURES = 2000


def read(path):
    import cv2

    try:
        data = numpy.fromfile(str(path), numpy.uint8)
    except OSError:
        return None
    return cv2.imdecode(data, cv2.IMREAD_GRAYSCALE) if data.size else None


def zone_image(zone):
    import cv2

    side = 2**wiki.ZOOM
    image = numpy.zeros((side * wiki.TILE, side * wiki.TILE), numpy.uint8)
    found = 0
    for x, y in wiki.tiles():
        tile = read(store.wiki_tile(zone, x, y))
        if tile is not None and tile.shape == (wiki.TILE, wiki.TILE):
            image[y * wiki.TILE : (y + 1) * wiki.TILE, x * wiki.TILE : (x + 1) * wiki.TILE] = tile
            found += 1
    return cv2.resize(image, (REF, REF), interpolation=cv2.INTER_AREA) if found else None


def gray(image):
    import cv2

    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image


class Matcher:
    def __init__(self, zones):
        import cv2

        cv2.setNumThreads(1)
        self.orb = cv2.ORB_create(4000)
        self.look = cv2.ORB_create(SCREEN_FEATURES)
        self.pairs = cv2.BFMatcher(cv2.NORM_HAMMING)
        self.refs = {}
        for zone, image in zones.items():
            if image is None:
                continue
            image = gray(image)
            points, found = self.orb.detectAndCompute(image, None)
            if found is not None and len(points) >= MIN_PAIRS:
                spots = numpy.float32([p.pt for p in points]) / numpy.float32([image.shape[1], image.shape[0]])
                self.refs[zone] = (spots, found)

    def find(self, screen, prefer=None):
        import cv2

        image = gray(screen)
        height, width = image.shape[:2]
        scale = min(1.0, WIDTH / width)
        small = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA) if scale < 1 else image
        points, found = self.look.detectAndCompute(small, None)
        if found is None or len(points) < MIN_PAIRS:
            return None
        spots = numpy.float32([p.pt for p in points]) / scale
        best = None
        order = sorted(self.refs, key=lambda zone: zone != prefer)
        for zone in order:
            ref, ref_found = self.refs[zone]
            good = [pair[0] for pair in self.pairs.knnMatch(found, ref_found, k=2) if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance]
            if len(good) < MIN_PAIRS:
                continue
            source = numpy.float32([ref[m.trainIdx] for m in good])
            target = numpy.float32([spots[m.queryIdx] for m in good])
            affine, kept = cv2.estimateAffinePartial2D(source, target, ransacReprojThreshold=max(4.0, 3.0 / scale))
            if affine is None or kept is None:
                continue
            count = int(kept.sum())
            size = math.hypot(affine[0, 0], affine[1, 0])
            turn = abs(math.atan2(affine[1, 0], affine[0, 0]))
            if count < MIN_PAIRS or count < 0.2 * len(good) or turn > MAX_TURN or size < 0.25 * min(width, height):
                continue
            if best is None or count > best[2]:
                best = (zone, affine.tolist(), count)
            if zone == prefer:
                break
        return best


def place(affine, x, y):
    return affine[0][0] * x + affine[0][1] * y + affine[0][2], affine[1][0] * x + affine[1][1] * y + affine[1][2]


def load():
    return Matcher({zone: zone_image(zone) for zone in wiki.ZONES})

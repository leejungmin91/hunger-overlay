import numpy


class Reader:
    def __init__(self, language="korean"):
        from rapidocr import RapidOCR
        from rapidocr.utils.typings import LangRec, ModelType, OCRVersion

        self.engine = RapidOCR(
            params={
                "Rec.lang_type": LangRec[language.upper()],
                "Rec.ocr_version": OCRVersion.PPOCRV5,
                "Rec.model_type": ModelType.MOBILE,
                "Global.log_level": "error",
            }
        )

    def lines(self, image, min_confidence=0.5):
        found = self.engine(image)
        if found.txts is None:
            return []
        rows = sorted(zip(found.boxes, found.txts, found.scores), key=lambda row: (row[0][:, 1].min(), row[0][:, 0].min()))
        return [text for _, text, score in rows if float(score) >= min_confidence]


def grab(monitor_index, region):
    import mss

    with mss.mss() as screen:
        monitor = screen.monitors[monitor_index]
        box = {
            "left": monitor["left"] + int(monitor["width"] * region[0]),
            "top": monitor["top"] + int(monitor["height"] * region[1]),
            "width": max(1, int(monitor["width"] * region[2])),
            "height": max(1, int(monitor["height"] * region[3])),
        }
        shot = numpy.array(screen.grab(box))
    return numpy.ascontiguousarray(shot[:, :, :3])


def load(path):
    from PyQt6.QtGui import QImage

    image = QImage(str(path)).convertToFormat(QImage.Format.Format_RGB888)
    if image.isNull():
        raise SystemExit(f"cannot read image: {path}")
    width, height = image.width(), image.height()
    buffer = image.constBits()
    buffer.setsize(image.sizeInBytes())
    rows = numpy.frombuffer(buffer, numpy.uint8).reshape(height, image.bytesPerLine())
    return numpy.ascontiguousarray(rows[:, : width * 3].reshape(height, width, 3)[:, :, ::-1])


def crop(image, region):
    height, width = image.shape[:2]
    x, y = int(width * region[0]), int(height * region[1])
    return image[y : y + max(1, int(height * region[3])), x : x + max(1, int(width * region[2]))]

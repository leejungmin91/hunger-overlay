import numpy

from .match import Row


class Reader:
    def __init__(self, language="korean", threads=1):
        from rapidocr import RapidOCR
        from rapidocr.utils.typings import LangRec, ModelType, OCRVersion

        self.engine = RapidOCR(
            params={
                "Rec.lang_type": LangRec[language.upper()],
                "Rec.ocr_version": OCRVersion.PPOCRV5,
                "Rec.model_type": ModelType.MOBILE,
                "Global.log_level": "error",
                "Global.use_cls": False,
                "Det.limit_type": "max",
                "Det.limit_side_len": 960,
                "EngineConfig.onnxruntime.intra_op_num_threads": threads,
                "EngineConfig.onnxruntime.inter_op_num_threads": threads,
            }
        )

    def rows(self, image, min_confidence=0.5):
        found = self.engine(image)
        if found.txts is None:
            return []
        boxes = [
            (float(box[:, 1].min()), float(box[:, 1].max()), float(box[:, 0].min()), text)
            for box, text, score in zip(found.boxes, found.txts, found.scores)
            if float(score) >= min_confidence
        ]
        return join_rows(boxes)


def join_rows(boxes):
    rows = []
    for top, bottom, left, text in sorted(boxes):
        middle = (top + bottom) / 2
        if rows and rows[-1]["top"] <= middle <= rows[-1]["bottom"]:
            rows[-1]["parts"].append((left, text))
        else:
            rows.append({"top": top, "bottom": bottom, "parts": [(left, text)]})
    return [
        Row(" ".join(text for _, text in sorted(row["parts"])), (row["top"] + row["bottom"]) / 2) for row in rows
    ]


def to_array(image):
    from PyQt6.QtGui import QImage

    image = image.convertToFormat(QImage.Format.Format_RGB888)
    width, height = image.width(), image.height()
    buffer = image.constBits()
    buffer.setsize(image.sizeInBytes())
    rows = numpy.frombuffer(buffer, numpy.uint8).reshape(height, image.bytesPerLine())
    return numpy.ascontiguousarray(rows[:, : width * 3].reshape(height, width, 3)[:, :, ::-1])


def pick_screen(number):
    from PyQt6.QtGui import QGuiApplication

    screens = QGuiApplication.screens()
    return screens[min(max(number - 1, 0), len(screens) - 1)]


def grab(screen, region):
    from . import capture

    area = screen.geometry()
    ratio = screen.devicePixelRatio()
    width, height = round(area.width() * ratio), round(area.height() * ratio)
    box = (area.x() + round(width * region[0]), area.y() + round(height * region[1]), max(1, round(width * region[2])), max(1, round(height * region[3])))
    fast = capture.shrunk(*box, box[2])
    if fast is not None:
        return fast[0]
    shot = screen.grabWindow(
        0,
        int(area.width() * region[0]),
        int(area.height() * region[1]),
        max(1, int(area.width() * region[2])),
        max(1, int(area.height() * region[3])),
    )
    return to_array(shot.toImage())


def load(path):
    from PyQt6.QtGui import QImage

    image = QImage(str(path))
    if image.isNull():
        raise SystemExit(f"cannot read image: {path}")
    return to_array(image)


def crop(image, region):
    height, width = image.shape[:2]
    x, y = int(width * region[0]), int(height * region[1])
    return image[y : y + max(1, int(height * region[3])), x : x + max(1, int(width * region[2]))]

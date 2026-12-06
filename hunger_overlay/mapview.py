from pathlib import Path

from PyQt6.QtCore import QByteArray, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QWidget

from . import hotkey, layers, match, site, store, wiki

ICONS = Path(__file__).resolve().parent / "icons"
FONT = "Malgun Gothic"
QUEST_COLORS = ["#d63031", "#2378dc", "#1e9646", "#c87800", "#8c3cbe"]
TOP = 70
MAX_ZOOM = 6.0
svgs = {}
pictures = {}


def icon(painter, name, rect, color):
    key = (name, color)
    if key not in svgs:
        path = ICONS / f"{name}.svg"
        text = path.read_text(encoding="utf-8").replace("currentColor", color) if path.exists() else ""
        svgs[key] = QSvgRenderer(QByteArray(text.encode()))
    if svgs[key].isValid():
        svgs[key].render(painter, rect)


def stamp(zone):
    found = []
    for x, y in wiki.tiles():
        try:
            found.append(store.wiki_tile(zone, x, y).stat().st_mtime_ns)
        except OSError:
            found.append(0)
    return tuple(found)


def picture(zone):
    key = (zone, stamp(zone))
    if key not in pictures:
        side = 2**wiki.ZOOM
        image = QPixmap(side * wiki.TILE, side * wiki.TILE)
        image.fill(QColor(40, 36, 30))
        painter = QPainter(image)
        found = 0
        for x, y in wiki.tiles():
            tile = QPixmap(str(store.wiki_tile(zone, x, y)))
            if not tile.isNull():
                painter.drawPixmap(x * wiki.TILE, y * wiki.TILE, tile)
                found += 1
        painter.end()
        for old in [k for k in pictures if k[0] == zone]:
            del pictures[old]
        pictures[key] = image if found else None
    return pictures[key]


def quest_names():
    return {q["id"]: q.get("name") or q.get("name_en") or q["id"] for q in store.site_data().get("quests", []) if isinstance(q, dict) and q.get("id")}


def shape(painter, point, index, r):
    x, y = point.x(), point.y()
    form = index % 4
    if form == 0:
        painter.drawEllipse(point, r, r)
    elif form == 1:
        painter.drawRoundedRect(QRectF(x - r, y - r, 2 * r, 2 * r), r * 0.3, r * 0.3)
    elif form == 2:
        painter.drawPolygon(QPolygonF([QPointF(x, y - r * 1.2), QPointF(x + r * 1.1, y + r * 0.85), QPointF(x - r * 1.1, y + r * 0.85)]))
    else:
        painter.drawPolygon(QPolygonF([QPointF(x, y - r * 1.25), QPointF(x + r * 1.25, y), QPointF(x, y + r * 1.25), QPointF(x - r * 1.25, y)]))


class MapWindow(QWidget):
    closed = pyqtSignal()

    def __init__(self, config, results):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.config = config
        self.results = results
        self.zone = config.get("map_zone") if config.get("map_zone") in wiki.ZONES else ""
        saved = config.get("map_layers")
        self.shown = set(saved) if isinstance(saved, list) else set(layers.defaults())
        self.floor = config.get("map_floor") if config.get("map_floor") in layers.FLOORS else "all"
        self.zoom, self.center = 1.0, [0.5, 0.5]
        self.hits, self.press, self.moved, self.panning = [], None, False, False
        self.tips, self.cursor = [], None
        if not self.zone:
            self.zone = self.best_zone()

    def best_zone(self):
        sources = store.site_data().get("sources", {})
        chosen = match.choose_map(self.results, self.config.get("zone", ""), sources)
        return chosen if chosen in wiki.ZONES else next(iter(wiki.ZONES))

    def save(self):
        self.config.update(map_zone=self.zone, map_layers=sorted(self.shown), map_floor=self.floor)
        try:
            store.save_config(self.config)
        except OSError:
            pass

    def sizes(self):
        wide = self.width() >= 1600
        return (40, 380, 40) if wide else (16, 300, 20)

    def area(self):
        left, side, gap = self.sizes()
        return QRectF(left + side + gap, TOP, max(self.width() - 2 * (left + side + gap), 100), self.height() - TOP - 60)

    def frame(self):
        area = self.area()
        base = min(area.width(), area.height())
        size = base * self.zoom
        return QRectF(area.center().x() - self.center[0] * size, area.center().y() - self.center[1] * size, size, size)

    def to_screen(self, x, y, frame):
        return QPointF(frame.x() + x * frame.width(), frame.y() + y * frame.height())

    def clamp(self):
        self.zoom = min(max(self.zoom, 1.0), MAX_ZOOM)
        area = self.area()
        size = min(area.width(), area.height()) * self.zoom
        center = []
        for value, length in zip(self.center, (area.width(), area.height())):
            half = length / 2 / size
            center.append(0.5 if half >= 0.5 else min(max(value, half), 1 - half))
        self.center = center

    def zoom_at(self, point, factor):
        frame = self.frame()
        before = ((point.x() - frame.x()) / frame.width(), (point.y() - frame.y()) / frame.height())
        self.zoom *= factor
        self.clamp()
        frame = self.frame()
        after = ((point.x() - frame.x()) / frame.width(), (point.y() - frame.y()) / frame.height())
        self.center = [self.center[0] + before[0] - after[0], self.center[1] + before[1] - after[1]]
        self.clamp()
        self.update()

    def set_zone(self, zone):
        self.zone, self.zoom, self.center = zone, 1.0, [0.5, 0.5]
        self.save()
        self.update()

    def toggle(self, cat):
        self.shown ^= {cat}
        self.save()
        self.update()

    def set_floor(self, floor):
        self.floor = floor
        self.save()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.hits = []
        painter.fillRect(self.rect(), QColor(0, 0, 0, 200))
        zone = store.wiki_zone(self.zone)
        sources = store.site_data().get("sources", {})
        quests = layers.tracked(self.results, sources, self.zone, zone, self.floor) if zone else []
        self.draw_map(painter, zone, quests)
        self.draw_left(painter, zone)
        self.draw_right(painter, quests)
        self.draw_hint(painter)
        self.draw_tip(painter)
        painter.end()

    def text(self, painter, rect, value, size=11, color="#e8e2d4", bold=False, align=Qt.AlignmentFlag.AlignVCenter):
        painter.setFont(QFont(FONT, size, QFont.Weight.Bold if bold else QFont.Weight.Normal))
        painter.setPen(QColor(color))
        painter.drawText(rect, int(align), value)

    def box(self, painter, rect):
        painter.setPen(QPen(QColor(255, 255, 255, 28), 1))
        painter.setBrush(QColor(18, 16, 14, 230))
        painter.drawRoundedRect(rect, 10, 10)

    def pin(self, painter, point, glyph, color, r):
        painter.setPen(QPen(QColor(color), 2))
        painter.setBrush(QColor(20, 18, 16, 235))
        painter.drawEllipse(point, r, r)
        s = r * 1.15
        icon(painter, glyph, QRectF(point.x() - s / 2, point.y() - s / 2, s, s), color)

    def badge(self, painter, point, number, r=12):
        painter.setPen(QPen(QColor("white"), 2.5))
        painter.setBrush(QColor(QUEST_COLORS[(number - 1) % len(QUEST_COLORS)]))
        painter.drawEllipse(point, r, r)
        self.text(painter, QRectF(point.x() - r, point.y() - r, 2 * r, 2 * r), str(number), 11, "white", True, Qt.AlignmentFlag.AlignCenter)

    def counted(self, painter, point, n, fill, ink, index):
        r = layers.radius(n)
        painter.setPen(QPen(QColor(20, 18, 16, 230), 2))
        painter.setBrush(QColor(fill))
        shape(painter, point, index, r)
        self.text(painter, QRectF(point.x() - r, point.y() - r, 2 * r, 2 * r), str(n), 10, ink, True, Qt.AlignmentFlag.AlignCenter)
        return r

    def cell(self):
        return 14 if self.zoom >= MAX_ZOOM else 48

    def draw_map(self, painter, zone, quests):
        area = self.area()
        painter.save()
        painter.setClipRect(area)
        self.tips = []
        frame = self.frame()
        if not self.backdrop(painter, zone, area, frame):
            painter.restore()
            return
        kinds = zone["kinds"]
        style = {cat: (glyph, color) for cat, _, glyph, color, _ in layers.LAYERS}
        markers = layers.visible(zone, self.shown, self.floor)
        named = quest_names()
        labels, dense = [], {}
        for m in markers:
            cat = kinds[m[0]]["cat"]
            point = self.to_screen(m[1], m[2], frame)
            if not area.adjusted(-20, -20, 20, 20).contains(point):
                continue
            if cat in layers.DENSE:
                dense.setdefault(cat, []).append((point.x(), point.y(), layers.kind_name(kinds[m[0]])))
                continue
            self.tips.append((point, 10, layers.tip(kinds[m[0]], m, named)))
            if cat == "location":
                painter.setPen(QPen(QColor("#1b1712"), 1.5))
                painter.setBrush(QColor(style[cat][1]))
                painter.drawPolygon(QPolygonF([QPointF(point.x(), point.y() - 6), QPointF(point.x() + 6, point.y()), QPointF(point.x(), point.y() + 6), QPointF(point.x() - 6, point.y())]))
                labels.append((point, layers.kind_name(kinds[m[0]])))
            elif cat in style:
                self.pin(painter, point, style[cat][0], style[cat][1], 9)
        for cat, points in dense.items():
            for x, y, items in layers.cluster(points, self.cell()):
                point = QPointF(x, y)
                self.tips.append((point, 8 if len(items) == 1 else layers.radius(len(items)), layers.group_tip(cat, [item[2] for item in items])))
                if len(items) == 1:
                    self.pin(painter, point, style[cat][0], style[cat][1], 7)
                    continue
                r = layers.radius(len(items))
                painter.setPen(QPen(QColor(style[cat][1]), 2))
                painter.setBrush(QColor(20, 18, 16, 235))
                painter.drawEllipse(point, r, r)
                self.text(painter, QRectF(x - r, y - r, 2 * r, 2 * r), str(len(items)), 10, "#f1e7cf", True, Qt.AlignmentFlag.AlignCenter)
                self.hits.append((QRectF(x - r, y - r, 2 * r, 2 * r), ("cluster", point)))
        names = self.kind_names(quests)
        for quest in quests:
            for kind in quest["kinds"]:
                index = names.index(kind["name"])
                fill = layers.KIND_COLORS[index % len(layers.KIND_COLORS)]
                ink = "#2a2118" if index % len(layers.KIND_COLORS) in (1, 7) else "#ffffff"
                points = [self.to_screen(x, y, frame) for x, y in kind["points"]]
                points = [(p.x(), p.y()) for p in points if area.adjusted(-20, -20, 20, 20).contains(p)]
                what = "\n".join([f"{quest['number']}. {quest['result'].quest.get('name', '')}", kind["name"]] + [f"{name} {chance:.0f}%" if isinstance(chance, (int, float)) else name for _, name, chance in kind["items"]])
                for x, y, items in layers.cluster(points, self.cell()):
                    point = QPointF(x, y)
                    self.tips.append((point, 7 if len(items) == 1 else layers.radius(len(items)), what + (f"\n{len(items)}곳" if len(items) > 1 else "")))
                    if len(items) == 1:
                        painter.setPen(QPen(QColor(20, 18, 16, 230), 1.5))
                        painter.setBrush(QColor(fill))
                        shape(painter, point, index, 5)
                        continue
                    r = self.counted(painter, point, len(items), fill, ink, index)
                    self.hits.append((QRectF(x - r, y - r, 2 * r, 2 * r), ("cluster", point)))
        for point, name in labels:
            font = QFont(FONT, 10, QFont.Weight.Bold)
            rect = QRectF(point.x() + 9, point.y() - 10, QFontMetrics(font).horizontalAdvance(name) + 10, 20)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(20, 18, 16, 190))
            painter.drawRoundedRect(rect, 4, 4)
            self.text(painter, rect.adjusted(5, 0, 0, 0), name, 10, "#f1e7cf", True)
        for quest in quests:
            color = QColor(QUEST_COLORS[(quest["number"] - 1) % len(QUEST_COLORS)])
            result = quest["result"]
            what = "\n".join([f"{quest['number']}. {result.quest.get('name', '')}"] + [result.quest["objectives"][step.index].get("text", "") for step in result.steps])
            for x, y in quest["spots"]:
                point = self.to_screen(x, y, frame)
                self.tips.append((point, 22, what))
                painter.setPen(QPen(color, 3))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(point, 20, 20)
                self.badge(painter, QPointF(point.x() + 15, point.y() - 15), quest["number"])
        painter.restore()
        self.border(painter, area)

    def tip_at(self, point):
        area = self.area()
        if point is None or not area.contains(point):
            return None
        best = None
        for center, r, text in self.tips:
            if not area.contains(center):
                continue
            gap = ((center.x() - point.x()) ** 2 + (center.y() - point.y()) ** 2) ** 0.5
            if gap <= r + 4 and text and (best is None or gap <= best[0]):
                best = (gap, text)
        return best[1] if best else None

    def draw_tip(self, painter):
        text = self.tip_at(self.cursor)
        if not text:
            return
        lines = text.split("\n")
        bold = QFontMetrics(QFont(FONT, 10, QFont.Weight.Bold))
        plain = QFontMetrics(QFont(FONT, 10))
        width = max([bold.horizontalAdvance(lines[0])] + [plain.horizontalAdvance(line) for line in lines[1:]]) + 20
        height = 20 * len(lines) + 12
        x, y = self.cursor.x() + 16, self.cursor.y() + 16
        if x + width > self.width():
            x = self.cursor.x() - 16 - width
        if y + height > self.height():
            y = self.cursor.y() - 16 - height
        self.box(painter, QRectF(x, y, width, height))
        for row, line in enumerate(lines):
            self.text(painter, QRectF(x + 10, y + 6 + 20 * row, width - 20, 20), line, 10, "#f1e7cf" if row == 0 else "#d6cdbb", row == 0)

    def backdrop(self, painter, zone, area, frame):
        image = picture(self.zone) if zone else None
        if image is None:
            self.text(painter, area, "지도 자료가 없어요.\n트레이 메뉴 → 퀘스트 자료 받기", 14, "#e8e2d4", True, Qt.AlignmentFlag.AlignCenter)
            return False
        painter.drawPixmap(frame, image, QRectF(image.rect()))
        return True

    def border(self, painter, area):
        painter.setPen(QPen(QColor(255, 255, 255, 40), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(area)

    def kind_names(self, quests):
        return list(dict.fromkeys(kind["name"] for quest in quests for kind in quest["kinds"]))

    def tab(self, painter, rect, label, on, action):
        painter.setPen(QPen(QColor("#c0392b") if on else QColor(255, 255, 255, 40), 1.5))
        painter.setBrush(QColor(192, 57, 43, 60) if on else QColor(255, 255, 255, 10))
        painter.drawRoundedRect(rect, 6, 6)
        self.text(painter, rect, label, 10, "#ffffff" if on else "#bdb5a6", on, Qt.AlignmentFlag.AlignCenter)
        self.hits.append((rect, action))

    def draw_left(self, painter, zone):
        left, side, _ = self.sizes()
        self.box(painter, QRectF(left, TOP, side, self.height() - TOP - 60))
        x, y, inner = left + 16, TOP + 18, side - 32
        width = (inner - 16) / len(wiki.ZONES)
        for i, zone_name in enumerate(wiki.ZONES):
            title = store.wiki_zone(zone_name).get("name") or site.ZONES.get(zone_name, zone_name)
            self.tab(painter, QRectF(x + i * (width + 8), y, width, 34), title, zone_name == self.zone, ("zone", zone_name))
        y += 48
        icon(painter, "layers", QRectF(x, y + 7, 18, 18), "#bdb5a6")
        found = layers.counts(zone, "all") if zone else {}
        surface = layers.counts(zone, "surface") if zone else {}
        totals = {"all": sum(found.values()), "surface": sum(surface.values())}
        totals["dungeon"] = totals["all"] - totals["surface"]
        width = (inner - 28 - 16) / 3
        for i, (floor, label) in enumerate((("all", "전체"), ("surface", "지상"), ("dungeon", "던전"))):
            self.tab(painter, QRectF(x + 28 + i * (width + 8), y, width, 32), f"{label} {totals[floor]:,}", floor == self.floor, ("floor", floor))
        y += 50
        here = layers.counts(zone, self.floor) if zone else {}
        bottom = self.height() - 60 - 12
        step = max(28, min(48, (bottom - y) / len(layers.LAYERS)))
        height = step - 6
        for cat, label, glyph, color, _ in layers.LAYERS:
            on = cat in self.shown
            row = QRectF(x, y, inner, height)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 14 if on else 5))
            painter.drawRoundedRect(row, 6, 6)
            r = min(13, height / 2 - 3)
            self.pin(painter, QPointF(x + 21, y + height / 2), glyph, color if on else "#6b655c", r)
            self.text(painter, QRectF(x + 44, y, 180, height), label, 11 if height >= 36 else 10, "#eee6d6" if on else "#7d766b", on)
            self.text(painter, QRectF(x + inner - 130, y, 90, height), f"{here.get(cat, 0):,}", 10, "#bdb5a6" if on else "#6b655c", False, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
            icon(painter, "eye" if on else "eye-off", QRectF(x + inner - 28, y + height / 2 - 9, 18, 18), "#d6cdbb" if on else "#5f594f")
            self.hits.append((row, ("layer", cat)))
            y += step

    def draw_right(self, painter, quests):
        edge, side, _ = self.sizes()
        left = self.width() - edge - side
        self.box(painter, QRectF(left, TOP, side, self.height() - TOP - 60))
        x, y, inner = left + 18, TOP + 18, side - 36
        icon(painter, "target", QRectF(x, y + 4, 20, 20), "#e9a23b")
        self.text(painter, QRectF(x + 28, y, inner, 28), "추적 중인 퀘스트", 12, "#f1e7cf", True)
        close = QRectF(left + side - 40, TOP + 14, 26, 26)
        icon(painter, "x", close.adjusted(4, 4, -4, -4), "#bdb5a6")
        self.hits.append((close, ("close", None)))
        y += 44
        if not quests:
            self.text(painter, QRectF(x, y, inner, 60), "추적 중인 퀘스트가 없어요.\n퀘스트 창이 보이면 자동으로 채워져요.", 10, "#9d9587", False, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            return
        names = self.kind_names(quests)
        bottom = self.height() - 130
        for quest in quests:
            if y > bottom:
                break
            result = quest["result"]
            self.badge(painter, QPointF(x + 12, y + 13), quest["number"])
            metrics = QFontMetrics(QFont(FONT, 12, QFont.Weight.Bold))
            self.text(painter, QRectF(x + 32, y, inner - 32, 26), metrics.elidedText(result.quest["name"], Qt.TextElideMode.ElideRight, int(inner - 32)), 12, "#ecc878", True)
            y += 30
            for step in result.steps:
                if y > bottom:
                    break
                line = result.quest["objectives"][step.index]["text"]
                if step.progress:
                    line += f"  {step.progress[0]}/{step.progress[1]}"
                metrics = QFontMetrics(QFont(FONT, 10))
                self.text(painter, QRectF(x + 32, y, inner - 32, 22), metrics.elidedText(line, Qt.TextElideMode.ElideRight, int(inner - 32)), 10)
                y += 24
            for kind in quest["kinds"]:
                if y > bottom:
                    break
                index = names.index(kind["name"])
                painter.setPen(QPen(QColor(20, 18, 16, 230), 1.5))
                painter.setBrush(QColor(layers.KIND_COLORS[index % len(layers.KIND_COLORS)]))
                shape(painter, QPointF(x + 40, y + 11), index, 6)
                self.text(painter, QRectF(x + 54, y, inner - 190, 22), kind["name"], 10)
                icon(painter, "map-pin", QRectF(x + inner - 130, y + 4, 14, 14), "#9d9587")
                self.text(painter, QRectF(x + inner - 112, y, 50, 22), str(len(kind["points"])), 10, "#bdb5a6")
                several = len(kind["items"]) > 1
                if kind["chance"] is not None and not several:
                    icon(painter, "package", QRectF(x + inner - 60, y + 4, 14, 14), "#9d9587")
                    self.text(painter, QRectF(x + inner - 42, y, 50, 22), f"{kind['chance']:.0f}%", 10, "#bdb5a6")
                y += 26
                for _, item, chance in kind["items"] if several else []:
                    if y > bottom:
                        break
                    metrics = QFontMetrics(QFont(FONT, 9))
                    self.text(painter, QRectF(x + 54, y - 2, inner - 130, 20), metrics.elidedText(item, Qt.TextElideMode.ElideRight, int(inner - 130)), 9, "#9d9587")
                    if chance is not None:
                        icon(painter, "package", QRectF(x + inner - 60, y + 1, 13, 13), "#9d9587")
                        self.text(painter, QRectF(x + inner - 42, y - 2, 50, 20), f"{chance:.0f}%", 9, "#9d9587")
                    y += 20
            y += 14
        y = self.height() - 112
        painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
        painter.drawLine(QPointF(x, y), QPointF(x + inner, y))
        icon(painter, "map-pin", QRectF(x, y + 14, 14, 14), "#9d9587")
        self.text(painter, QRectF(x + 20, y + 10, 120, 22), "지도 위 개수", 9, "#9d9587")
        icon(painter, "package", QRectF(x + 130, y + 14, 14, 14), "#9d9587")
        self.text(painter, QRectF(x + 150, y + 10, inner - 150, 22), "상자 하나에서 나올 확률", 9, "#9d9587")

    def draw_hint(self, painter):
        keys = [("휠", "확대"), ("끌기", "이동")]
        if hotkey.parse(self.config.get("map_hotkey", "")):
            keys.insert(0, (self.config["map_hotkey"], "열기/닫기"))
        font = QFont(FONT, 10, QFont.Weight.Bold)
        widths = [QFontMetrics(font).horizontalAdvance(k) + 14 + 8 + QFontMetrics(QFont(FONT, 10)).horizontalAdvance(w) + 28 for k, w in keys]
        total = sum(widths) + 20
        rect = QRectF(self.width() / 2 - total / 2, self.height() - 46, total, 34)
        self.box(painter, rect)
        cx = rect.x() + 16
        for (key, what), width in zip(keys, widths):
            kw = QFontMetrics(font).horizontalAdvance(key) + 14
            chip = QRectF(cx, rect.y() + 6, kw, 22)
            painter.setPen(QPen(QColor(255, 255, 255, 70), 1))
            painter.setBrush(QColor(255, 255, 255, 18))
            painter.drawRoundedRect(chip, 4, 4)
            self.text(painter, chip, key, 10, "#f1e7cf", True, Qt.AlignmentFlag.AlignCenter)
            self.text(painter, QRectF(cx + kw + 8, rect.y(), 80, 34), what, 10, "#d6cdbb")
            cx += width

    def hit(self, point):
        for rect, action in reversed(self.hits):
            if rect.contains(point):
                return action
        return None

    def act(self, action):
        kind, value = action
        if kind == "zone":
            self.set_zone(value)
        elif kind == "floor":
            self.set_floor(value)
        elif kind == "layer":
            self.toggle(value)
        elif kind == "close":
            self.hide()
        elif kind == "cluster":
            self.zoom_at(value, 2.0)

    def wheelEvent(self, event):
        point = event.position()
        if self.area().contains(point):
            self.zoom_at(point, 1.25 if event.angleDelta().y() > 0 else 0.8)

    def mousePressEvent(self, event):
        self.press, self.moved = event.position(), False
        self.panning = self.area().contains(self.press)

    def hover(self, point):
        before = self.tip_at(self.cursor)
        self.cursor = point
        if self.tip_at(point) != before or before:
            self.update()

    def leaveEvent(self, event):
        self.hover(None)

    def mouseMoveEvent(self, event):
        if self.press is None or not event.buttons():
            self.hover(event.position())
            return
        point = event.position()
        delta = point - self.press
        if not self.moved and abs(delta.x()) + abs(delta.y()) < 5:
            return
        self.moved = True
        self.cursor = None
        if self.panning:
            frame = self.frame()
            self.center = [self.center[0] - delta.x() / frame.width(), self.center[1] - delta.y() / frame.height()]
            self.clamp()
            self.press = point
            self.update()

    def mouseReleaseEvent(self, event):
        if self.press is not None and not self.moved:
            action = self.hit(event.position())
            if action:
                self.act(action)
        self.press = None
        self.hover(event.position())

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()

    def hideEvent(self, event):
        self.closed.emit()
        super().hideEvent(event)

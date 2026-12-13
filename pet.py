"""Питомец Flint: чиби-тануки на двух лапах. Рисуется кодом или берётся из папки sprites."""
import appearance as ap
import math
import random
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, Signal, QPoint
from PySide6.QtGui import (QPainter, QColor, QPainterPath, QPen, QGuiApplication,
                           QFont, QRadialGradient, QPixmap, QIcon, QMovie)
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QApplication

W, H = 140, 170
SPRITES_DIR = Path(__file__).resolve().parent / "sprites"
STATES = ("idle", "walk", "sit", "sleep", "think", "talk", "happy")

TAN = QColor("#e9b87c")
TAN_LIGHT = QColor("#f6d3a1")
BROWN = QColor("#6b4430")
BROWN_DARK = QColor("#4a2e20")
WHITE = QColor("#fbf7f0")
CLAW = QColor("#1e1a1a")
PAD = QColor("#f29a8c")
EYE = QColor("#3d8ee8")
EYE_DARK = QColor("#1b3d73")
KIMONO = QColor("#f2b45a")
KIMONO_DARK = QColor("#d8913a")
COLLAR = QColor("#2e2622")
TONGUE = QColor("#ef7f8f")
MOUTH = QColor("#5a2328")

MAID = QColor("#2a2430")
BOW = QColor("#d8435f")
BRIEFS = QColor("#7ec8e3")
HOODIE = QColor("#5c9e6e")
JEANS = QColor("#3f5a8a")
PAJAMA = QColor("#5b7fd1")
STOCK_PINK = QColor("#f07aa0")

IDLE_LINES = ["*зевает*", "*нюхает курсор*", "Может, чем-нибудь помочь? 🍃",
              "*поправляет белую чёлку*", "Тут уютно у тебя на рабочем столе",
              "*распушает полосатый хвост*", "*разглядывает свои коготки*"]
PAT_LINES = ["*довольно жмурится* ♥", "Ещё! Ещё! ♥", "*мурчит по-тануковски*", "Хе-хе, щекотно!"]


# ---------------------------------------------------------------- части тела
HELD_LINES = ["Эй! Поставь меня! 😳", "*болтает лапками в воздухе*", "Высоко-о-о!",
              "*прижимает уши* Только не урони!", "Куда мы летим?!"]
LAND_LINES = ["*приземляется на лапки* Та-дам!", "Уфф… *отряхивается*", "*пошатывается* Голова кружится…"]
DRESS_LINES = ["*переодевается* Ну как я тебе? ✨", "*крутится перед зеркалом*",
               "Новый образ! *смущённо виляет хвостом*"]


def _ell(p, cx, cy, rx, ry, color, rot=0.0):
    p.save()
    p.translate(cx, cy)
    p.rotate(rot)
    p.setBrush(color)
    p.drawEllipse(QRectF(-rx, -ry, rx * 2, ry * 2))
    p.restore()


def _tail(p, angle):
    """Большой полосатый хвост с белым кончиком."""
    p.save()
    p.translate(56, 134)
    p.rotate(angle)
    path = QPainterPath()
    path.addEllipse(QRectF(-52, -17, 56, 34))
    p.setClipPath(path)
    p.fillPath(path, TAN_LIGHT)
    p.setBrush(BROWN)
    for x in (-18, -34):
        p.drawRect(QRectF(x, -20, 9, 40))
    p.setBrush(WHITE)
    p.drawRect(QRectF(-56, -20, 12, 40))
    p.restore()


def _body_path():
    path = QPainterPath()
    path.addEllipse(QRectF(48, 94, 44, 46))
    return path


def _leg_style(outfit):
    """(цвет ноги/чулка, цвет полосок или None)"""
    return {
        "maid": (QColor("#f4f1f6"), None),
        "underwear": (QColor("#ffffff"), STOCK_PINK),
        "hoodie": (JEANS, None),
        "pajama": (PAJAMA, None),
    }.get(outfit, (BROWN_DARK, None))


def _leg(p, x, top, lift, outfit):
    color, stripe = _leg_style(outfit)
    path = QPainterPath()
    path.addRoundedRect(QRectF(x - 9, top - lift, 18, 22), 8, 8)
    p.fillPath(path, color)
    if stripe is not None:
        p.save()
        p.setClipPath(path)
        p.setBrush(stripe)
        for i in range(4):
            p.drawRect(QRectF(x - 10, top - lift + 1 + i * 5.5, 20, 2.6))
        p.restore()
    fy = top + 20 - lift
    p.setBrush(WHITE)
    p.drawEllipse(QRectF(x - 11, fy - 4, 22, 11))
    p.setBrush(CLAW)
    for dx in (-6, 0, 6):
        p.drawEllipse(QPointF(x + dx, fy + 6), 1.5, 2.0)


def _sole(p, x, y, outfit):
    color, stripe = _leg_style(outfit)
    p.setBrush(color)
    p.drawEllipse(QRectF(x - 9, y - 18, 18, 18))
    if stripe is not None:
        p.setBrush(stripe)
        p.drawEllipse(QRectF(x - 6, y - 15, 12, 4))
    p.setBrush(WHITE)
    p.drawEllipse(QPointF(x, y), 10, 11)
    p.setBrush(PAD)
    p.drawEllipse(QPointF(x, y + 3), 5, 4)
    for dx, dy in ((-5.5, -4), (0, -6.5), (5.5, -4)):
        p.drawEllipse(QPointF(x + dx, y + dy), 2.2, 2.5)


def _arm(p, sx, sy, angle, pads=False, outfit="classic"):
    p.save()
    p.translate(sx, sy)
    p.rotate(angle)
    sleeve = {"hoodie": HOODIE, "pajama": PAJAMA}.get(outfit)
    p.setBrush(sleeve if sleeve is not None else BROWN)
    p.drawRoundedRect(QRectF(-6, -4, 12, 28), 6, 6)
    if sleeve is not None:                          # манжета
        p.setBrush(sleeve.darker(125))
        p.drawRoundedRect(QRectF(-6.5, 15, 13, 5), 2, 2)
    if outfit == "maid":                            # пышный рукав
        p.setBrush(MAID)
        p.drawEllipse(QPointF(0, 3), 8.5, 7.5)
        p.setBrush(WHITE)
        p.drawRoundedRect(QRectF(-7, 9, 14, 2.5), 1, 1)
    p.setBrush(WHITE)
    p.drawEllipse(QPointF(0, 25), 7.5, 7.5)
    if pads:
        p.setBrush(PAD)
        p.drawEllipse(QPointF(0, 23.5), 3.2, 2.8)
    p.setBrush(CLAW)
    for dx in (-4, 0, 4):
        p.drawEllipse(QPointF(dx, 31.5), 1.3, 2.2)
    p.restore()


# ---------------------------------------------------------------- одежда на теле
OUTFITS = {
    "classic": ("Оранжевое кимоно", "#f2b45a", "#d8913a", "#ffffff"),
    "fur": ("Без одежды",),
    "maid": ("Костюм горничной",),
    "underwear": ("Трусы и чулки",),
    "pajama": ("Пижама",),
    "hoodie": ("Худи и джинсы",),
    "mage": ("Звёздный маг", "#6553b0", "#382965", "#ffda78"),
    "sailor": ("Морячок", "#f9f8ed", "#244887", "#ed4c54"),
    "forest": ("Лесной эльф", "#449573", "#185955", "#c9eb79"),
    "royal": ("Маленький принц", "#bc394f", "#782747", "#ffcf59"),
    "chef": ("Шеф-повар", "#fff7e6", "#d4c4b7", "#c93539"),
    "winter": ("Зимняя прогулка", "#3b96bb", "#205073", "#ff6851"),
    "gent": ("Джентльмен", "#38465d", "#192338", "#49d6c5"),
    "berry": ("Клубничка", "#ec5266", "#aa284d", "#82bc50"),
}


def _patch(p, color, *points):
    shape = QPainterPath(QPointF(*points[0]))
    for pt in points[1:]:
        shape.lineTo(*pt)
    shape.closeSubpath()
    p.fillPath(shape, color)


def _band(p, color, x, y, w, h, r=2):
    p.setBrush(color)
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def _star(p, x, y, size, color):
    _patch(p, color, *((x + math.sin(i * math.pi / 5) * size * (0.48 if i % 2 else 1),
                        y - math.cos(i * math.pi / 5) * size * (0.48 if i % 2 else 1))
                       for i in range(10)))


def _outfit(p, key, cloth, dark, trim):
    _band(p, dark, 57, 85, 26, 12, 4)
    _band(p, dark, 47, 92, 46, 43, 13)
    _band(p, cloth, 47, 92, 46, 39, 12)
    if key in ("sailor", "gent", "chef"):
        if key == "gent":
            _patch(p, WHITE, (56, 93), (84, 93), (70, 124))
            for side in (-1, 1):
                _patch(p, dark, (70+side*14, 93), (70+side*16, 105),
                       (70+side*10, 106), (70+side*13, 111), (70, 124))
        elif key == "sailor":
            for y in (118, 125):
                _band(p, dark, 52, y, 36, 3)
            _patch(p, dark, (49, 95), (91, 95), (70, 115))
            _patch(p, WHITE, (57, 95), (83, 95), (70, 107))
            _patch(p, trim, (70, 107), (75, 120), (70, 117), (65, 120))
        else:
            for x in (64, 76):
                for y in (114, 122):
                    _ell(p, x, y, 2, 2, COLLAR)
        for side in (-1, 1):
            _ell(p, 70+side*6, 104, 7, 4.5, trim, -side*20)
        _ell(p, 70, 104, 4, 4, dark)
    elif key == "winter":
        for y in (114, 123):
            _band(p, dark, 53, y, 34, 2)
        _band(p, WHITE, 69, 102, 2, 29)
        _band(p, trim, 75, 98, 10, 29, 4)
        _band(p, WHITE, 75, 118, 10, 3)
        _band(p, trim, 45, 90, 50, 16, 8)
        for x in (56, 68, 80):
            _band(p, WHITE, x, 91, 4, 14)
    elif key == "berry":
        for x in (58, 70, 82):
            for y in (111, 123):
                _ell(p, x, y, 1.6, 2.5, TAN_LIGHT, 18)
        for x in range(-2, 3):
            _ell(p, 70+x*8, 97, 5, 10, trim, -x*24)
    else:
        _patch(p, dark, (50, 94), (90, 94), (70, 124))
        _band(p, trim, 51, 121, 38, 4)
        if key == "royal":
            for x in range(50, 91, 8):
                _ell(p, x, 101-abs(70-x)*0.3, 6, 6, WHITE)
            _ell(p, 70, 105, 6, 7, trim)
            _ell(p, 70, 105, 3, 4, EYE)
        elif key == "forest":
            _patch(p, BROWN, (83, 94), (89, 99), (56, 131), (51, 125))
            _ell(p, 70, 104, 5, 10, trim, 42)
        else:
            _star(p, 70, 106, 10, trim)
            for x in (57, 83):
                _star(p, x, 115, 4, trim)


def _hat(p, key, cloth, dark, trim):
    if key == "mage":
        _patch(p, cloth, (-24,-24), (-9,-45), (13,-49), (23,-39), (11,-41), (23,-24))
        _ell(p, 0,-24, 34,6, dark)
        _band(p, trim, -22,-31,44,4)
        _star(p, -4,-39,7,trim)
        _star(p, 23,-37,5,trim)
    elif key == "sailor":
        _ell(p, 0,-34,24,11,dark)
        _ell(p, 0,-36,24,10,cloth)
        _band(p, dark,-21,-32,42,9,4)
        _ell(p, 0,-46,5,3,trim)
        _star(p, 0,-28,6,TAN)
    elif key == "forest":
        _patch(p, cloth, (-28,-24), (-16,-39), (5,-45), (29,-31), (24,-23))
        _ell(p, 0,-25,29,5,dark,-5)
        _ell(p, 18,-39,6,15,trim,47)
        _ell(p, 13,-34,2,10,WHITE,47)
        _ell(p, 10,-28,4,4,TAN)
    elif key == "royal":
        _patch(p, trim, (-17,-28), (-21,-44), (-9,-37), (0,-48), (9,-37), (21,-44), (17,-28))
        for x,y in ((-21,-44),(0,-48),(21,-44)):
            _ell(p,x,y,2.7,2.7,trim)
        _band(p, BROWN,-18,-31,36,5)
        _band(p, trim,-18,-32,36,4)
        _patch(p, cloth, (0,-42),(5,-37),(0,-32),(-5,-37))
    elif key == "chef":
        _band(p, dark,-21,-41,42,18,4)
        _band(p, cloth,-21,-41,42,16,4)
        for x in (-16,0,16):
            _ell(p,x,-37 if x else -41,12,9,dark)
            _ell(p,x,-39 if x else -42,12,9,cloth)
        _band(p, trim,-21,-29,42,3)
    elif key in ("winter","berry"):
        _ell(p,0,-31,24,12,cloth)
        _band(p,dark,-27,-29,54,10,5)
        if key == "winter":
            _ell(p,0,-44,7,7,WHITE)
            _band(p,trim,-25,-35,50,5)
            for x in range(-20,21,8):
                _band(p,cloth,x,-28,3,8)
        else:
            for x in (-1,0,1):
                _ell(p,x*7,-43,4,8,trim,x*61)
            for x in range(-16,17,8):
                _ell(p,x,-34+(x%16==0)*3,1.6,2.4,TAN_LIGHT,18)
    elif key == "gent":
        _band(p, dark,-18,-49,36,25,5)
        _band(p, cloth,-15,-47,8,20,4)
        _band(p, trim,-18,-35,36,6)
        _ell(p,0,-26,28,5,dark)
        p.save()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(trim, 2))
        p.drawEllipse(QPointF(13,2),10,10)
        p.drawLine(QPointF(22,6), QPointF(27,18))
        p.restore()




def _kimono(p):
    top = QPainterPath()
    top.addRoundedRect(QRectF(47, 93, 46, 24), 10, 10)
    p.fillPath(top, KIMONO)
    p.setBrush(KIMONO_DARK)
    p.drawRoundedRect(QRectF(47, 112, 46, 5), 2, 2)
    collar = QPainterPath(QPointF(59, 93))
    collar.lineTo(70, 109)
    collar.lineTo(81, 93)
    collar.closeSubpath()
    p.fillPath(collar, COLLAR)
    fur = QPainterPath(QPointF(64, 93))
    fur.lineTo(70, 103)
    fur.lineTo(76, 93)
    fur.closeSubpath()
    p.fillPath(fur, WHITE)
    p.setPen(QPen(WHITE, 3, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(50, 117), QPointF(90, 117))
    p.setPen(Qt.NoPen)
    p.setBrush(WHITE)
    p.drawEllipse(QPointF(70, 118), 4.5, 3.8)
    p.drawEllipse(QPointF(63.5, 120.5), 3.2, 2.6)
    p.drawEllipse(QPointF(76.5, 120.5), 3.2, 2.6)


def _maid(p):
    skirt = QPainterPath(QPointF(50, 109))
    skirt.lineTo(90, 109)
    skirt.quadTo(99, 126, 101, 140)
    skirt.lineTo(39, 140)
    skirt.quadTo(41, 126, 50, 109)
    skirt.closeSubpath()
    p.fillPath(skirt, MAID)
    top = QPainterPath()
    top.addRoundedRect(QRectF(48, 93, 44, 22), 10, 10)
    p.fillPath(top, MAID)
    p.setBrush(WHITE)
    for i in range(9):                              # оборки на подоле
        p.drawEllipse(QPointF(41 + i * 7.25, 140), 4, 3)
    apron = QPainterPath()
    apron.addRoundedRect(QRectF(58, 108, 24, 29), 6, 6)
    p.fillPath(apron, WHITE)
    for i in range(4):
        p.drawEllipse(QPointF(60 + i * 6.7, 137), 3, 2.2)
    bib = QPainterPath()
    bib.addRoundedRect(QRectF(61, 98, 18, 13), 4, 4)
    p.fillPath(bib, WHITE)
    p.setPen(QPen(WHITE, 2.5, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(50, 110), QPointF(90, 110))
    p.setPen(Qt.NoPen)
    _ell(p, 64, 95, 5.5, 3, WHITE, 20)              # белый воротничок
    _ell(p, 76, 95, 5.5, 3, WHITE, -20)
    for sx in (-1, 1):                              # бантик
        bow = QPainterPath(QPointF(70, 97))
        bow.lineTo(70 + sx * 8, 93)
        bow.lineTo(70 + sx * 8, 101)
        bow.closeSubpath()
        p.fillPath(bow, BOW)
    p.setBrush(BOW.darker(120))
    p.drawEllipse(QPointF(70, 97), 2.4, 2.4)


def _underwear(p):
    p.save()
    p.setClipPath(_body_path())
    p.setBrush(BRIEFS)
    p.drawRect(QRectF(44, 124, 52, 20))
    p.setBrush(WHITE)
    p.drawRect(QRectF(44, 123, 52, 3.5))            # резинка
    p.setBrush(QColor("#ff8fb1"))
    for x, y in ((59, 132), (71, 136), (82, 131), (65, 128.5)):
        p.drawEllipse(QPointF(x, y), 1.8, 1.8)
    p.restore()


def _hoodie(p):
    p.save()
    p.setClipPath(_body_path())
    p.setBrush(JEANS)
    p.drawRect(QRectF(44, 126, 52, 20))
    p.restore()
    top = QPainterPath()
    top.addRoundedRect(QRectF(46, 93, 48, 38), 12, 12)
    p.fillPath(top, HOODIE)
    p.setBrush(HOODIE.darker(125))
    p.drawRoundedRect(QRectF(47, 126, 46, 6), 3, 3)
    p.drawRoundedRect(QRectF(57, 112, 26, 11), 5, 5)  # карман-кенгуру
    p.setPen(QPen(WHITE, 1.6, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(65, 95), QPointF(64, 107))
    p.drawLine(QPointF(75, 95), QPointF(76, 107))
    p.setPen(Qt.NoPen)
    p.setBrush(WHITE)
    p.drawEllipse(QPointF(64, 108), 1.6, 1.6)
    p.drawEllipse(QPointF(76, 108), 1.6, 1.6)


def _pajama(p):
    p.fillPath(_body_path(), PAJAMA)
    p.save()
    p.setClipPath(_body_path())
    p.setBrush(QColor(255, 255, 255, 170))
    for x, y in ((55, 104), (84, 106), (62, 126), (80, 130), (57, 117), (86, 120), (70, 136)):
        p.drawEllipse(QPointF(x, y), 1.8, 1.8)
    p.setBrush(PAJAMA.darker(120))
    p.drawRect(QRectF(44, 124, 52, 2))              # граница рубашки и штанов
    p.restore()
    collar = QPainterPath(QPointF(61, 93))
    collar.lineTo(70, 102)
    collar.lineTo(79, 93)
    collar.closeSubpath()
    p.fillPath(collar, WHITE)
    p.setBrush(QColor("#f3d36b"))
    for y in (106, 113, 120):
        p.drawEllipse(QPointF(70, y), 1.7, 1.7)


BODY_OUTFITS = {"classic": _kimono, "maid": _maid, "underwear": _underwear,
                "hoodie": _hoodie, "pajama": _pajama}


def _body(p, outfit):
    g = QRadialGradient(QPointF(70, 112), 32)
    g.setColorAt(0, TAN_LIGHT)
    g.setColorAt(1, TAN)
    p.setBrush(g)
    p.drawEllipse(QRectF(48, 94, 44, 46))
    p.setBrush(WHITE)
    p.drawEllipse(QRectF(58, 114, 24, 24))          # белое пузико
    if outfit == "fur":
        return
    if outfit in BODY_OUTFITS:
        BODY_OUTFITS[outfit](p)
    else:
        _outfit(p, outfit, *map(QColor, OUTFITS[outfit][1:]))


# ---------------------------------------------------------------- голова
def _classic_hat(p, outfit, t):
    if outfit == "maid":                            # кружевной ободок
        p.setPen(QPen(QColor("#cfc8d6"), 1))
        p.setBrush(WHITE)
        for x in range(-18, 19, 6):
            p.drawEllipse(QPointF(x, -36 + x * x / 45.0), 4.2, 4.2)
        p.setPen(Qt.NoPen)
        p.setBrush(MAID)
        for x in range(-15, 16, 6):
            p.drawEllipse(QPointF(x, -33.5 + x * x / 45.0), 1.6, 1.6)
    elif outfit == "pajama":                        # ночной колпак
        sway = math.sin(t * 2) * 2
        cap = QPainterPath(QPointF(-21, -28))
        cap.quadTo(-2, -66, 32 + sway, -50)
        cap.quadTo(19, -42, 21, -28)
        cap.closeSubpath()
        p.fillPath(cap, PAJAMA)
        p.setBrush(WHITE)
        p.drawRoundedRect(QRectF(-23, -33, 46, 8), 4, 4)
        p.drawEllipse(QPointF(33 + sway, -49), 5, 5)


def _head(p, t, state, blink, outfit):
    held = state in ("held", "fall")
    closed = (blink and not held) or state == "sleep"
    open_mouth = state == "happy" or (state == "talk" and math.sin(t * 16) > 0)
    look = -1.5 if state == "think" else 0.0

    if outfit == "hoodie":                          # капюшон за головой
        _ell(p, 0, 4, 39, 32, HOODIE.darker(110))

    for sx in (-1, 1):                              # круглые уши (в руках — прижаты)
        p.save()
        p.translate(sx * (27 if held else 25), -18 if held else -20)
        p.rotate(sx * (55 if held else 25))
        p.setBrush(BROWN)
        p.drawEllipse(QRectF(-12, -16, 24, 30))
        p.setBrush(WHITE)
        p.drawEllipse(QRectF(-6, -9, 12, 18))
        p.restore()

    hg = QRadialGradient(QPointF(0, -6), 42)
    hg.setColorAt(0, TAN_LIGHT)
    hg.setColorAt(1, TAN)
    p.setBrush(hg)
    p.drawEllipse(QRectF(-34, -28, 68, 58))
    for sx in (-1, 1):
        tuft = QPainterPath(QPointF(sx * 30, 2))
        tuft.lineTo(sx * 40, 10)
        tuft.lineTo(sx * 32, 12)
        tuft.lineTo(sx * 37, 18)
        tuft.lineTo(sx * 27, 18)
        tuft.closeSubpath()
        p.fillPath(tuft, TAN)
    for sx in (-1, 1):
        _ell(p, sx * 13, 2, 12.5, 10, BROWN_DARK, sx * 18)
    _ell(p, 0, 13, 11, 8, WHITE)
    _ell(p, 0, 8, 3.6, 2.6, BROWN_DARK)

    if held:                                        # испуганный ротик «o»
        _ell(p, 0, 15.5, 2.8, 3.4, MOUTH)
    elif open_mouth:
        mp = QPainterPath(QPointF(-5, 12))
        mp.quadTo(0, 10.5, 5, 12)
        mp.quadTo(4, 20, 0, 20)
        mp.quadTo(-4, 20, -5, 12)
        p.fillPath(mp, MOUTH)
        _ell(p, 0.5, 17.5, 3.2, 2.2, TONGUE)
        fang = QPainterPath(QPointF(-4, 12))
        fang.lineTo(-1.5, 12)
        fang.lineTo(-2.8, 15)
        fang.closeSubpath()
        p.fillPath(fang, QColor("white"))
    else:
        p.setPen(QPen(BROWN_DARK, 1.4))
        p.setBrush(Qt.NoBrush)
        m = QPainterPath(QPointF(0, 10.5))
        m.quadTo(-1.5, 15, -5, 13)
        m.moveTo(0, 10.5)
        m.quadTo(1.5, 15, 5, 13)
        p.drawPath(m)
        p.setPen(Qt.NoPen)

    for sx in (-1, 1):
        ex, ey = sx * 13, 1
        if closed:
            p.setPen(QPen(WHITE, 2, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(ex - 5, ey - 2, 10, 7), 200 * 16, 140 * 16)
            p.setPen(Qt.NoPen)
        elif state == "happy":
            p.setPen(QPen(WHITE, 2.2, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(ex - 5, ey - 1, 10, 8), 20 * 16, 140 * 16)
            p.setPen(Qt.NoPen)
        elif held:                                  # круглые удивлённые глаза
            p.setBrush(WHITE)
            p.drawEllipse(QPointF(ex, ey), 7.2, 8.4)
            p.setBrush(EYE)
            p.drawEllipse(QPointF(ex, ey + 0.5), 3.2, 3.6)
            p.setBrush(EYE_DARK)
            p.drawEllipse(QPointF(ex, ey + 0.8), 1.6, 1.9)
            p.setBrush(QColor("white"))
            p.drawEllipse(QPointF(ex + 1.2, ey - 0.8), 0.9, 0.9)
        else:
            p.setBrush(WHITE)
            p.drawEllipse(QPointF(ex, ey), 6.5, 7.5)
            p.setBrush(EYE)
            p.drawEllipse(QPointF(ex + 0.4, ey + 0.8 + look), 5, 6)
            p.setBrush(EYE_DARK)
            p.drawEllipse(QPointF(ex + 0.4, ey + 1.4 + look), 2.6, 3.2)
            p.setBrush(QColor("white"))
            p.drawEllipse(QPointF(ex + 2, ey - 2 + look), 2, 2)
            p.drawEllipse(QPointF(ex - 1.6, ey + 3.2 + look), 0.9, 0.9)

    if state in ("happy", "talk", "held"):
        for sx in (-1, 1):
            _ell(p, sx * 22, 12, 5, 3, QColor(255, 120, 140, 90))

    shade = QColor("#ddd5ca")
    puffs = ((-15, -24, 13, 9), (0, -29, 15, 10), (15, -24, 13, 9), (-7, -18, 11, 8), (8, -18, 11, 8))
    for cx, cy, rx, ry in puffs:
        _ell(p, cx, cy + 1.5, rx, ry, shade)
    for cx, cy, rx, ry in puffs:
        _ell(p, cx, cy, rx, ry, WHITE)
    bang = QPainterPath(QPointF(-20, -20))
    bang.quadTo(-14, -7, -8, -12)
    bang.quadTo(-3, -3, 1, -13)
    bang.quadTo(7, -4, 11, -14)
    bang.quadTo(16, -7, 21, -19)
    bang.closeSubpath()
    p.fillPath(bang, WHITE)
    if outfit != "fur" and outfit not in BODY_OUTFITS:
        _hat(p, outfit, *map(QColor, OUTFITS[outfit][1:]))
        return
    if outfit != "pajama":                         # хохолок (под колпаком его не видно)
        sway = math.sin(t * (9 if held else 3)) * (4 if held else 2)
        p.setPen(QPen(WHITE, 3.2, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        ah = QPainterPath(QPointF(2, -37))
        ah.quadTo(-6 + sway, -50, 7 + sway, -50)
        p.drawPath(ah)
        p.setPen(Qt.NoPen)
    _classic_hat(p, outfit, t)


# ---------------------------------------------------------------- весь тануки
def draw_tanuki(p: QPainter, t: float, state: str, blink: bool = False,
                outfit: str = "classic", sway: float = 0.0):
    """Рисует чиби-тануки в координатах 140x170. sway — раскачивание, когда его держат."""
    if outfit not in OUTFITS:
        outfit = "classic"
    walk = state == "walk"
    seated = state in ("sit", "sleep")
    happy = state == "happy"
    held = state in ("held", "fall")
    s = math.sin(t * 10) if walk else 0.0
    if walk:
        bob = abs(s) * 3
    elif happy:
        bob = abs(math.sin(t * 7)) * 8
    elif held:
        bob = 0.0
    else:
        bob = math.sin(t * 2) * 0.8

    p.setPen(Qt.NoPen)
    if not held:
        p.setBrush(QColor(0, 0, 0, 45))
        p.drawEllipse(QRectF(36, 155, 68, 10))

    p.save()
    if held:                                        # висит и раскачивается на «руках»
        p.translate(70, 56)
        p.rotate(sway)
        p.translate(-70, -58)
    else:
        p.translate(0, (16 if seated else 0) - bob)

    fast = state in ("talk", "walk", "happy")
    if held:
        tail_angle = -65 - sway * 0.6 + math.sin(t * 4) * 8
    else:
        wag = math.sin(t * (7 if fast else 2.2)) * (10 if fast else 5)
        tail_angle = (12 if seated else 30) + wag
    _tail(p, tail_angle)

    if held:                                        # болтает ножками
        kick = math.sin(t * (16 if state == "fall" else 7))
        _leg(p, 61, 137, max(0.0, kick) * 4, outfit)
        _leg(p, 79, 137, max(0.0, -kick) * 4, outfit)
    elif not seated:
        _leg(p, 61, 134, max(0.0, s) * 5, outfit)
        _leg(p, 79, 134, max(0.0, -s) * 5, outfit)
    _body(p, outfit)
    if seated:
        _sole(p, 56, 136, outfit)
        _sole(p, 84, 136, outfit)

    p.save()
    p.translate(70, 92)
    if held:
        p.rotate(-sway * 0.4 + math.sin(t * 9) * 2)
    elif state == "think":
        p.rotate(-8 + math.sin(t * 2) * 2)
    elif state == "sleep":
        p.rotate(14)
    elif happy:
        p.rotate(math.sin(t * 7) * 5)
    else:
        p.rotate(math.sin(t * 1.5) * 3)
    p.translate(0, -32)
    _head(p, t, state, blink, outfit)
    p.restore()

    if state == "fall":                             # размахивает лапами в полёте
        f = math.sin(t * 18) * 25
        la, ra = 140 + f, -140 + f
    elif held:                                      # лапки подняты, как будто держат подмышки
        f = math.sin(t * 10) * 8
        la, ra = 150 + f, -150 - f
    elif happy:
        la, ra = 165 + math.sin(t * 12) * 12, -165 - math.sin(t * 12) * 12
    elif walk:
        la, ra = 12 + s * 15, -12 + s * 15
    elif seated:
        la, ra = -25, 25
    elif state == "talk":
        la, ra = 12, -45 + math.sin(t * 6) * 20
    elif state == "think":
        la, ra = 12, 128
    else:
        la, ra = 12 + math.sin(t * 2) * 3, -12 - math.sin(t * 2) * 3
    _arm(p, 52, 100, la, pads=happy or held, outfit=outfit)
    _arm(p, 88, 100, ra, pads=happy or held or state == "talk", outfit=outfit)

    p.restore()


def load_sprites(outfit: str = "classic") -> dict:
    """Картинки состояний: сначала sprites/<одежда>/, потом sprites/."""
    sprites = {}
    dirs = [d for d in (SPRITES_DIR / outfit, SPRITES_DIR) if d.is_dir()]
    for st in (*STATES, "held", "fall"):
        for d in dirs:
            found = False
            for ext in (".gif", ".png", ".webp"):
                f = d / f"{st}{ext}"
                if not f.exists():
                    continue
                if ext == ".gif":
                    mv = QMovie(str(f))
                    if mv.isValid():
                        mv.start()
                        sprites[st] = mv
                        found = True
                else:
                    pm = QPixmap(str(f))
                    if not pm.isNull():
                        sprites[st] = pm
                        found = True
                break
            if found:
                break
    return sprites


def tanuki_icon(outfit="classic") -> QIcon:
    for ext in (".png", ".webp", ".gif"):
        f = SPRITES_DIR / f"idle{ext}"
        if outfit == "classic" and f.exists():
            return QIcon(str(f))
    pix = QPixmap(W, H)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    draw_tanuki(p, 0.0, "idle", outfit=outfit)
    p.end()
    return QIcon(pix)


class Bubble(QWidget):
    """Облачко с репликой над питомцем."""

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.lbl = QLabel()
        self.lbl.setWordWrap(True)
        self.lbl.setMaximumWidth(280)
        self.apply_theme()
        lay.addWidget(self.lbl)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)

    def apply_theme(self):
        self.lbl.setStyleSheet(ap.style(
            "QLabel{background:#2b2420;color:#f3e6cc;border:2px solid #e9b87c;"
            "border-radius:14px;padding:8px 12px;font-size:13px;}"))

    def show_text(self, text: str, ms: int = 4000):
        self.lbl.setText(text)
        self.lbl.adjustSize()
        self.adjustSize()
        self.show()
        if ms:
            self.timer.start(ms)
        else:
            self.timer.stop()

    def follow(self, pet: QWidget):
        if self.isVisible():
            x = pet.x() + pet.width() // 2 - self.width() // 2
            y = pet.y() - self.height() + int(pet.height() * 0.1)
            self.move(x, max(0, y))


class PetWidget(QWidget):
    clicked = Signal()
    menu_requested = Signal(QPoint)
    DURATIONS = {"idle": (2, 5), "walk": (3, 8), "sit": (4, 9), "sleep": (10, 20), "happy": (2, 3)}

    def __init__(self, cfg: dict):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.cfg = cfg
        self.t = 0.0
        self.state = "idle"
        self.state_left = 3.0
        self.busy = None
        self.dir = 1
        self.blink_left = 0.0
        self.next_blink = 3.0
        self.vy = 0.0
        self.drag_off = None
        self.press_pos = None
        self.moved = False
        self.sway = 0.0          # угол раскачивания в руках
        self.drag_vx = 0.0       # скорость мыши по горизонтали
        self.last_mx = 0
        self.falling = False
        self.fall_from = 0.0
        self.outfit = None
        self.sprites = {}
        self.bubble = Bubble()
        self.click_timer = QTimer(self)
        self.click_timer.setSingleShot(True)
        self.click_timer.timeout.connect(self.clicked.emit)
        self.apply_cfg()
        geo = QGuiApplication.primaryScreen().availableGeometry()
        self.fx = float(geo.right() - self.width() - 120)
        self.fy = float(geo.bottom() - self.height())
        self.move(int(self.fx), int(self.fy))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)

    # ---------- публичное API ----------
    def apply_cfg(self):
        s = float(self.cfg["pet_scale"])
        self.setFixedSize(int(W * s), int(H * s))
        outfit = self.cfg.get("outfit", "classic")
        if outfit not in OUTFITS:
            outfit = "classic"
        if outfit != self.outfit:
            changed = self.outfit is not None
            self.outfit = outfit
            self.sprites = load_sprites(outfit)
            if changed:
                QTimer.singleShot(2700, lambda: self.say(ap.tr(random.choice(DRESS_LINES)), 3500))

    def say(self, text: str, ms: int = 4000):
        self.bubble.show_text(text, ms)
        self.bubble.follow(self)

    def set_busy(self, state):
        self.busy = state

    def pat(self):
        self.set_state("happy")
        self.say(ap.tr(random.choice(PAT_LINES)), 2500)

    def toggle_sleep(self):
        self.set_state("idle" if self.state == "sleep" else "sleep")

    @property
    def held(self) -> bool:
        return self.drag_off is not None and self.moved

    @property
    def visual_state(self):
        if self.held:
            return "held"
        if self.falling:
            return "fall"
        return self.busy or self.state

    # ---------- логика ----------
    def set_state(self, st):
        self.state = st
        lo, hi = self.DURATIONS.get(st, (2, 5))
        self.state_left = random.uniform(lo, hi)

    def pick_state(self):
        opts = [("idle", 3), ("sit", 2), ("sleep", 1)]
        if self.cfg["pet_walk"]:
            opts.append(("walk", 5))
        st = random.choices([o[0] for o in opts], [o[1] for o in opts])[0]
        if st == "walk" and random.random() < 0.5:
            self.dir *= -1
        self.set_state(st)
        if self.cfg["pet_chatter"] and st != "sleep" and random.random() < 0.07 and not self.bubble.isVisible():
            self.say(ap.tr(random.choice(IDLE_LINES)), 3000)

    def screen_geo(self):
        scr = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        return scr.availableGeometry()

    def tick(self):
        dt = 0.033
        self.t += dt
        geo = self.screen_geo()
        floor = geo.y() + geo.height() - self.height() + int(6 * self.cfg["pet_scale"])

        # раскачивание: тащишь вправо — тело отстаёт и отклоняется влево, и наоборот
        target = max(-30.0, min(30.0, self.drag_vx * 2.2)) if self.held else 0.0
        self.sway += (target - self.sway) * 0.18
        self.drag_vx *= 0.8

        if self.drag_off is None:
            if self.fy < floor:
                if not self.falling:
                    self.falling = True
                    self.fall_from = self.fy
                self.vy += 1.6
                self.fy = min(float(floor), self.fy + self.vy)
            else:
                if self.falling:                    # приземлился
                    self.falling = False
                    self.set_state("idle")
                    if floor - self.fall_from > 120 and random.random() < 0.6:
                        self.say(ap.tr(random.choice(LAND_LINES)), 2500)
                self.fy, self.vy = float(floor), 0.0
                if self.busy is None:
                    self.state_left -= dt
                    if self.state_left <= 0:
                        self.pick_state()
                    if self.state == "walk":
                        self.fx += self.dir * float(self.cfg["pet_speed"]) * float(self.cfg["pet_scale"])
                        if self.fx <= geo.left():
                            self.fx, self.dir = float(geo.left()), 1
                        elif self.fx >= geo.right() - self.width():
                            self.fx, self.dir = float(geo.right() - self.width()), -1
            self.move(int(self.fx), int(self.fy))

        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blink_left = 0.15
            self.next_blink = random.uniform(2.5, 6)
        self.blink_left = max(0.0, self.blink_left - dt)

        self.update()
        self.bubble.follow(self)

    # ---------- отрисовка ----------
    def _draw_sprite(self, p, pm, st, s):
        if pm is None or pm.isNull():
            return
        w, h = self.width(), self.height()
        k = min(h * 0.95 / pm.height(), w / pm.width())
        dw, dh = pm.width() * k, pm.height() * k
        t = self.t
        held = st in ("held", "fall")
        if st == "walk":
            bob = abs(math.sin(t * 10)) * 3
        elif st == "happy":
            bob = abs(math.sin(t * 7)) * 8
        elif held:
            bob = 0.0
        else:
            bob = math.sin(t * 2) * 1.0
        breathe = 1.0 if st in ("walk", "happy") or held else 1.0 + math.sin(t * 2) * 0.015
        p.setPen(Qt.NoPen)
        if not held:
            p.setBrush(QColor(0, 0, 0, 45))
            p.drawEllipse(QRectF(w / 2 - dw * 0.35, h - 9 * s, dw * 0.7, 8 * s))
        p.save()
        p.translate(w / 2, h - 5 * s - bob * s)
        if held:                                    # качается вокруг верхней точки
            p.translate(0, -dh * 0.85)
            p.rotate(self.sway + (math.sin(t * 14) * 4 if st == "fall" else 0))
            p.translate(0, dh * 0.85)
        if (self.dir < 0) != bool(self.cfg.get("sprite_faces_left", False)):
            p.scale(-1, 1)
        if st == "walk":
            p.rotate(math.sin(t * 10) * 4)
        elif st == "sleep":
            p.rotate(4)
        p.scale(1.0, breathe)
        p.drawPixmap(QRectF(-dw / 2, -dh, dw, dh), pm, QRectF(pm.rect()))
        p.restore()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        st = self.visual_state
        s = self.width() / W

        spr = self.sprites.get(st)
        if spr is None and st == "fall":
            spr = self.sprites.get("held")
        if spr is None:
            spr = self.sprites.get("idle")
        if spr is not None:
            pm = spr.currentPixmap() if isinstance(spr, QMovie) else spr
            self._draw_sprite(p, pm, st, s)
            p.scale(s, s)
        else:
            p.scale(s, s)
            p.save()
            if self.dir < 0:
                p.translate(W, 0)
                p.scale(-1, 1)
            draw_tanuki(p, self.t, st, self.blink_left > 0, self.outfit, self.sway * self.dir)
            p.restore()

        hx = 112 if self.dir > 0 else 28
        if st == "sleep":
            for i in range(3):
                k = (self.t * 0.5 + i / 3) % 1
                p.setFont(QFont("Arial", int(7 + k * 8), QFont.Bold))
                p.setPen(QColor(120, 140, 255, int(255 * (1 - k))))
                p.drawText(QPointF(hx + k * 12 * self.dir, 40 - k * 28), "z")
        elif st == "think":
            p.setPen(Qt.NoPen)
            for i in range(3):
                a = 0.4 + 0.6 * max(0.0, math.sin(self.t * 5 - i * 0.8))
                p.setBrush(QColor(255, 250, 240, int(255 * a)))
                p.drawEllipse(QPointF(hx - 8 + i * 9, 14), 3.5, 3.5)
        elif st == "happy":
            p.setFont(QFont("Arial", 12))
            for i in range(2):
                k = (self.t * 0.8 + i / 2) % 1
                p.setPen(QColor(255, 90, 120, int(255 * (1 - k))))
                p.drawText(QPointF(hx - 10 + i * 14, 34 - k * 26), "♥")
        elif st in ("held", "fall"):                # капелька пота и «!»
            dy = math.sin(self.t * 6) * 2
            drop = QPainterPath(QPointF(hx - 4, 26 + dy))
            drop.quadTo(hx + 2, 36 + dy, hx - 4, 38 + dy)
            drop.quadTo(hx - 10, 36 + dy, hx - 4, 26 + dy)
            p.setPen(Qt.NoPen)
            p.fillPath(drop, QColor(140, 200, 255, 220))
            p.setFont(QFont("Arial", 14, QFont.Bold))
            p.setPen(QColor(255, 120, 80))
            p.drawText(QPointF(hx + 4 * self.dir, 22 + math.sin(self.t * 12) * 1.5), "!")
        p.end()

    # ---------- мышь ----------
    def mousePressEvent(self, e):
        gp = e.globalPosition().toPoint()
        if e.button() == Qt.LeftButton:
            self.press_pos = gp
            self.drag_off = gp - self.pos()
            self.last_mx = gp.x()
            self.drag_vx = 0.0
            self.moved = False
        elif e.button() == Qt.RightButton:
            self.menu_requested.emit(gp)

    def mouseMoveEvent(self, e):
        if self.drag_off is None:
            return
        gp = e.globalPosition().toPoint()
        if not self.moved and (gp - self.press_pos).manhattanLength() > 6:
            self.moved = True                       # взяли на руки
            self.falling = False
            if self.state == "sleep":
                self.set_state("idle")
            if random.random() < 0.7:
                self.say(ap.tr(random.choice(HELD_LINES)), 2500)
        if self.moved:
            dx = gp.x() - self.last_mx
            self.last_mx = gp.x()
            self.drag_vx = self.drag_vx * 0.5 + dx * 0.5
            np_ = gp - self.drag_off
            self.fx, self.fy = float(np_.x()), float(np_.y())
            self.move(np_)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.drag_off is not None:
            was_held = self.moved
            self.drag_off = None
            self.moved = False
            self.vy = 0.0
            if not was_held:
                if self.state == "sleep":
                    self.set_state("idle")
                self.click_timer.start(QApplication.doubleClickInterval())

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.click_timer.stop()
            self.pat()
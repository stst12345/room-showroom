#!/usr/bin/env python3
"""og-image.png (1200x630) — 핀룸 공유 카드 대표 이미지"""
import pathlib
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "public" / "og-image.png"
ROOM_IMG = ROOT / "public" / "assets" / "rooms" / "room-01.webp"
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"

W, H = 1200, 630
BG = "#ffffff"
INK = "#161a23"
BLUE = "#2f6bff"
SOFT = "#eaf1ff"
MUTED = "#6b7489"


def f(size):
    return ImageFont.truetype(FONT, size)


img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

# 오른쪽: 룸 사진 크롭 + 파란 + 핀
photo = Image.open(ROOM_IMG).convert("RGB")
target_w, target_h = 640, 630
ratio = max(target_w / photo.width, target_h / photo.height)
photo = photo.resize((int(photo.width * ratio) + 1, int(photo.height * ratio) + 1))
left = (photo.width - target_w) // 2
top = (photo.height - target_h) // 3
photo = photo.crop((left, top, left + target_w, top + target_h))
img.paste(photo, (W - target_w, 0))

for (px, py) in [(W - target_w + 150, 210), (W - target_w + 420, 330), (W - target_w + 260, 470), (W - target_w + 540, 160)]:
    r = 22
    d.ellipse([px - r - 3, py - r - 3, px + r + 3, py + r + 3], fill="#ffffff")
    d.ellipse([px - r, py - r, px + r, py + r], fill=BLUE)
    d.line([(px - 10, py), (px + 10, py)], fill="#ffffff", width=5)
    d.line([(px, py - 10), (px, py + 10)], fill="#ffffff", width=5)

# 왼쪽 그라데이션 패널
panel_w = 620
grad = Image.new("RGB", (panel_w, H), BG)
d2 = ImageDraw.Draw(grad)
for x in range(panel_w - 90, panel_w):
    a = (x - (panel_w - 90)) / 90
    for y in range(0, H, 2):
        pass
# 사진 경계 페이드용 반투명 스트립
overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
od = ImageDraw.Draw(overlay)
for i in range(90):
    x = panel_w - 90 + i
    od.line([(x, 0), (x, H)], fill=(255, 255, 255, int(255 * (1 - i / 90))))
img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
d = ImageDraw.Draw(img)

# 상단 브랜드
d.rounded_rectangle([48, 44, 94, 90], radius=14, fill=BLUE)
d.line([(61, 67), (81, 67)], fill="#ffffff", width=6)
d.line([(71, 57), (71, 77)], fill="#ffffff", width=6)
d.text((106, 48), "핀룸", font=f(34), fill=INK, stroke_width=1, stroke_fill=INK)
d.text((188, 58), "인테리어 핀 쇼룸", font=f(19), fill=MUTED)

# 헤드라인
d.text((48, 150), "사진 속 그 가구,", font=f(62), fill=INK, stroke_width=2, stroke_fill=INK)
d.text((48, 232), "+ 핀 한 번으로", font=f(62), fill=BLUE, stroke_width=2, stroke_fill=BLUE)
d.text((48, 314), "바로 찾기", font=f(62), fill=INK, stroke_width=2, stroke_fill=INK)

d.text((50, 408), "파란 + 핀을 누르면 쿠팡 상품 카드가 뜹니다.", font=f(21), fill=MUTED)
d.text((50, 440), "데스크셋업 · 자취방 · 거실 · 홈바 · 침실 · 캠핑 무드 룸 16선", font=f(19), fill=MUTED)

# 배지
x = 50
for label in ["로그인 없이 구경", "내 방 올리기 무료", "쿠팡 파트너스"]:
    tw = d.textlength(label, font=f(18))
    d.rounded_rectangle([x, 486, x + tw + 30, 526], radius=20, fill=SOFT, outline="#c9d8ff", width=2)
    d.text((x + 15, 495), label, font=f(18), fill="#1f52d6")
    x += tw + 42

# 하단 바
d.rectangle([0, 566, W, H], fill=INK)
d.text((48, 585), "room.1yeol.com", font=f(26), fill="#8fb0ff")
d.text((W - 48, 588), "무드 룸 16 · 상품 핀 78 · + 핀 쇼룸", font=f(19), fill="#cfd8ee", anchor="ra")

img.save(OUT, optimize=True)
print("wrote", OUT, img.size)

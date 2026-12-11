from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageFilter

from app import app, db
from models import SupplyItem


UPLOAD_DIR = Path(app.root_path) / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SIZE = (800, 600)
random.seed(2026)


def base_scene(bg_color, grain=12):
    image = Image.new("RGB", SIZE, bg_color)
    pixels = image.load()
    for y in range(SIZE[1]):
        for x in range(SIZE[0]):
            n = random.randint(-grain, grain)
            base = pixels[x, y]
            pixels[x, y] = tuple(max(0, min(255, c + n)) for c in base)
    return image


def shadow(draw, box, fill=(35, 35, 35, 130), radius=18):
    layer = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle((box[0] + 10, box[1] + 12, box[2] + 10, box[3] + 12), radius=radius, fill=fill)
    layer = layer.filter(ImageFilter.GaussianBlur(12))
    return layer


def save_with_scene(filename, image):
    path = UPLOAD_DIR / filename
    image.convert("RGB").save(path, format="JPEG", quality=92, subsampling=0)
    print(f"생성 완료: {filename} ({path.stat().st_size} bytes)")


def draw_management_book():
    image = base_scene((121, 93, 65), 8)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 800, 600), fill=(139, 106, 70))
    for x in range(0, 800, 80):
        draw.line((x, 0, x, 600), fill=(112, 82, 53), width=2)
    scene = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    sd = ImageDraw.Draw(scene)
    sd.rounded_rectangle((170, 120, 610, 470), radius=8, fill=(25, 30, 38, 150))
    scene = scene.filter(ImageFilter.GaussianBlur(10))
    image = Image.alpha_composite(image.convert("RGBA"), scene)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((130, 95, 590, 455), radius=8, fill=(242, 239, 224), outline=(70, 72, 74), width=4)
    draw.rectangle((130, 95, 590, 455), fill=(241, 238, 216))
    draw.line((365, 98, 365, 452), fill=(180, 177, 158), width=3)
    draw.rectangle((330, 455, 365, 470), fill=(210, 204, 183))
    draw.rectangle((365, 455, 400, 470), fill=(210, 204, 183))
    draw.rounded_rectangle((615, 330, 700, 355), radius=8, fill=(244, 183, 53), outline=(80, 80, 80), width=3)
    draw.polygon([(700, 330), (716, 342), (700, 355)], fill=(238, 205, 125))
    draw.rounded_rectangle((625, 365, 690, 390), radius=7, fill=(101, 201, 174), outline=(70, 70, 70), width=3)
    return image


def draw_physics_book():
    image = base_scene((184, 171, 145), 10)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 430, 800, 600), fill=(145, 105, 68))
    scene = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    sd = ImageDraw.Draw(scene)
    sd.rounded_rectangle((130, 112, 620, 500), radius=12, fill=(30, 35, 40, 145))
    scene = scene.filter(ImageFilter.GaussianBlur(12))
    image = Image.alpha_composite(image.convert("RGBA"), scene)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((105, 95, 560, 475), radius=10, fill=(54, 86, 126), outline=(38, 48, 58), width=5)
    draw.rectangle((160, 130, 505, 438), fill=(245, 240, 218))
    draw.line((330, 132, 330, 436), fill=(200, 195, 175), width=2)
    draw.ellipse((190, 160, 300, 270), outline=(94, 125, 145), width=7)
    draw.line((245, 160, 245, 270), fill=(94, 125, 145), width=5)
    draw.ellipse((360, 290, 470, 390), outline=(120, 145, 158), width=6)
    draw.rounded_rectangle((555, 330, 735, 500), radius=12, fill=(248, 246, 238), outline=(76, 83, 88), width=4)
    draw.line((590, 365, 700, 365), fill=(160, 170, 174), width=3)
    draw.line((590, 410, 690, 410), fill=(160, 170, 174), width=3)
    draw.line((590, 455, 650, 455), fill=(160, 170, 174), width=3)
    return image


def draw_calculator():
    image = base_scene((210, 205, 194), 9)
    draw = ImageDraw.Draw(image)
    scene = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    sd = ImageDraw.Draw(scene)
    sd.rounded_rectangle((230, 95, 570, 530), radius=24, fill=(25, 25, 25, 150))
    scene = scene.filter(ImageFilter.GaussianBlur(14))
    image = Image.alpha_composite(image.convert("RGBA"), scene)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((210, 70, 590, 535), radius=22, fill=(38, 43, 45), outline=(20, 20, 20), width=5)
    draw.rounded_rectangle((245, 105, 555, 205), radius=8, fill=(124, 155, 136), outline=(20, 30, 25), width=4)
    draw.line((260, 155, 540, 155), fill=(72, 102, 82), width=2)
    for row, y in enumerate(range(235, 500, 52)):
        for col, x in enumerate(range(250, 530, 56)):
            color = (216, 217, 210) if (row + col) % 3 else (71, 76, 77)
            draw.rounded_rectangle((x, y, x + 42, y + 36), radius=5, fill=color, outline=(25, 28, 28), width=2)
    return image


def draw_camera():
    image = base_scene((161, 132, 97), 12)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 390, 800, 600), fill=(115, 78, 48))
    scene = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    sd = ImageDraw.Draw(scene)
    sd.rounded_rectangle((140, 180, 650, 480), radius=35, fill=(20, 20, 20, 150))
    scene = scene.filter(ImageFilter.GaussianBlur(14))
    image = Image.alpha_composite(image.convert("RGBA"), scene)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((145, 205, 510, 430), radius=28, fill=(28, 31, 34), outline=(10, 12, 13), width=6)
    draw.ellipse((130, 220, 210, 300), fill=(18, 20, 21), outline=(4, 5, 5), width=5)
    draw.rounded_rectangle((470, 180, 670, 460), radius=48, fill=(30, 33, 35), outline=(12, 13, 14), width=6)
    draw.ellipse((470, 205, 650, 435), fill=(20, 22, 23), outline=(5, 6, 7), width=7)
    draw.ellipse((510, 245, 610, 395), fill=(55, 62, 68), outline=(8, 10, 11), width=8)
    draw.ellipse((535, 270, 585, 370), fill=(15, 24, 29), outline=(92, 102, 105), width=5)
    draw.ellipse((220, 235, 290, 305), fill=(12, 13, 14), outline=(80, 82, 82), width=4)
    draw.ellipse((670, 430, 725, 485), fill=(212, 209, 198), outline=(65, 65, 65), width=4)
    return image


def draw_pointer():
    image = base_scene((210, 205, 196), 9)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((70, 95, 300, 410), radius=22, fill=(74, 83, 92), outline=(40, 45, 50), width=5)
    draw.rectangle((100, 125, 270, 360), fill=(236, 240, 241))
    draw.rounded_rectangle((300, 250, 630, 330), radius=25, fill=(25, 27, 29), outline=(8, 9, 10), width=5)
    draw.ellipse((585, 260, 620, 320), fill=(42, 45, 48), outline=(10, 10, 10), width=3)
    draw.polygon([(590, 245), (620, 210), (628, 225), (600, 255)], fill=(20, 20, 20))
    draw.ellipse((390, 270, 440, 310), fill=(48, 52, 54), outline=(5, 5, 5), width=3)
    return image


def draw_picnic_set():
    image = base_scene((104, 155, 78), 13)
    draw = ImageDraw.Draw(image)
    for _ in range(180):
        x = random.randint(0, 800)
        y = random.randint(0, 600)
        draw.line((x, y, x + random.randint(-3, 3), y + random.randint(3, 9)), fill=(67, 125, 58), width=2)
    draw.polygon([(60, 470), (390, 300), (740, 470), (400, 560)], fill=(232, 225, 196), outline=(105, 125, 84))
    for x in range(60, 760, 80):
        draw.line((x, 420, x + 130, 510), fill=(180, 167, 132), width=3)
    draw.rounded_rectangle((435, 310, 700, 390), radius=16, fill=(134, 95, 57), outline=(77, 55, 38), width=5)
    draw.polygon([(455, 390), (420, 520), (445, 520), (480, 390)], fill=(91, 64, 44))
    draw.polygon([(680, 390), (715, 520), (690, 520), (655, 390)], fill=(91, 64, 44))
    draw.ellipse((160, 430, 230, 500), fill=(120, 82, 54), outline=(70, 48, 34), width=4)
    draw.ellipse((170, 405, 220, 455), fill=(210, 196, 160), outline=(85, 75, 55), width=3)
    return image


def draw_suit():
    image = base_scene((226, 222, 211), 7)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 800, 600), fill=(224, 218, 205))
    draw.line((400, 20, 400, 135), fill=(95, 78, 58), width=8)
    draw.polygon([(400, 135), (315, 215), (485, 215)], fill=(95, 78, 58))
    draw.polygon([(250, 195), (340, 155), (400, 235), (400, 520), (205, 520)], fill=(31, 48, 75))
    draw.polygon([(550, 195), (460, 155), (400, 235), (400, 520), (595, 520)], fill=(31, 48, 75))
    draw.polygon([(400, 235), (350, 155), (400, 125), (450, 155)], fill=(30, 38, 55))
    draw.rectangle((305, 515, 495, 555), fill=(28, 42, 68))
    draw.rectangle((315, 235, 485, 520), fill=(38, 55, 84))
    draw.line((400, 235, 400, 520), fill=(22, 35, 58), width=4)
    return image


def draw_switch():
    image = base_scene((201, 196, 186), 9)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((170, 230, 630, 430), radius=18, fill=(34, 37, 40), outline=(10, 12, 13), width=5)
    draw.rectangle((220, 250, 580, 410), fill=(75, 91, 102))
    draw.rounded_rectangle((125, 210, 215, 450), radius=42, fill=(198, 70, 61), outline=(43, 43, 43), width=5)
    draw.rounded_rectangle((585, 210, 675, 450), radius=42, fill=(58, 143, 170), outline=(43, 43, 43), width=5)
    draw.ellipse((145, 245, 195, 295), fill=(42, 43, 44), outline=(230, 230, 230), width=3)
    draw.ellipse((605, 350, 655, 400), fill=(42, 43, 44), outline=(230, 230, 230), width=3)
    draw.ellipse((260, 275, 320, 335), fill=(94, 116, 128), outline=(40, 50, 55), width=4)
    return image


def draw_projector():
    image = base_scene((192, 192, 184), 9)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 420, 800, 600), fill=(155, 141, 121))
    scene = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    sd = ImageDraw.Draw(scene)
    sd.rounded_rectangle((205, 175, 645, 430), radius=28, fill=(30, 30, 30, 140))
    scene = scene.filter(ImageFilter.GaussianBlur(14))
    image = Image.alpha_composite(image.convert("RGBA"), scene)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((190, 150, 620, 410), radius=28, fill=(235, 237, 232), outline=(155, 158, 152), width=5)
    draw.ellipse((235, 205, 375, 345), fill=(42, 43, 43), outline=(112, 112, 108), width=6)
    draw.ellipse((260, 230, 350, 320), fill=(82, 96, 104), outline=(20, 22, 22), width=5)
    draw.ellipse((280, 250, 330, 300), fill=(20, 28, 32), outline=(130, 150, 155), width=3)
    draw.rounded_rectangle((430, 220, 555, 330), radius=12, fill=(205, 207, 201), outline=(170, 172, 166), width=3)
    draw.ellipse((470, 230, 515, 275), fill=(74, 76, 73))
    return image


def draw_tablet():
    image = base_scene((197, 174, 143), 10)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 380, 800, 600), fill=(135, 96, 58))
    scene = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    sd = ImageDraw.Draw(scene)
    sd.rounded_rectangle((150, 80, 650, 510), radius=34, fill=(20, 20, 20, 150))
    scene = scene.filter(ImageFilter.GaussianBlur(14))
    image = Image.alpha_composite(image.convert("RGBA"), scene)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((130, 65, 630, 520), radius=36, fill=(45, 47, 49), outline=(20, 21, 22), width=6)
    draw.rounded_rectangle((160, 95, 600, 490), radius=20, fill=(102, 131, 151))
    draw.ellipse((620, 115, 635, 130), fill=(20, 20, 20))
    draw.rounded_rectangle((650, 180, 675, 500), radius=12, fill=(232, 232, 228), outline=(80, 80, 80), width=3)
    draw.ellipse((645, 495, 680, 530), fill=(223, 223, 218), outline=(90, 90, 90), width=3)
    return image


def main():
    generators = {
        "management_book.jpg": draw_management_book,
        "physics_book.jpg": draw_physics_book,
        "calculator.jpg": draw_calculator,
        "camera.jpg": draw_camera,
        "pointer.jpg": draw_pointer,
        "picnic_set.jpg": draw_picnic_set,
        "suit.jpg": draw_suit,
        "switch.jpg": draw_switch,
        "projector.jpg": draw_projector,
        "tablet.jpg": draw_tablet,
    }

    for filename, generator in generators.items():
        save_with_scene(filename, generator())

    with app.app_context():
        expected = set(generators)
        items = SupplyItem.query.all()
        mismatched = [item.name for item in items if item.image_filename not in expected]
        missing = sorted(expected - {item.image_filename for item in items})
        print("DB 물품 수:", len(items))
        print("정확히 매칭된 물품 수:", len(items) - len(mismatched))
        print("불일치 물품:", mismatched or "없음")
        print("누락된 파일 매칭:", missing or "없음")


if __name__ == "__main__":
    main()

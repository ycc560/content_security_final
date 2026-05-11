import math
from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageFont

from ai_core import crop_face, detect_faces, get_largest_face, read_image_from_path
from config import UPLOAD_DIR
from db import get_conn, init_db


def get_chinese_font(size=24):
    font_paths = [
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simsun.ttc",
    ]

    for p in font_paths:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)

    return ImageFont.load_default()


def cv2_to_pil(img):
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)


def make_group_photo(max_people=12):
    init_db()

    conn = get_conn()
    students = conn.execute(
        """
        SELECT student_id, name, photo_path
        FROM students
        ORDER BY student_id
        LIMIT ?
        """,
        (max_people,)
    ).fetchall()
    conn.close()

    if not students:
        print("学生人脸库为空")
        return

    card_w = 320
    card_h = 390
    face_size = 260
    gap = 35

    cols = 4
    row_count = math.ceil(len(students) / cols)

    canvas_w = cols * card_w + (cols + 1) * gap
    canvas_h = row_count * card_h + (row_count + 1) * gap

    canvas = Image.new("RGB", (canvas_w, canvas_h), (245, 245, 245))
    name_font = get_chinese_font(24)
    id_font = get_chinese_font(18)

    for idx, stu in enumerate(students):
        r = idx // cols
        c = idx % cols

        x0 = gap + c * (card_w + gap)
        y0 = gap + r * (card_h + gap)

        img = read_image_from_path(stu["photo_path"])
        if img is None:
            continue

        faces = detect_faces(img)

        if faces:
            largest = get_largest_face(faces)
            face_img = crop_face(img, largest["box"])
        else:
            face_img = img

        pil_face = cv2_to_pil(face_img)
        pil_face = pil_face.resize((face_size, face_size))

        card = Image.new("RGB", (card_w, card_h), (255, 255, 255))
        draw = ImageDraw.Draw(card)

        face_x = (card_w - face_size) // 2
        face_y = 20

        card.paste(pil_face, (face_x, face_y))

        draw.text((25, 300), str(stu["name"]), fill=(0, 0, 0), font=name_font)
        draw.text((25, 335), str(stu["student_id"]), fill=(80, 80, 80), font=id_font)

        canvas.paste(card, (x0, y0))

    output_path = UPLOAD_DIR / "synthetic_group_photo_12.jpg"
    canvas.save(output_path, quality=95)

    print("12人合成合照生成成功：")
    print(output_path)


if __name__ == "__main__":
    make_group_photo(max_people=12)

import json
import re
import zipfile
from datetime import datetime
from pathlib import Path

from ai_core import (
    allowed_image,
    crop_face,
    detect_faces,
    get_face_embedding,
    get_largest_face,
    read_image_from_bytes,
    save_image,
)
from config import DEFAULT_FACE_ZIP, FACE_RAW_DIR
from db import get_conn, init_db


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def parse_student_info(filename, index):
    """
    推荐文件名格式：
    20260001_张三.jpg

    兼容：
    20260001-张三.jpg
    20260001 张三.jpg
    """
    stem = Path(filename).stem.strip()
    parts = re.split(r"[_\-\s]+", stem, maxsplit=1)

    if len(parts) == 2:
        student_id = parts[0].strip()
        name = parts[1].strip()
    else:
        student_id = f"AUTO{index:04d}"
        name = stem

    return student_id, name


def import_one_image(filename, img, index, class_name):
    faces = detect_faces(img)

    if not faces:
        raise ValueError("未检测到人脸")

    largest = get_largest_face(faces)
    face_img = crop_face(img, largest["box"])
    embedding = get_face_embedding(face_img)

    student_id, name = parse_student_info(filename, index)

    save_name = f"{student_id}_{name}.jpg"
    save_path = FACE_RAW_DIR / save_name
    save_image(save_path, img)

    conn = get_conn()
    cur = conn.cursor()

    current_time = now_str()

    cur.execute(
        """
        INSERT INTO students
        (student_id, name, class_name, photo_path, embedding, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(student_id) DO UPDATE SET
            name = excluded.name,
            class_name = excluded.class_name,
            photo_path = excluded.photo_path,
            embedding = excluded.embedding,
            updated_at = excluded.updated_at
        """,
        (
            student_id,
            name,
            class_name,
            str(save_path),
            json.dumps(embedding, ensure_ascii=False),
            current_time,
            current_time
        )
    )

    conn.commit()
    conn.close()

    return {
        "student_id": student_id,
        "name": name,
        "photo_path": str(save_path),
        "face_box": largest["box"]
    }


def import_from_zip(zip_path, class_name):
    success_list = []
    fail_list = []

    with zipfile.ZipFile(zip_path, "r") as zf:
        image_infos = [
            info for info in zf.infolist()
            if not info.is_dir()
            and not Path(info.filename).name.startswith(".")
            and allowed_image(info.filename)
        ]

        if not image_infos:
            print("压缩包中没有找到 jpg/jpeg/png/bmp 图片。")
            return success_list, fail_list

        for index, info in enumerate(image_infos, start=1):
            filename = Path(info.filename).name

            try:
                img_bytes = zf.read(info)
                img = read_image_from_bytes(img_bytes)

                if img is None:
                    raise ValueError("图片读取失败")

                result = import_one_image(
                    filename=filename,
                    img=img,
                    index=index,
                    class_name=class_name
                )

                success_list.append(result)
                print(f"[成功] {filename} -> {result['student_id']} {result['name']}")

            except Exception as e:
                fail_list.append({
                    "filename": filename,
                    "reason": str(e)
                })
                print(f"[失败] {filename}，原因：{e}")

    return success_list, fail_list


def main():
    init_db()

    source_path = DEFAULT_FACE_ZIP
    class_name = "网安班"

    print("准备导入人脸库")
    print(f"读取路径：{source_path}")

    if not source_path.exists():
        print("没有找到 face_data.zip。")
        print("请确认 face_data.zip 是否在桌面。")
        print("如果你的桌面在 OneDrive，请把 face_data.zip 复制到：")
        print(r"C:\Users\22359\Desktop\face_data.zip")
        return

    if source_path.is_file() and source_path.suffix.lower() == ".zip":
        success_list, fail_list = import_from_zip(source_path, class_name)
    else:
        print("找到的路径不是 zip 文件，请检查文件名是否为 face_data.zip。")
        return

    print("\n========== 导入完成 ==========")
    print(f"成功数量：{len(success_list)}")
    print(f"失败数量：{len(fail_list)}")

    if fail_list:
        print("\n失败列表：")
        for item in fail_list:
            print(item)


if __name__ == "__main__":
    main()

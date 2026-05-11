import json
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from deepface import DeepFace

from config import ALLOWED_EXT, MATCH_THRESHOLD, MODEL_NAME


EMOTION_MAP = {
    "angry": "愤怒",
    "disgust": "厌恶",
    "fear": "恐惧",
    "happy": "高兴",
    "sad": "悲伤",
    "surprise": "惊讶",
    "neutral": "中性",
}


def allowed_image(filename):
    return Path(filename).suffix.lower() in ALLOWED_EXT


def read_image_from_path(path):
    data = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    return img


def read_image_from_bytes(file_bytes):
    data = np.frombuffer(file_bytes, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    return img


def save_image(path, img):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    ext = path.suffix.lower()
    if not ext:
        ext = ".jpg"

    success, buffer = cv2.imencode(ext, img)
    if not success:
        raise RuntimeError(f"图片保存失败：{path}")

    buffer.tofile(str(path))


def expand_box(x, y, w, h, img_w, img_h, scale=0.20):
    dx = int(w * scale)
    dy = int(h * scale)

    x1 = max(0, x - dx)
    y1 = max(0, y - dy)
    x2 = min(img_w, x + w + dx)
    y2 = min(img_h, y + h + dy)

    return x1, y1, x2 - x1, y2 - y1



def detect_faces(img):
    if img is None:
        return []

    img_h, img_w = img.shape[:2]
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    faces = []

    def iou(box1, box2):
        x1, y1, w1, h1 = box1
        x2, y2, w2, h2 = box2

        xa = max(x1, x2)
        ya = max(y1, y2)
        xb = min(x1 + w1, x2 + w2)
        yb = min(y1 + h1, y2 + h2)

        inter = max(0, xb - xa) * max(0, yb - ya)
        area1 = w1 * h1
        area2 = w2 * h2

        return inter / (area1 + area2 - inter + 1e-6)

    def add_face(new_face):
        for old_face in faces:
            if iou(old_face["box"], new_face["box"]) > 0.35:
                if new_face["detector_confidence"] > old_face["detector_confidence"]:
                    old_face.update(new_face)
                return
        faces.append(new_face)

    mp_face_detection = mp.solutions.face_detection

    # model_selection=0 适合近距离大脸
    # model_selection=1 适合远距离小脸
    # 两种都跑一遍，提高多人合照检测率
    for model_selection in [0, 1]:
        with mp_face_detection.FaceDetection(
            model_selection=model_selection,
            min_detection_confidence=0.25
        ) as detector:
            result = detector.process(rgb)

            if result.detections:
                for det in result.detections:
                    bbox = det.location_data.relative_bounding_box

                    x = int(bbox.xmin * img_w)
                    y = int(bbox.ymin * img_h)
                    w = int(bbox.width * img_w)
                    h = int(bbox.height * img_h)

                    x, y, w, h = expand_box(x, y, w, h, img_w, img_h)

                    score = float(det.score[0]) if det.score else 0.0

                    if w > 20 and h > 20:
                        add_face({
                            "box": [x, y, w, h],
                            "detector_confidence": score
                        })

    # 兜底方案：MediaPipe 没检测到足够人脸时，用 OpenCV Haar 再补一遍
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )

    haar_faces = cascade.detectMultiScale(
        gray,
        scaleFactor=1.05,
        minNeighbors=4,
        minSize=(35, 35)
    )

    for x, y, w, h in haar_faces:
        x, y, w, h = expand_box(x, y, w, h, img_w, img_h)
        add_face({
            "box": [int(x), int(y), int(w), int(h)],
            "detector_confidence": 0.55
        })

    faces = sorted(
        faces,
        key=lambda item: item["detector_confidence"],
        reverse=True
    )

    return faces


def crop_face(img, box):
    x, y, w, h = box
    return img[y:y + h, x:x + w]


def get_largest_face(faces):
    if not faces:
        return None

    return max(
        faces,
        key=lambda item: item["box"][2] * item["box"][3]
    )


def get_face_embedding(face_img):
    if face_img is None or face_img.size == 0:
        raise ValueError("空图片，无法提取人脸特征")

    rgb = cv2.cvtColor(face_img, cv2.COLOR_BGR2RGB)

    result = DeepFace.represent(
        img_path=rgb,
        model_name=MODEL_NAME,
        detector_backend="skip",
        enforce_detection=False
    )

    embedding = np.array(result[0]["embedding"], dtype=np.float32)

    norm = np.linalg.norm(embedding)
    if norm == 0:
        raise ValueError("人脸特征异常")

    embedding = embedding / norm
    return embedding.tolist()


def cosine_distance(emb1, emb2):
    v1 = np.array(emb1, dtype=np.float32)
    v2 = np.array(emb2, dtype=np.float32)

    v1 = v1 / (np.linalg.norm(v1) + 1e-12)
    v2 = v2 / (np.linalg.norm(v2) + 1e-12)

    similarity = float(np.dot(v1, v2))
    distance = 1.0 - similarity

    return distance


def match_student(query_embedding, student_rows):
    best_row = None
    best_distance = 999.0

    for row in student_rows:
        db_embedding = json.loads(row["embedding"])
        distance = cosine_distance(query_embedding, db_embedding)

        if distance < best_distance:
            best_distance = distance
            best_row = row

    if best_row is None:
        return None

    if best_distance <= MATCH_THRESHOLD:
        confidence = max(0.0, 1.0 - best_distance / MATCH_THRESHOLD)

        return {
            "student_id": best_row["student_id"],
            "name": best_row["name"],
            "class_name": best_row["class_name"],
            "distance": round(best_distance, 4),
            "confidence": round(confidence * 100, 2)
        }

    return None


def analyze_emotion(face_img):
    if face_img is None or face_img.size == 0:
        return {
            "emotion": "未知",
            "raw_emotion": "unknown",
            "score": 0.0
        }

    rgb = cv2.cvtColor(face_img, cv2.COLOR_BGR2RGB)

    try:
        result = DeepFace.analyze(
            img_path=rgb,
            actions=["emotion"],
            detector_backend="skip",
            enforce_detection=False,
            silent=True
        )

        if isinstance(result, list):
            result = result[0]

        raw_emotion = result.get("dominant_emotion", "unknown")
        score = result.get("emotion", {}).get(raw_emotion, 0.0)

        return {
            "emotion": EMOTION_MAP.get(raw_emotion, raw_emotion),
            "raw_emotion": raw_emotion,
            "score": round(float(score), 2)
        }

    except Exception:
        return {
            "emotion": "未知",
            "raw_emotion": "unknown",
            "score": 0.0
        }

from pathlib import Path
import re

path = Path("ai_core.py")
text = path.read_text(encoding="utf-8")

new_func = r'''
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
'''

pattern = r"def detect_faces\(img\):.*?\ndef crop_face\(img, box\):"
replacement = new_func + "\n\ndef crop_face(img, box):"

new_text, count = re.subn(pattern, replacement, text, flags=re.S)

if count == 0:
    print("没有替换成功，请把 ai_core.py 中 detect_faces 函数附近截图发我")
else:
    path.write_text(new_text, encoding="utf-8")
    print("detect_faces 函数修改成功")

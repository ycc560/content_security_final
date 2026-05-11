from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
FACE_RAW_DIR = DATA_DIR / "faces_raw"
UPLOAD_DIR = DATA_DIR / "uploads"
CROP_DIR = DATA_DIR / "crops"
RESULT_DIR = DATA_DIR / "result"

DB_PATH = DATA_DIR / "attendance_ai.db"

# 自动寻找桌面上的 face_data.zip
CANDIDATE_FACE_ZIPS = [
    Path.home() / "Desktop" / "face_data.zip",
    Path.home() / "OneDrive" / "Desktop" / "face_data.zip",
    Path.home() / "桌面" / "face_data.zip",
]

DEFAULT_FACE_ZIP = None
for p in CANDIDATE_FACE_ZIPS:
    if p.exists():
        DEFAULT_FACE_ZIP = p
        break

# 如果自动找不到，后面 import_faces.py 会提示你
if DEFAULT_FACE_ZIP is None:
    DEFAULT_FACE_ZIP = Path.home() / "Desktop" / "face_data.zip"

MODEL_NAME = "Facenet512"

# 人脸匹配阈值：
# 0.30 更严格，误识别少，但可能识别不出来；
# 0.40 更宽松，识别更多，但可能误识别；
# 先用 0.35。
MATCH_THRESHOLD = 0.35

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".bmp"}

for d in [DATA_DIR, FACE_RAW_DIR, UPLOAD_DIR, CROP_DIR, RESULT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

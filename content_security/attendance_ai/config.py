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

# ---------- 活体检测与抗呈现式攻击（照片 / 屏显含视频回放）----------
# 与 liveness.py 中特征一一对应，便于实验调参与撰写报告。
LIVENESS_ENABLED = True
# True：整体更严（提高攻击检出，可能增加误拒真）
LIVENESS_STRICT = False
LIVENESS_STRICT_RISK_SCALE = 1.18

# 人脸边长过小则弱化判别（远距、小人脸）
LIVENESS_MIN_FACE_SIDE = 48
LIVENESS_SMALL_FACE_DEFAULT_SCORE = 0.82

# 融合后 live_score = 1 - risk，高于阈值判为真人（略严以压照片误过）
LIVENESS_ACCEPT_THRESHOLD = 0.545
LIVENESS_ACCEPT_THRESHOLD_STRICT = 0.60

# 融合后再乘，抬攻击侧总风险
LIVENESS_RISK_GLOBAL_SCALE = 1.18

# 子分数权重（含新增三个物理级防御特征）
LIVENESS_WEIGHTS = {
    "texture": 0.13,
    "chroma": 0.11,
    "banding": 0.10,
    "hf": 0.08,
    "glare": 0.05,
    "hetero": 0.09,
    "context": 0.14,
    "detail": 0.09,
    "flatchrom": 0.09,
    "skin": 0.06,   # YCbCr 肤色聚类紧密度
    "sat": 0.04,    # HSV 饱和度均匀性
    "aniso": 0.02,  # 频域各向异性
}

# 脸外环带梯度 / 脸区梯度（收紧：略高比值也开始记攻击）
LIVENESS_CTX_RATIO_HARD = 0.10
LIVENESS_CTX_RATIO_SOFT = 0.30

# micro_detail_gain = Laplace(orig) / Laplace(GaussianBlur)；二次成像易偏低
LIVENESS_MICRO_GAIN_HARD = 1.48
LIVENESS_MICRO_GAIN_SOFT = 2.38

# 低梯度像素上 BGR 色度幅 std；打印常偏低（低于 HARD 攻击子分拉满）
LIVENESS_FLATCHROM_HARD = 2.15
LIVENESS_FLATCHROM_SOFT = 6.2

# Laplacian 方差：低于 SOFT 开始累积攻击分，低于 HARD 接近满分攻击子项
LIVENESS_LAP_SOFT = 48.0
LIVENESS_LAP_HARD = 12.0

# LAB 色度动态：打印/屏摄常更「平」
LIVENESS_CHROMA_SOFT = 9.6
LIVENESS_CHROMA_HARD = 5.5

# 分块灰度 std 的变异系数：过低更像平整照片/纸面
LIVENESS_HETERO_LOW_FULL = 0.115
LIVENESS_HETERO_HIGH_CLEAR = 0.198

# 纹理+色度同时偏弱时追加风险；三因子和用于「多弱并存」类照片
LIVENESS_PHOTO_LAP_MIN = 0.18
LIVENESS_PHOTO_CHROMA_MIN = 0.14
LIVENESS_PHOTO_AND_BOOST = 0.11
LIVENESS_PHOTO_SUM_MIN = 0.58
LIVENESS_PHOTO_SUM_BOOST = 0.095
LIVENESS_PHOTO_TRIPLE_MIN = 0.32
LIVENESS_PHOTO_TRIPLE_BOOST = 0.11
LIVENESS_PHOTO_BOOST_CAP = 0.38

# 整图脸外梯度比 raw：越低越像举照片/怼屏（与 ROI 纹理强弱解耦）
LIVENESS_PHOTO_CTX_RAW_TIGHT = 0.26
LIVENESS_PHOTO_CTX_BOOST_TIGHT = 0.14
LIVENESS_PHOTO_CTX_RAW_LOOSE = 0.36
LIVENESS_PHOTO_CTX_BOOST_LOOSE = 0.075

# 脸占整图面积较大且脸外梯度仍偏弱 → 典型大头照/举屏
LIVENESS_PHOTO_BIGFACE_AREA = 0.52
LIVENESS_PHOTO_BIGFACE_CTX_MAX = 0.40
LIVENESS_PHOTO_BIGFACE_BOOST = 0.09

# 水平带结构分（liveness 内为 p95/p50 型比值，尺度与旧版不同）
LIVENESS_BAND_SOFT = 5.5
LIVENESS_BAND_HARD = 14.0

# 频域中环能量占比（真人摄像头也常 0.10~0.14，区间过窄会全员高风险）
LIVENESS_HF_SOFT = 0.102
LIVENESS_HF_HARD = 0.168

# 高光饱和像素占比
LIVENESS_GLARE_SOFT = 0.012
LIVENESS_GLARE_HARD = 0.065

# YCbCr 肤色聚类：落在椭圆内像素比例；低于 HARD 判为攻击
LIVENESS_SKIN_CLUSTER_HARD = 0.05
LIVENESS_SKIN_CLUSTER_SOFT = 0.20

# HSV 饱和度标准差；低于 HARD 判为屏幕发光攻击
LIVENESS_SAT_UNIFORM_HARD = 8.0
LIVENESS_SAT_UNIFORM_SOFT = 20.0

# 频域各向异性 |H_energy/V_energy - 1|；高于 HARD 判为摩尔纹方向性攻击
LIVENESS_FFT_ANISO_SOFT = 0.25
LIVENESS_FFT_ANISO_HARD = 0.80

for d in [DATA_DIR, FACE_RAW_DIR, UPLOAD_DIR, CROP_DIR, RESULT_DIR]:
    d.mkdir(parents=True, exist_ok=True)

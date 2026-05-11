"""
单帧活体与呈现式攻击（打印照片、电子屏翻拍含视频回放）统一检测。

技术说明：
- 照片攻击与屏显/视频攻击在单帧上均表现为「对真实场景的二次成像」，
  往往伴随纹理衰减、色度压缩、周期性摩尔纹/扫描带等可分离线索。
- 新增三个物理级防御特征：
  1. YCbCr 肤色聚类紧密度（真人皮肤 Cb/Cr 分布集中于椭圆区域）
  2. HSV 饱和度梯度异常（屏幕发光使饱和度空间分布异常均匀）
  3. 频域各向异性（屏幕摩尔纹在水平/垂直方向产生方向性能量集中）
- 本模块用同一套特征与融合逻辑同时覆盖两类攻击，阈值在 config 中集中配置。

依赖：OpenCV / NumPy（与 ai_core 一致），不引入额外深度学习权重，便于部署。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np


def _clip01(x: float) -> float:
    v = float(np.asarray(x, dtype=np.float64).item())
    return float(max(0.0, min(1.0, v)))


def _as_py_float(x: Any, default: float = 0.5) -> float:
    try:
        v = float(np.asarray(x, dtype=np.float64).item())
        if not np.isfinite(v):
            return default
        return v
    except (TypeError, ValueError, OverflowError):
        return default


def _laplacian_variance(gray: np.ndarray) -> float:
    if gray.size == 0:
        return 0.0
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def _chroma_spread_lab(face_bgr: np.ndarray) -> float:
    """LAB 下 a、b 色度标准差之和；二次成像常压低色度动态范围。"""
    if face_bgr is None or face_bgr.size == 0:
        return 0.0
    lab = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2LAB)
    a = lab[:, :, 1].astype(np.float32) - 128.0
    b = lab[:, :, 2].astype(np.float32) - 128.0
    return float(np.std(a) + np.std(b))


def _horizontal_banding_score(gray: np.ndarray) -> float:
    """
    屏显/视频翻拍常见水平刷新带：对「行间水平梯度强度」沿垂直方向做 1D 频谱分析。

    说明：旧版用 peak/median，真人脸因五官上下分布会在垂直方向产生强低频，
    median 很小 → 比值虚高，导致误报。现改为：去大尺度垂直趋势 + 分位数比值 + 限幅。
    """
    if gray is None or gray.shape[0] < 16 or gray.shape[1] < 8:
        return 0.0
    g = cv2.resize(gray, (min(192, gray.shape[1]), min(192, gray.shape[0])), interpolation=cv2.INTER_AREA)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    row_feat = np.mean(np.abs(gx), axis=1).astype(np.float32)
    # 去掉缓慢垂直变化（人脸轮廓、光照渐变），减轻假周期
    k = max(5, row_feat.size // 12 | 1)
    kernel = np.ones(k, dtype=np.float32) / float(k)
    low = np.convolve(row_feat, kernel, mode="same")
    row_feat = row_feat - low
    row_feat -= float(row_feat.mean())
    spec = np.abs(np.fft.rfft(row_feat))
    if spec.size <= 12:
        return 0.0
    # 跳过直流与极低频（与脸长尺度相关）
    spec = spec[3 : max(3, len(spec) * 2 // 3)]
    if spec.size < 4:
        return 0.0
    p50 = float(np.percentile(spec, 50)) + 1e-6
    p95 = float(np.percentile(spec, 95))
    ratio = p95 / p50
    # 典型真人画面经处理后多在 2~12；屏摄条纹仍可能明显偏高
    return float(min(ratio, 40.0))


def _highfreq_fft_ratio(gray: np.ndarray, r_inner: float = 0.12, r_outer: float = 0.42) -> float:
    """
    2D 频域中高环能量占比。屏摄摩尔纹、栅格往往在特定频段聚集能量。
    r_inner/r_outer 为相对半径（相对半宽）。
    """
    if gray is None or gray.shape[0] < 16 or gray.shape[1] < 16:
        return 0.0
    g = gray.astype(np.float32)
    g = cv2.resize(g, (128, 128), interpolation=cv2.INTER_AREA)
    g = g - float(g.mean())
    f = np.fft.fftshift(np.fft.fft2(g))
    mag = np.abs(f).astype(np.float64)
    h, w = mag.shape
    cy, cx = h // 2, w // 2
    yy, xx = np.ogrid[:h, :w]
    ry = (yy - cy) / max(h / 2.0, 1e-6)
    rx = (xx - cx) / max(w / 2.0, 1e-6)
    rr = np.sqrt(rx * rx + ry * ry)
    ring = (rr >= r_inner) & (rr <= r_outer)
    total = float(np.sum(mag)) + 1e-9
    return float(np.sum(mag[ring]) / total)


def _specular_ratio(gray: np.ndarray, thr: int = 250) -> float:
    """过曝高光占比；屏面镜面反射常见。"""
    if gray is None or gray.size == 0:
        return 0.0
    return float(np.mean(gray >= thr))


def _surround_face_gradient_ratio(
    full_bgr: np.ndarray,
    box: Sequence[int],
) -> Optional[float]:
    """
    整图下：人脸框外「扩边环形区」平均梯度 / 人脸区内平均梯度。
    手持照片、证件照贴镜头常使人脸占比大，环带或画面边缘梯度远弱于真人自拍含背景场景。
    环形像素过少时用画面四边窄带（扣掉人脸矩形）作 fallback。
    """
    if full_bgr is None or box is None or len(box) < 4:
        return None
    x, y, w, h = int(box[0]), int(box[1]), int(box[2]), int(box[3])
    H, W = full_bgr.shape[:2]
    if w < 12 or h < 12 or x < 0 or y < 0 or x + w > W or y + h > H:
        return None

    gray = cv2.cvtColor(full_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)

    inner = np.zeros((H, W), dtype=np.uint8)
    inner[y : y + h, x : x + w] = 1
    mx = int(max(8, w * 0.4))
    my = int(max(8, h * 0.4))
    x0, y0 = max(0, x - mx), max(0, y - my)
    x1, y1 = min(W, x + w + mx), min(H, y + h + my)
    outer = np.zeros((H, W), dtype=np.uint8)
    outer[y0:y1, x0:x1] = 1
    ring = (outer > 0) & (inner == 0)

    ring_mask = ring
    if int(np.count_nonzero(ring_mask)) < 100:
        m = max(10, min(H, W) // 22)
        edge = np.zeros((H, W), dtype=bool)
        edge[:m, :] = True
        edge[-m:, :] = True
        edge[:, :m] = True
        edge[:, -m:] = True
        face_zone = np.zeros((H, W), dtype=bool)
        face_zone[y : y + h, x : x + w] = True
        ring_mask = edge & (~face_zone)

    if int(np.count_nonzero(ring_mask)) < 50:
        return None

    face_mean = float(np.mean(mag[inner > 0]))
    ring_mean = float(np.mean(mag[ring_mask]))
    if face_mean < 0.8:
        return None
    return ring_mean / (face_mean + 1e-6)


def _flat_region_chroma_spread(face_bgr: np.ndarray, gray: np.ndarray) -> float:
    """
    在灰度梯度较小的像素上，看 BGR 色度幅 max-min 的标准差。
    传感器直拍在「相对平」的肤质区仍有微弱色度颗粒；印刷/屏显二次成像常更「糊成一片」。
    像素不足时返回中性偏高值，避免误伤。
    """
    if face_bgr is None or gray is None or face_bgr.size == 0:
        return 8.0
    fb = cv2.resize(face_bgr, (96, 96), interpolation=cv2.INTER_AREA)
    g = cv2.resize(gray, (96, 96), interpolation=cv2.INTER_AREA).astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    gm = np.sqrt(gx * gx + gy * gy)
    thr = float(np.percentile(gm, 38))
    mask = gm < max(thr, 0.8)
    if int(np.count_nonzero(mask)) < 100:
        return 8.0
    b_ch, g_ch, r_ch = cv2.split(fb.astype(np.float32))
    chrom = np.maximum(np.maximum(r_ch, g_ch), b_ch) - np.minimum(np.minimum(r_ch, g_ch), b_ch)
    vals = chrom[mask].ravel()
    return float(np.std(vals))


def _micro_detail_gain(gray: np.ndarray) -> float:
    """
    细尺度 Laplacian 能量 / 强平滑后再 Laplacian 的能量。
    二次印刷、屏摄链路常削弱可恢复的超高频相对中频；直拍传感器相对更易保留该比值。

    注意：在 OpenCV 4.10+ 部分构建上对 float32 输入调用 Laplacian 会抛
    Unsupported combination of source/destination format；此处统一用 uint8 计算。
    """
    if gray is None or gray.shape[0] < 24 or gray.shape[1] < 24:
        return 0.0
    g_u8 = cv2.resize(gray, (112, 112), interpolation=cv2.INTER_AREA)
    if g_u8.dtype != np.uint8:
        g_u8 = np.clip(g_u8, 0, 255).astype(np.uint8)
    v0 = float(cv2.Laplacian(g_u8, cv2.CV_64F).var())
    g_blur = cv2.GaussianBlur(g_u8, (7, 7), 0)
    v1 = float(cv2.Laplacian(g_blur, cv2.CV_64F).var())
    return float(v0 / (v1 + 1e-6))


def _block_std_heterogeneity(gray: np.ndarray, blocks: int = 7) -> float:
    """
    分块灰度标准差的变异系数 std(block_std)/mean(block_std)。
    真人脸局部明暗、毛孔/胡须等使块间差异更大；平整打印纸、过塑照片常更「匀」。
    """
    if gray is None or gray.shape[0] < 24 or gray.shape[1] < 24:
        return 0.0
    g = cv2.resize(gray, (98, 98), interpolation=cv2.INTER_AREA)
    h, w = g.shape[:2]
    bh, bw = h // blocks, w // blocks
    if bh < 3 or bw < 3:
        return 0.0
    stds: List[float] = []
    for bi in range(blocks):
        for bj in range(blocks):
            patch = g[bi * bh : (bi + 1) * bh, bj * bw : (bj + 1) * bw]
            stds.append(float(np.std(patch.astype(np.float32))))
    arr = np.array(stds, dtype=np.float64)
    m = float(np.mean(arr)) + 1e-6
    ratio = float(np.std(arr) / m)
    return float(min(ratio, 3.5))


def _ycbcr_skin_cluster_score(face_bgr: np.ndarray) -> float:
    """
    YCbCr 肤色聚类紧密度。真人皮肤的 Cb/Cr 分量集中在椭圆区域
    (Cb∈[77,127], Cr∈[133,173])；屏幕发光或打印色偏使分布散开。
    返回落在肤色椭圆内的像素比例，越低越像攻击。
    """
    if face_bgr is None or face_bgr.size == 0:
        return 0.5
    img = cv2.resize(face_bgr, (96, 96), interpolation=cv2.INTER_AREA)
    ycbcr = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)  # OpenCV: Y,Cr,Cb
    cb = ycbcr[:, :, 2].astype(np.float32)
    cr = ycbcr[:, :, 1].astype(np.float32)
    # 椭圆中心 (Cb=102, Cr=153)，半轴 a=25(Cb), b=20(Cr)
    dist = ((cb - 102.0) / 25.0) ** 2 + ((cr - 153.0) / 20.0) ** 2
    skin_ratio = float(np.mean(dist <= 1.0))
    return skin_ratio


def _hsv_saturation_uniformity(face_bgr: np.ndarray) -> float:
    """
    HSV 饱和度空间均匀性。屏幕发光使整个人脸区域饱和度异常均匀（std 偏低）；
    真人皮肤因毛孔、阴影、高光使饱和度分布有自然起伏。
    返回饱和度标准差，越低越像屏幕攻击。
    """
    if face_bgr is None or face_bgr.size == 0:
        return 30.0
    img = cv2.resize(face_bgr, (96, 96), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    s = hsv[:, :, 1].astype(np.float32)
    return float(np.std(s))


def _fft_anisotropy_score(gray: np.ndarray) -> float:
    """
    频域各向异性。屏幕摩尔纹/像素栅格在水平或垂直方向产生方向性能量集中，
    使水平能量带与垂直能量带之比偏离 1.0。
    返回 |H_energy/V_energy - 1|，越大越像屏幕攻击。
    """
    if gray is None or gray.shape[0] < 32 or gray.shape[1] < 32:
        return 0.0
    g = cv2.resize(gray, (128, 128), interpolation=cv2.INTER_AREA).astype(np.float32)
    g -= g.mean()
    f = np.fft.fftshift(np.fft.fft2(g))
    mag = np.abs(f).astype(np.float64)
    h, w = mag.shape
    cy, cx = h // 2, w // 2
    # 水平带：中心行 ±8% 高度范围
    bw = max(3, int(h * 0.08))
    h_band = float(np.sum(mag[cy - bw : cy + bw, :]))
    v_band = float(np.sum(mag[:, cx - bw : cx + bw]))
    ratio = h_band / (v_band + 1e-9)
    return float(abs(ratio - 1.0))


def _photo_presentation_boost(
    parts: Dict[str, float],
    cfg: Any,
    ctx_ratio: Optional[float] = None,
    face_area_ratio: Optional[float] = None,
) -> float:
    """
    打印/二次成像常同时压低「细纹理」与「色度动态」，与真人单因素偶发偏低不同。
    整图脸外梯度比偏低时，即使人脸 ROI 仍「锐」，也强烈提示举照片/怼屏构图。
    """
    s_lap = parts["texture_flat"]
    s_chroma = parts["chroma_flat"]
    s_hetero = parts.get("micro_patch_flat", 0.0)
    boost = 0.0
    if s_lap >= float(cfg.LIVENESS_PHOTO_LAP_MIN) and s_chroma >= float(cfg.LIVENESS_PHOTO_CHROMA_MIN):
        boost += float(cfg.LIVENESS_PHOTO_AND_BOOST)
    sm = s_lap + s_chroma
    if sm >= float(cfg.LIVENESS_PHOTO_SUM_MIN):
        boost += float(cfg.LIVENESS_PHOTO_SUM_BOOST)
    tri = s_lap + s_chroma + s_hetero
    if tri >= float(cfg.LIVENESS_PHOTO_TRIPLE_MIN):
        boost += float(cfg.LIVENESS_PHOTO_TRIPLE_BOOST)

    if ctx_ratio is not None:
        if ctx_ratio < float(cfg.LIVENESS_PHOTO_CTX_RAW_TIGHT):
            boost += float(cfg.LIVENESS_PHOTO_CTX_BOOST_TIGHT)
        elif ctx_ratio < float(cfg.LIVENESS_PHOTO_CTX_RAW_LOOSE):
            boost += float(cfg.LIVENESS_PHOTO_CTX_BOOST_LOOSE)

    if (
        face_area_ratio is not None
        and ctx_ratio is not None
        and face_area_ratio >= float(cfg.LIVENESS_PHOTO_BIGFACE_AREA)
        and ctx_ratio < float(cfg.LIVENESS_PHOTO_BIGFACE_CTX_MAX)
    ):
        boost += float(cfg.LIVENESS_PHOTO_BIGFACE_BOOST)

    return min(float(cfg.LIVENESS_PHOTO_BOOST_CAP), boost)


def _subscores(
    lap_var: float,
    chroma: float,
    band: float,
    hf_ratio: float,
    glare: float,
    hetero: float,
    context_ratio: Optional[float],
    micro_gain: float,
    flat_chroma_std: float,
    cfg: Any,
    face_area_ratio: Optional[float] = None,
    skin_cluster: float = 0.5,
    sat_uniformity: float = 30.0,
    fft_anisotropy: float = 0.0,
) -> Tuple[Dict[str, float], float]:
    """各子项归一化到 [0,1]，越大越像攻击。"""

    def ramp_low(value: float, low: float, high: float) -> float:
        if value >= high:
            return 0.0
        if value <= low:
            return 1.0
        return _clip01((high - value) / (high - low + 1e-9))

    def ramp_high(value: float, low: float, high: float) -> float:
        if value <= low:
            return 0.0
        if value >= high:
            return 1.0
        return _clip01((value - low) / (high - low + 1e-9))

    s_lap = ramp_low(lap_var, float(cfg.LIVENESS_LAP_HARD), float(cfg.LIVENESS_LAP_SOFT))
    s_chroma = ramp_low(chroma, float(cfg.LIVENESS_CHROMA_HARD), float(cfg.LIVENESS_CHROMA_SOFT))
    s_band = ramp_high(band, cfg.LIVENESS_BAND_SOFT, cfg.LIVENESS_BAND_HARD)
    s_hf = ramp_high(hf_ratio, cfg.LIVENESS_HF_SOFT, cfg.LIVENESS_HF_HARD)
    s_glare = ramp_high(glare, cfg.LIVENESS_GLARE_SOFT, cfg.LIVENESS_GLARE_HARD)
    s_hetero = ramp_low(hetero, cfg.LIVENESS_HETERO_LOW_FULL, cfg.LIVENESS_HETERO_HIGH_CLEAR)

    if context_ratio is None:
        s_context = 0.0
    else:
        s_context = ramp_low(
            context_ratio,
            float(cfg.LIVENESS_CTX_RATIO_HARD),
            float(cfg.LIVENESS_CTX_RATIO_SOFT),
        )

    s_detail = ramp_low(
        micro_gain,
        float(cfg.LIVENESS_MICRO_GAIN_HARD),
        float(cfg.LIVENESS_MICRO_GAIN_SOFT),
    )

    s_flatchrom = ramp_low(
        flat_chroma_std,
        float(cfg.LIVENESS_FLATCHROM_HARD),
        float(cfg.LIVENESS_FLATCHROM_SOFT),
    )

    # --- 新增三个物理级防御特征 ---
    # YCbCr 肤色聚类：落在肤色椭圆内比例低 → 攻击（屏幕色偏/打印色偏）
    s_skin = ramp_low(
        skin_cluster,
        float(getattr(cfg, "LIVENESS_SKIN_CLUSTER_HARD", 0.05)),
        float(getattr(cfg, "LIVENESS_SKIN_CLUSTER_SOFT", 0.20)),
    )

    # HSV 饱和度均匀性：std 偏低 → 屏幕发光使饱和度异常均匀
    s_sat = ramp_low(
        sat_uniformity,
        float(getattr(cfg, "LIVENESS_SAT_UNIFORM_HARD", 8.0)),
        float(getattr(cfg, "LIVENESS_SAT_UNIFORM_SOFT", 20.0)),
    )

    # 频域各向异性：|H/V - 1| 偏大 → 屏幕摩尔纹方向性能量集中
    s_aniso = ramp_high(
        fft_anisotropy,
        float(getattr(cfg, "LIVENESS_FFT_ANISO_SOFT", 0.25)),
        float(getattr(cfg, "LIVENESS_FFT_ANISO_HARD", 0.80)),
    )

    parts = {
        "texture_flat": s_lap,
        "chroma_flat": s_chroma,
        "horizontal_banding": s_band,
        "moire_hf_ring": s_hf,
        "specular_glare": s_glare,
        "micro_patch_flat": s_hetero,
        "surround_context_flat": s_context,
        "micro_detail_weak": s_detail,
        "flat_chroma_dull": s_flatchrom,
        "skin_cluster_weak": s_skin,
        "sat_too_uniform": s_sat,
        "fft_anisotropy": s_aniso,
    }

    w = getattr(cfg, "LIVENESS_WEIGHTS", {}) or {}
    risk = (
        float(w.get("texture", 0.13)) * s_lap
        + float(w.get("chroma", 0.11)) * s_chroma
        + float(w.get("banding", 0.10)) * s_band
        + float(w.get("hf", 0.08)) * s_hf
        + float(w.get("glare", 0.05)) * s_glare
        + float(w.get("hetero", 0.09)) * s_hetero
        + float(w.get("context", 0.14)) * s_context
        + float(w.get("detail", 0.09)) * s_detail
        + float(w.get("flatchrom", 0.09)) * s_flatchrom
        + float(w.get("skin", 0.06)) * s_skin
        + float(w.get("sat", 0.04)) * s_sat
        + float(w.get("aniso", 0.02)) * s_aniso
    )
    risk = min(
        1.0,
        risk + _photo_presentation_boost(parts, cfg, context_ratio, face_area_ratio),
    )
    risk = min(1.0, risk * float(cfg.LIVENESS_RISK_GLOBAL_SCALE))
    if cfg.LIVENESS_STRICT:
        risk = min(1.0, risk * float(cfg.LIVENESS_STRICT_RISK_SCALE))

    return parts, _as_py_float(risk, 0.5)


def _decide(
    parts: Dict[str, float],
    risk: float,
    cfg: Any,
) -> Tuple[bool, float, List[str]]:
    reasons: List[str] = []
    live_score = _clip01(1.0 - risk)

    # 不使用强否决压分：单帧下「摩尔/条纹」与真人摄像头都易出现偏高频域能量，
    # 原 LIVENESS_KILL_HF_RAW(0.128) 低于 HF 归一化上沿，导致长期误触、live_score 锁 0.35。
    # 抗攻击仅保留加权融合 + 阈值；极端攻击主要靠多线索同时偏高体现。

    thr = float(cfg.LIVENESS_ACCEPT_THRESHOLD_STRICT if cfg.LIVENESS_STRICT else cfg.LIVENESS_ACCEPT_THRESHOLD)
    is_live = live_score >= thr
    if not is_live:
        # 简要原因：取贡献最大的子项（含 micro_patch_flat）
        ranked = sorted(parts.items(), key=lambda kv: kv[1], reverse=True)
        for k, v in ranked[:3]:
            if v >= 0.25:
                reasons.append(k)
        if not reasons:
            reasons.append("fused_score_below_threshold")
    return is_live, live_score, reasons


def analyze_liveness(
    face_bgr: np.ndarray,
    full_bgr: Optional[np.ndarray] = None,
    cfg: Optional[Any] = None,
    face_box_full: Optional[Sequence[int]] = None,
) -> Dict[str, Any]:
    """
    对已经抠出的人脸 ROI 做活体与呈现式攻击判别。

    :param face_bgr: BGR，人脸区域（与考勤 detect+crop 一致）
    :param full_bgr: 可选整图，与人脸框配合计算「脸外背景」梯度比，抑制举照片攻击
    :param face_box_full: 人脸框 [x,y,w,h]，与 detect_faces 在全图坐标一致
    :param cfg: 配置模块（默认读 config）
    """
    if cfg is None:
        import config as cfg  # noqa: WPS433 — 运行期默认配置

    out: Dict[str, Any] = {
        "is_live": True,
        "live_score": 1.0,
        "attack_risk": 0.0,
        "reasons": [],
        "features": {},
        "skipped": False,
    }

    if not getattr(cfg, "LIVENESS_ENABLED", True):
        out["skipped"] = True
        out["reasons"].append("liveness_disabled")
        return out

    if face_bgr is None or face_bgr.size == 0:
        out["is_live"] = False
        out["live_score"] = 0.0
        out["attack_risk"] = 1.0
        out["reasons"].append("empty_face")
        return out

    # 统一为 3 通道 uint8，避免灰度/带 Alpha 时 cvtColor 抛错
    if len(face_bgr.shape) == 2:
        face_bgr = cv2.cvtColor(face_bgr, cv2.COLOR_GRAY2BGR)
    elif face_bgr.shape[2] == 4:
        face_bgr = cv2.cvtColor(face_bgr, cv2.COLOR_BGRA2BGR)
    if face_bgr.dtype != np.uint8:
        face_bgr = np.clip(face_bgr, 0, 255).astype(np.uint8)

    h, w = face_bgr.shape[:2]
    min_side = min(h, w)
    if min_side < int(cfg.LIVENESS_MIN_FACE_SIDE):
        out["skipped"] = True
        out["reasons"].append("face_too_small")
        # 人脸过小时不过度惩罚，避免远距打卡误杀
        out["live_score"] = float(cfg.LIVENESS_SMALL_FACE_DEFAULT_SCORE)
        out["attack_risk"] = 1.0 - out["live_score"]
        return out

    gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)

    lap_var = _laplacian_variance(gray)
    chroma = _chroma_spread_lab(face_bgr)
    band = _horizontal_banding_score(gray)
    hf_ratio = _highfreq_fft_ratio(gray)
    glare = _specular_ratio(gray)
    hetero = _block_std_heterogeneity(gray)
    micro_gain = _micro_detail_gain(gray)
    flat_ch = _flat_region_chroma_spread(face_bgr, gray)
    skin_cluster = _ycbcr_skin_cluster_score(face_bgr)
    sat_uniformity = _hsv_saturation_uniformity(face_bgr)
    fft_anisotropy = _fft_anisotropy_score(gray)
    ctx_ratio: Optional[float] = None
    face_area_ratio: Optional[float] = None
    if full_bgr is not None and face_box_full is not None:
        ctx_ratio = _surround_face_gradient_ratio(full_bgr, face_box_full)
        bx, by, bw, bh = (int(face_box_full[i]) for i in range(4))
        face_area_ratio = (bw * bh) / float(full_bgr.shape[0] * full_bgr.shape[1] + 1e-9)

    features = {
        "laplacian_var": lap_var,
        "chroma_std_sum": chroma,
        "banding_peak_ratio": band,
        "fft_hf_ring_ratio": hf_ratio,
        "specular_ratio": glare,
        "block_std_heterogeneity": hetero,
        "micro_detail_gain": micro_gain,
        "surround_face_grad_ratio": ctx_ratio,
        "flat_chroma_std": flat_ch,
        "face_area_ratio_full": face_area_ratio,
        "ycbcr_skin_cluster": skin_cluster,
        "hsv_sat_uniformity": sat_uniformity,
        "fft_anisotropy": fft_anisotropy,
    }
    out["features"] = features

    parts, risk = _subscores(
        lap_var,
        chroma,
        band,
        hf_ratio,
        glare,
        hetero,
        ctx_ratio,
        micro_gain,
        flat_ch,
        cfg,
        face_area_ratio,
        skin_cluster=skin_cluster,
        sat_uniformity=sat_uniformity,
        fft_anisotropy=fft_anisotropy,
    )
    out["attack_risk"] = _as_py_float(risk, 0.5)
    out["part_scores"] = parts

    is_live, live_score, reasons = _decide(parts, risk, cfg)
    out["is_live"] = bool(is_live)
    out["live_score"] = _as_py_float(live_score, 0.5)
    out["reasons"] = reasons
    return out

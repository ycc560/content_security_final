"""
活体与呈现式攻击检测 — 离线评测脚本（与线上考勤共用 liveness.analyze_liveness）。

用于实验报告：在自建的「真人抓拍 / 照片攻击 / 屏摄(含视频)攻击」样本目录上
统计准确率、漏检率，并可选扫描阈值。

用法示例（PowerShell）::

    cd content_security/attendance_ai
    python evaluate_liveness.py --live_dir ./samples/live --attack_dir ./samples/attack

目录中递归收集 jpg/png/bmp；标签由目录划分（live=真人，attack=各类呈现式攻击）。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Tuple

import cv2

import config as cfg
from liveness import analyze_liveness


def _collect_images(root: Path) -> List[Path]:
    exts = {".jpg", ".jpeg", ".png", ".bmp"}
    if not root.exists():
        return []
    out: List[Path] = []
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts:
            out.append(p)
    return sorted(out)


def _read_bgr(path: Path):
    data = path.read_bytes()
    import numpy as np

    arr = np.frombuffer(data, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_COLOR)


def main() -> int:
    parser = argparse.ArgumentParser(description="离线评测活体与呈现式攻击检测")
    parser.add_argument("--live_dir", type=str, default="", help="真人样本目录")
    parser.add_argument("--attack_dir", type=str, default="", help="攻击样本目录（照片/屏摄/视频帧）")
    parser.add_argument("--face_cache", action="store_true", help="若样本已是抠出的人脸小图，直接整图当人脸")
    args = parser.parse_args()

    live_dir = Path(args.live_dir) if args.live_dir else None
    attack_dir = Path(args.attack_dir) if args.attack_dir else None

    if not live_dir and not attack_dir:
        print("请至少指定 --live_dir 或 --attack_dir", file=sys.stderr)
        return 2

    pairs: List[Tuple[Path, int]] = []
    if live_dir:
        for p in _collect_images(live_dir):
            pairs.append((p, 1))
    if attack_dir:
        for p in _collect_images(attack_dir):
            pairs.append((p, 0))

    if not pairs:
        print("未找到任何图片，请检查目录路径", file=sys.stderr)
        return 2

    tp = fp = tn = fn = 0

    for path, y_true_live in pairs:
        img = _read_bgr(path)
        if img is None:
            continue

        if args.face_cache:
            face = img
            r = analyze_liveness(face, cfg=cfg)
        else:
            from ai_core import crop_face, detect_faces, get_largest_face

            faces = detect_faces(img)
            if not faces:
                if y_true_live == 1:
                    fn += 1
                else:
                    tn += 1
                continue
            box = get_largest_face(faces)["box"]
            face = crop_face(img, box)
            r = analyze_liveness(face, full_bgr=img, cfg=cfg, face_box_full=box)
        pred_live = bool(r["is_live"])

        if y_true_live == 1 and pred_live:
            tp += 1
        elif y_true_live == 1 and not pred_live:
            fn += 1
        elif y_true_live == 0 and not pred_live:
            tn += 1
        else:
            fp += 1

    n = tp + fp + tn + fn
    acc = (tp + tn) / n if n else 0.0
    print(f"样本数: {n}")
    print(f"混淆矩阵  TP={tp} FN={fn} FP={fp} TN={tn}")
    print(f"准确率: {acc:.4f}")
    if tp + fn:
        print(f"真人通过率(TAR): {tp / (tp + fn):.4f}")
    if fp + tn:
        print(f"攻击拒绝率: {tn / (fp + tn):.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

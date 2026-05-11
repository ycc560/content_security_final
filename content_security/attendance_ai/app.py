import json
import uuid
from datetime import datetime

import pandas as pd
from flask import Flask, jsonify, request, render_template_string, send_file
from flask_cors import CORS

from ai_core import (
    allowed_image,
    analyze_emotion,
    crop_face,
    detect_faces,
    get_largest_face,
    get_face_embedding,
    match_student,
    read_image_from_bytes,
    save_image,
)
import config as app_config
from liveness import analyze_liveness
from config import CROP_DIR, RESULT_DIR, UPLOAD_DIR
from db import get_conn, init_db


app = Flask(__name__)
app.json.ensure_ascii = False
CORS(app)
init_db()


TEACHER_USERS = {
    "teacher": {
        "password": "123456",
        "id": "WHDX_T001",
        "name": "张老师",
        "role": "teacher",
    },
    "admin": {
        "password": "123456",
        "id": "WHDX_T001",
        "name": "张老师",
        "role": "teacher",
    },
}


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ok(data=None, msg="success"):
    return jsonify({
        "code": 200,
        "msg": msg,
        "data": data
    })


def fail(msg, code=400):
    return jsonify({
        "code": code,
        "msg": msg,
        "data": None
    }), code


def build_token(role, user_id):
    return f"{role}-{user_id}"


def resolve_login_user(username, password):
    username = (username or "").strip()
    password = (password or "").strip()

    teacher = TEACHER_USERS.get(username.lower())
    if teacher and password == teacher["password"]:
        return {
            "token": build_token(teacher["role"], teacher["id"]),
            "role": teacher["role"],
            "user_info": {
                "id": teacher["id"],
                "name": teacher["name"],
            }
        }

    conn = get_conn()
    row = conn.execute(
        """
        SELECT student_id, name
        FROM students
        WHERE student_id = ? OR name = ?
        LIMIT 1
        """,
        (username, username)
    ).fetchone()
    conn.close()

    if row and password == "123456":
        return {
            "token": build_token("student", row["student_id"]),
            "role": "student",
            "user_info": {
                "id": row["student_id"],
                "name": row["name"],
            }
        }

    return None


def parse_role_from_request():
    auth = request.headers.get("Authorization", "").strip()
    if not auth.lower().startswith("bearer "):
        return None

    token = auth.split(" ", 1)[1].strip()
    parts = token.split("-", 1)
    if len(parts) != 2:
        return None

    return {
        "role": parts[0],
        "id": parts[1]
    }


@app.route("/")
def index():
    html = """
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <title>合照识别与情绪分析</title>
        <style>
            body {
                font-family: "Microsoft YaHei", Arial, sans-serif;
                margin: 40px;
                background: #f3f5f7;
            }
            .box {
                background: white;
                padding: 24px;
                border-radius: 12px;
                max-width: 1000px;
                margin: auto;
                box-shadow: 0 2px 12px rgba(0,0,0,0.10);
            }
            h1 {
                margin-top: 0;
            }
            input, button {
                padding: 8px;
                margin: 8px 0;
            }
            button {
                cursor: pointer;
                background: #2f7df6;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 9px 16px;
            }
            pre {
                background: #222;
                color: #eee;
                padding: 16px;
                border-radius: 8px;
                white-space: pre-wrap;
                max-height: 520px;
                overflow: auto;
            }
            a {
                display: inline-block;
                margin-right: 16px;
                margin-top: 10px;
            }
            .hint {
                color: #666;
                font-size: 14px;
            }
        </style>
    </head>
    <body>
        <div class="box">
            <h1>合照识别与情绪分析</h1>

            <p class="hint">
                功能：上传班级合照，检测多人脸，匹配人脸库学生信息，并同步分析情绪。
            </p>

            <h2>1. 上传合照识别</h2>
            <form id="uploadForm">
                <div>
                    活动名称：
                    <input type="text" name="activity_name" value="内容安全实验课签到">
                </div>
                <div>
                    合照图片：
                    <input type="file" name="image" accept="image/*" required>
                </div>
                <button type="submit">开始识别</button>
            </form>

            <h2>2. 常用功能</h2>
            <a href="/api/students" target="_blank">查看学生人脸库</a>
            <a href="/api/activity/stats" target="_blank">查看活动参与统计</a>
            <a href="/api/emotion/stats" target="_blank">查看情绪统计</a>
            <a href="/api/activity/export" target="_blank">导出活动 Excel</a>

            <h2>3. 识别结果</h2>
            <pre id="result">等待上传合照...</pre>
        </div>

        <script>
            const form = document.getElementById("uploadForm");
            const resultBox = document.getElementById("result");

            form.addEventListener("submit", async function(e) {
                e.preventDefault();

                const formData = new FormData(form);
                resultBox.textContent = "正在识别，请稍等。第一次运行情绪模型可能会比较慢...";

                try {
                    const resp = await fetch("/api/group_photo/recognize", {
                        method: "POST",
                        body: formData
                    });

                    const data = await resp.json();
                    resultBox.textContent = JSON.stringify(data, null, 2);
                } catch (err) {
                    resultBox.textContent = "请求失败：" + err;
                }
            });
        </script>
    </body>
    </html>
    """
    return render_template_string(html)


@app.get("/api/health")
def health():
    return ok({
        "status": "running",
        "time": now_str()
    })


@app.post("/api/auth/login")
def login():
    payload = request.get_json(silent=True) or {}
    username = payload.get("username")
    password = payload.get("password")

    if not username or not password:
        return fail("用户名和密码不能为空")

    user = resolve_login_user(username, password)
    if user is None:
        return fail("用户名或密码错误", 401)

    return ok(user, "登录成功")


@app.get("/api/students")
def list_students():
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT id, student_id, name, class_name, photo_path, created_at, updated_at
        FROM students
        ORDER BY student_id
        """
    ).fetchall()
    conn.close()

    return ok([dict(row) for row in rows])


@app.post("/api/group_photo/recognize")
@app.post("/api/group_photo/analyze")
def recognize_group_photo():
    activity_name = request.form.get("activity_name", "未命名活动").strip()
    file = request.files.get("image") or request.files.get("photo_file")

    if file is None:
        return fail("请上传 image 或 photo_file 文件")

    if not allowed_image(file.filename):
        return fail("只支持 jpg、jpeg、png、bmp 格式")

    img_bytes = file.read()
    img = read_image_from_bytes(img_bytes)

    if img is None:
        return fail("图片读取失败")

    image_id = uuid.uuid4().hex[:12]
    upload_path = UPLOAD_DIR / f"group_{image_id}.jpg"
    save_image(upload_path, img)

    faces = detect_faces(img)

    if not faces:
        return fail("合照中没有检测到人脸")

    conn = get_conn()

    student_rows = conn.execute(
        """
        SELECT *
        FROM students
        ORDER BY student_id
        """
    ).fetchall()

    if not student_rows:
        conn.close()
        return fail("学生人脸库为空，请先运行 python import_faces.py")

    current_time = now_str()

    recognized_students = []
    face_results = []
    seen_student_ids = set()

    for idx, face in enumerate(faces, start=1):
        box = face["box"]
        face_img = crop_face(img, box)

        crop_path = CROP_DIR / f"group_{image_id}_face_{idx}.jpg"
        save_image(crop_path, face_img)

        emotion_result = analyze_emotion(face_img)

        try:
            embedding = get_face_embedding(face_img)
            match = match_student(embedding, student_rows)
        except Exception as e:
            match = None

        item = {
            "face_index": idx,
            "box": box,
            "detector_confidence": round(face["detector_confidence"], 4),
            "matched": False,
            "student_id": None,
            "name": None,
            "emotion": emotion_result["emotion"],
            "emotion_score": emotion_result["score"],
            "crop_path": str(crop_path)
        }

        if match is not None:
            item["matched"] = True
            item["student_id"] = match["student_id"]
            item["name"] = match["name"]
            item["match_distance"] = match["distance"]
            item["match_confidence"] = match["confidence"]

            if match["student_id"] not in seen_student_ids:
                seen_student_ids.add(match["student_id"])

                conn.execute(
                    """
                    INSERT INTO activity_logs
                    (activity_name, student_id, name, recognized_time,
                     image_path, crop_path, face_box, emotion, confidence)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        activity_name,
                        match["student_id"],
                        match["name"],
                        current_time,
                        str(upload_path),
                        str(crop_path),
                        json.dumps(box, ensure_ascii=False),
                        emotion_result["emotion"],
                        match["confidence"]
                    )
                )

                conn.execute(
                    """
                    INSERT INTO emotion_logs
                    (source_type, student_id, name, emotion, emotion_score,
                     recognized_time, image_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "group_photo",
                        match["student_id"],
                        match["name"],
                        emotion_result["emotion"],
                        emotion_result["score"],
                        current_time,
                        str(crop_path)
                    )
                )

                recognized_students.append({
                    "student_id": match["student_id"],
                    "name": match["name"],
                    "emotion": emotion_result["emotion"],
                    "match_confidence": match["confidence"]
                })

        face_results.append(item)

    conn.commit()
    conn.close()

    participant_list = [
        {
            "student_id": item["student_id"],
            "student_name": item["name"],
            "emotion": item["emotion"]
        }
        for item in recognized_students
    ]

    return ok({
        "activity_name": activity_name,
        "image_path": str(upload_path),

        # 原接口字段：保留给你自己的测试页面使用
        "detected_face_count": len(faces),
        "recognized_student_count": len(recognized_students),
        "recognized_students": recognized_students,
        "face_results": face_results,

        # 接口文档字段：给前端同学使用
        "total_faces_detected": len(faces),
        "matched_count": len(recognized_students),
        "unmatched_count": len(faces) - len(recognized_students),
        "participant_list": participant_list
    })


@app.post("/api/attendance/check")
def check_attendance():
    file = request.files.get("image_file")

    if file is None:
        return fail("请上传 image_file 文件")

    if not allowed_image(file.filename):
        return fail("只支持 jpg、jpeg、png、bmp 格式")

    img_bytes = file.read()
    img = read_image_from_bytes(img_bytes)

    if img is None:
        return fail("图片读取失败")

    image_id = uuid.uuid4().hex[:12]
    upload_path = UPLOAD_DIR / f"attendance_{image_id}.jpg"
    save_image(upload_path, img)

    faces = detect_faces(img)
    if not faces:
        return ok({
            "is_live": False,
            "student_id": None,
            "student_name": None,
            "emotion": "未知",
            "attendance_time": now_str(),
            "status": "fail"
        }, "未检测到人脸")

    largest_face = get_largest_face(faces)
    face_img = crop_face(img, largest_face["box"])
    emotion_result = analyze_emotion(face_img)
    current_time = now_str()

    try:
        liv = analyze_liveness(
            face_img,
            full_bgr=img,
            cfg=app_config,
            face_box_full=largest_face["box"],
        )
    except Exception:
        import traceback
        traceback.print_exc()
        liv = {
            "is_live": False,
            "live_score": 0.0,
            "attack_risk": 1.0,
            "reasons": ["liveness_internal_error"],
            "skipped": False,
        }
    is_live = bool(liv.get("is_live", True))
    live_score = float(liv.get("live_score", 1.0))
    attack_risk = float(liv.get("attack_risk", 0.0))
    liv_reasons = liv.get("reasons") or []

    conn = get_conn()
    student_rows = conn.execute(
        """
        SELECT *
        FROM students
        ORDER BY student_id
        """
    ).fetchall()

    match = None
    if student_rows:
        try:
            embedding = get_face_embedding(face_img)
            match = match_student(embedding, student_rows)
        except Exception:
            match = None

    # 活体与身份同时满足才记为考勤成功（同一套呈现式攻击检测管线）
    status = "success" if (match and is_live) else "fail"
    student_id = match["student_id"] if match else None
    student_name = match["name"] if match else None

    if liv.get("skipped"):
        liveness_check = "skipped"
    elif is_live:
        liveness_check = "passed"
    else:
        tail = ",".join(liv_reasons) if liv_reasons else "failed"
        liveness_check = ("failed:" + tail)[:200]

    confidence = match["confidence"] if match else None

    conn.execute(
        """
        INSERT INTO attendance_logs
        (student_id, name, attendance_time, status, emotion,
         liveness_check, is_live, image_path, match_confidence)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            student_id,
            student_name,
            current_time,
            status,
            emotion_result["emotion"],
            liveness_check,
            1 if is_live else 0,
            str(upload_path),
            confidence
        )
    )

    if match:
        conn.execute(
            """
            INSERT INTO emotion_logs
            (source_type, student_id, name, emotion, emotion_score,
             recognized_time, image_path)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "attendance",
                student_id,
                student_name,
                emotion_result["emotion"],
                emotion_result["score"],
                current_time,
                str(upload_path)
            )
        )

    conn.commit()
    conn.close()

    if not match:
        msg = "人脸比对失败"
    elif not is_live:
        msg = "活体检测未通过（疑似照片或屏摄翻拍）"
    else:
        msg = "考勤成功"

    return ok({
        "is_live": is_live,
        "live_score": round(live_score, 4),
        "attack_risk": round(attack_risk, 4),
        "liveness_reasons": liv_reasons,
        "liveness_skipped": bool(liv.get("skipped")),
        "student_id": student_id,
        "student_name": student_name,
        "emotion": emotion_result["emotion"],
        "attendance_time": current_time,
        "status": status
    }, msg)


@app.get("/api/attendance/records")
def attendance_records():
    date = (request.args.get("date") or "").strip()
    student_id = (request.args.get("student_id") or "").strip()
    auth_user = parse_role_from_request()

    if auth_user and auth_user["role"] == "student":
        student_id = auth_user["id"]

    conditions = []
    params = []

    if date:
        conditions.append("date(attendance_time) = ?")
        params.append(date)

    if student_id:
        conditions.append("student_id = ?")
        params.append(student_id)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    conn = get_conn()
    rows = conn.execute(
        f"""
        SELECT
            id AS record_id,
            student_id,
            name AS student_name,
            attendance_time,
            status,
            emotion,
            liveness_check
        FROM attendance_logs
        {where_sql}
        ORDER BY attendance_time DESC, id DESC
        """,
        params
    ).fetchall()
    conn.close()

    return ok([dict(row) for row in rows], "查询成功")


@app.get("/api/attendance/export")
def export_attendance():
    date = (request.args.get("date") or "").strip()
    student_id = (request.args.get("student_id") or "").strip()
    auth_user = parse_role_from_request()

    if auth_user and auth_user["role"] == "student":
        student_id = auth_user["id"]

    conditions = []
    params = []

    if date:
        conditions.append("date(attendance_time) = ?")
        params.append(date)

    if student_id:
        conditions.append("student_id = ?")
        params.append(student_id)

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    conn = get_conn()
    rows = conn.execute(
        f"""
        SELECT
            id AS 记录ID,
            student_id AS 学号,
            name AS 姓名,
            attendance_time AS 考勤时间,
            status AS 状态,
            emotion AS 情绪,
            liveness_check AS 活体检测
        FROM attendance_logs
        {where_sql}
        ORDER BY attendance_time DESC, id DESC
        """,
        params
    ).fetchall()
    conn.close()

    df = pd.DataFrame([dict(row) for row in rows])
    export_path = RESULT_DIR / "attendance_report.xlsx"
    df.to_excel(export_path, index=False)

    return send_file(
        str(export_path),
        as_attachment=True,
        download_name="attendance_report.xlsx"
    )


@app.get("/api/activity/stats")
def activity_stats():
    conn = get_conn()

    rows = conn.execute(
        """
        SELECT
            s.student_id,
            s.name,
            s.class_name,
            COUNT(a.id) AS activity_count
        FROM students s
        LEFT JOIN activity_logs a
        ON s.student_id = a.student_id
        GROUP BY s.student_id, s.name, s.class_name
        ORDER BY activity_count DESC, s.student_id ASC
        """
    ).fetchall()

    conn.close()

    return ok([dict(row) for row in rows])


@app.get("/api/emotion/stats")
def emotion_stats():
    conn = get_conn()

    emotion_rows = conn.execute(
        """
        SELECT emotion, COUNT(*) AS count
        FROM emotion_logs
        GROUP BY emotion
        ORDER BY count DESC
        """
    ).fetchall()

    student_rows = conn.execute(
        """
        SELECT student_id, name, emotion, COUNT(*) AS count
        FROM emotion_logs
        WHERE student_id IS NOT NULL
        GROUP BY student_id, name, emotion
        ORDER BY student_id ASC, count DESC
        """
    ).fetchall()

    conn.close()

    return ok({
        "emotion_distribution": [dict(row) for row in emotion_rows],
        "student_emotion_distribution": [dict(row) for row in student_rows]
    })



@app.get("/api/stats/dashboard")
def stats_dashboard():
    """
    兼容接口文档中的统计看板接口。

    type=activity：返回活动参与次数统计
    type=emotion：返回情绪分布统计
    """
    stat_type = request.args.get("type", "activity").strip().lower()

    conn = get_conn()

    if stat_type == "emotion":
        rows = conn.execute(
            """
            SELECT emotion AS label, COUNT(*) AS value
            FROM emotion_logs
            GROUP BY emotion
            ORDER BY value DESC
            """
        ).fetchall()

        conn.close()

        return ok({
            "labels": [row["label"] for row in rows],
            "series": [row["value"] for row in rows]
        })

    if stat_type == "activity":
        rows = conn.execute(
            """
            SELECT
                s.name AS label,
                COUNT(a.id) AS value
            FROM students s
            LEFT JOIN activity_logs a
            ON s.student_id = a.student_id
            GROUP BY s.student_id, s.name
            HAVING value > 0
            ORDER BY value DESC, s.name ASC
            """
        ).fetchall()

        conn.close()

        return ok({
            "labels": [row["label"] for row in rows],
            "series": [row["value"] for row in rows]
        })

    conn.close()
    return fail("type 参数只支持 activity 或 emotion", 400)


@app.get("/api/activity/logs")
def activity_logs():
    conn = get_conn()

    rows = conn.execute(
        """
        SELECT *
        FROM activity_logs
        ORDER BY recognized_time DESC
        """
    ).fetchall()

    conn.close()
    return ok([dict(row) for row in rows])


@app.get("/api/activity/export")
def export_activity_excel():
    conn = get_conn()

    rows = conn.execute(
        """
        SELECT
            activity_name AS 活动名称,
            student_id AS 学号,
            name AS 姓名,
            recognized_time AS 识别时间,
            emotion AS 情绪类型,
            confidence AS 识别置信度
        FROM activity_logs
        ORDER BY recognized_time DESC
        """
    ).fetchall()

    conn.close()

    data = [dict(row) for row in rows]
    df = pd.DataFrame(data)

    export_path = RESULT_DIR / "activity_export.xlsx"
    df.to_excel(export_path, index=False)

    return send_file(
        str(export_path),
        as_attachment=True,
        download_name="activity_export.xlsx"
    )


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False
    )

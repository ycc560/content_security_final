from pathlib import Path

path = Path("app.py")
text = path.read_text(encoding="utf-8")

# 1. 给合照识别函数新增接口路径 /api/group_photo/analyze
if '@app.post("/api/group_photo/analyze")' not in text:
    text = text.replace(
        '@app.post("/api/group_photo/recognize")',
        '@app.post("/api/group_photo/recognize")\n@app.post("/api/group_photo/analyze")'
    )

# 2. 同时兼容 image 和 photo_file 两种上传字段
text = text.replace(
    'file = request.files.get("image")',
    'file = request.files.get("image") or request.files.get("photo_file")'
)

text = text.replace(
    'return fail("请上传 image 文件")',
    'return fail("请上传 image 或 photo_file 文件")'
)

# 3. 在合照识别返回结果中，增加接口文档约定的字段
old_return = '''    return ok({
        "activity_name": activity_name,
        "image_path": str(upload_path),
        "detected_face_count": len(faces),
        "recognized_student_count": len(recognized_students),
        "recognized_students": recognized_students,
        "face_results": face_results
    })'''

new_return = '''    participant_list = [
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
    })'''

if old_return in text:
    text = text.replace(old_return, new_return)
elif '"participant_list"' in text:
    print("合照识别返回字段之前已经兼容过，不重复修改。")
else:
    print("没有自动找到合照识别 return 代码块，请手动检查 app.py。")

# 4. 新增 /api/stats/dashboard 统计看板接口
dashboard_code = '''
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


'''

if '@app.get("/api/stats/dashboard")' not in text:
    insert_pos = text.find('@app.get("/api/activity/logs")')
    if insert_pos != -1:
        text = text[:insert_pos] + dashboard_code + text[insert_pos:]
    else:
        insert_pos = text.find('if __name__ == "__main__":')
        text = text[:insert_pos] + dashboard_code + text[insert_pos:]

# 5. 让 JSON 直接显示中文，避免 \\u4e2d\\u6027 这种编码
if "app.json.ensure_ascii = False" not in text:
    text = text.replace(
        "app = Flask(__name__)\nCORS(app)",
        "app = Flask(__name__)\napp.json.ensure_ascii = False\nCORS(app)"
    )

path.write_text(text, encoding="utf-8")

print("接口兼容修改完成。")
print("新增接口：POST /api/group_photo/analyze")
print("新增接口：GET  /api/stats/dashboard?type=activity")
print("新增接口：GET  /api/stats/dashboard?type=emotion")
print("合照上传字段已兼容：image 和 photo_file")

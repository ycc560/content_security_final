from db import get_conn

conn = get_conn()
rows = conn.execute("SELECT student_id, name FROM students").fetchall()

count = 0

for row in rows:
    old_name = row["name"]
    new_name = old_name

    # 文件名格式类似：姓名-网络空间安全-男
    if "-" in new_name:
        new_name = new_name.split("-")[0].strip()

    if new_name and new_name != old_name:
        conn.execute(
            "UPDATE students SET name = ? WHERE student_id = ?",
            (new_name, row["student_id"])
        )
        count += 1
        print(f"{old_name} -> {new_name}")

conn.commit()
conn.close()

print(f"姓名清理完成，共修改 {count} 条记录")

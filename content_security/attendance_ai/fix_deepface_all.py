import importlib.util
from pathlib import Path

spec = importlib.util.find_spec("deepface")

if spec is None:
    print("没有找到 deepface，请确认当前环境是 attendance_ai")
    raise SystemExit

deepface_dir = Path(spec.origin).resolve().parent

print("DeepFace 路径：")
print(deepface_dir)

count_files = 0
count_replace = 0

for py_file in deepface_dir.rglob("*.py"):
    text = py_file.read_text(encoding="utf-8")

    if "tensorflow.keras" in text:
        n = text.count("tensorflow.keras")
        text = text.replace("tensorflow.keras", "keras")
        py_file.write_text(text, encoding="utf-8")

        count_files += 1
        count_replace += n

        print(f"已修改：{py_file}，替换 {n} 处")

print("========== 修复完成 ==========")
print(f"修改文件数：{count_files}")
print(f"替换总次数：{count_replace}")

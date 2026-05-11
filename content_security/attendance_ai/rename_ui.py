from pathlib import Path
import re

path = Path("app.py")
text = path.read_text(encoding="utf-8")

text = re.sub(
    r"成员丙[：:]\s*合照识别与情绪分析后端",
    "合照识别与情绪分析",
    text
)

text = re.sub(
    r"成员丙[：:]\s*合照识别与情绪分析",
    "合照识别与情绪分析",
    text
)

text = text.replace(
    "功能：上传班级合照，后端检测多人脸，匹配人脸库学生信息，并同步分析情绪。",
    "功能：上传班级合照，检测多人脸，匹配人脸库学生信息，并同步分析情绪。"
)

path.write_text(text, encoding="utf-8")

print("界面标题已修改为：合照识别与情绪分析")

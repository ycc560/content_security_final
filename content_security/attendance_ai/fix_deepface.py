import pathlib
import deepface

deepface_dir = pathlib.Path(deepface.__file__).resolve().parent
target_file = deepface_dir / "modules" / "preprocessing.py"

print("准备修改文件：")
print(target_file)

text = target_file.read_text(encoding="utf-8")

old = "from tensorflow.keras.preprocessing import image"
new = "from keras.preprocessing import image"

if old in text:
    text = text.replace(old, new)
    target_file.write_text(text, encoding="utf-8")
    print("修改成功：tensorflow.keras.preprocessing -> keras.preprocessing")
elif new in text:
    print("之前已经修改过了，不需要重复修改")
else:
    print("没有找到目标代码，请把 preprocessing.py 第 16 行附近截图发我")

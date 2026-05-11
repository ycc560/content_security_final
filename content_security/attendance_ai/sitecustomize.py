import sys

try:
    import tensorflow as tf

    # 让 DeepFace 能正常找到 tensorflow.keras
    sys.modules.setdefault("tensorflow.keras", tf.keras)

    # 补充 DeepFace 可能会用到的 keras 子模块
    keras_submodules = [
        "preprocessing",
        "preprocessing.image",
        "models",
        "layers",
        "backend",
        "utils",
        "optimizers",
        "applications",
        "regularizers",
        "constraints",
        "initializers",
    ]

    for sub in keras_submodules:
        try:
            obj = tf.keras
            for part in sub.split("."):
                obj = getattr(obj, part)
            sys.modules.setdefault("tensorflow.keras." + sub, obj)
        except Exception:
            pass

except Exception:
    pass

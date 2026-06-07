"""Image classifier (ONNX Runtime, lazy-loaded).

Model + labels are bundled artifacts produced by export_model.py.
No torch/torchvision at runtime; preprocessing replicates the torchvision
MobileNet_V3_Small_Weights.IMAGENET1K_V1 transform.
"""
import os

_MODEL_DIR = os.path.dirname(os.path.abspath(__file__))
_ONNX_PATH = os.path.join(_MODEL_DIR, "mobilenet_v3_small.onnx")
_LABELS_PATH = os.path.join(_MODEL_DIR, "imagenet_classes.txt")

# torchvision IMAGENET1K_V1 transform params
_RESIZE = 256
_CROP = 224
_MEAN = (0.485, 0.456, 0.406)
_STD = (0.229, 0.224, 0.225)

_session = None
_labels = None


def _preprocess(img):
    import numpy as np
    from PIL import Image

    # Resize shorter side to 256 (bilinear, antialiased), keep aspect ratio.
    w, h = img.size
    if w < h:
        new_w, new_h = _RESIZE, round(_RESIZE * h / w)
    else:
        new_w, new_h = round(_RESIZE * w / h), _RESIZE
    img = img.resize((new_w, new_h), Image.BILINEAR)

    # Center crop 224x224.
    left = (new_w - _CROP) // 2
    top = (new_h - _CROP) // 2
    img = img.crop((left, top, left + _CROP, top + _CROP))

    arr = np.asarray(img, dtype=np.float32) / 255.0          # HWC, [0,1]
    arr = (arr - np.array(_MEAN, dtype=np.float32)) / np.array(_STD, dtype=np.float32)
    arr = arr.transpose(2, 0, 1)[np.newaxis, :]              # 1xCxHxW
    return np.ascontiguousarray(arr, dtype=np.float32)


def classify(img) -> list[dict]:
    global _session, _labels
    import numpy as np
    import onnxruntime as ort

    if _session is None:
        _session = ort.InferenceSession(_ONNX_PATH, providers=["CPUExecutionProvider"])
        with open(_LABELS_PATH) as f:
            _labels = [line.strip() for line in f if line.strip()]

    tensor = _preprocess(img)
    input_name = _session.get_inputs()[0].name
    logits = _session.run(None, {input_name: tensor})[0][0]

    # softmax
    exp = np.exp(logits - np.max(logits))
    probs = exp / exp.sum()

    top_k = 5
    top_indices = np.argsort(probs)[::-1][:top_k]

    return [
        {"name": _labels[idx], "score": round(float(probs[idx]), 6)}
        for idx in top_indices
    ]

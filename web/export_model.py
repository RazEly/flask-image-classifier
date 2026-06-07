"""One-time build step: export MobileNetV3-small to ONNX + dump ImageNet labels.

Run once to regenerate the bundled artifacts (mobilenet_v3_small.onnx,
imagenet_classes.txt). The web app itself does NOT need torch/torchvision;
it runs the exported .onnx with onnxruntime.

    uv run --with torch --with torchvision --with onnx \
        --index https://download.pytorch.org/whl/cpu export_model.py
"""

import torch
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

OUT_ONNX = "mobilenet_v3_small.onnx"
OUT_LABELS = "imagenet_classes.txt"

weights = MobileNet_V3_Small_Weights.DEFAULT
model = mobilenet_v3_small(weights=weights)
model.eval()

dummy = torch.randn(1, 3, 224, 224)
torch.onnx.export(
    model,
    dummy,
    OUT_ONNX,
    input_names=["input"],
    output_names=["logits"],
    dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
    opset_version=17,
)

with open(OUT_LABELS, "w") as f:
    f.write("\n".join(weights.meta["categories"]))

print(f"wrote {OUT_ONNX} and {OUT_LABELS} ({len(weights.meta['categories'])} labels)")

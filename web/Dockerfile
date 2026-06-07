FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bundle the pre-exported model + labels (built once by export_model.py)
COPY mobilenet_v3_small.onnx mobilenet_v3_small.onnx.data imagenet_classes.txt ./

COPY static ./static
COPY classifier.py app.py ./

EXPOSE 5000

CMD ["gunicorn", "-w", "1", "-b", "0.0.0.0:5000", "--timeout", "120", "app:app"]

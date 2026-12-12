from pathlib import Path
import json
import io
import time

from flask import Flask, request, jsonify, render_template
from PIL import Image
import numpy as np



BASE = Path(__file__).resolve().parent
MODEL_PATH = BASE / "model.keras"
LABELS_PATH = BASE / "labels.json"
UPLOADS = BASE / "uploads"
UPLOADS.mkdir(exist_ok=True)

app = Flask(__name__)
model = None
labels = []


def load_model_once():
    global model, labels
    if model is None and MODEL_PATH.exists() and LABELS_PATH.exists():
        import tensorflow as tf
        model = tf.keras.models.load_model(MODEL_PATH)
        labels = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
        print(f"Loaded model with {len(labels)} classes")
    return model is not None



def predict_image(image_bytes):
    if not load_model_once():
        return {"status": "unknown", "plant": "Unknown", "disease": "Model not trained yet", "confidence": 0.0,
                "message": "Train the model first using train.py and place model.keras and labels.json in this folder."}
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((224, 224))
    arr = np.asarray(img, dtype=np.float32)
    preds = model.predict(np.expand_dims(arr, axis=0), verbose=0)[0]
    idx = int(np.argmax(preds))
    confidence = float(preds[idx])
    class_name = labels[idx]
    # class folder names convention: Plant___Disease, Plant___healthy or Plant_healthy
    if "___" in class_name:
        plant, disease = class_name.split("___", 1)
    elif "_healthy" in class_name.lower():
        plant, disease = class_name.rsplit("_", 1)[0], "Healthy"
    else:
        plant, disease = "Unknown plant", class_name
    if confidence < 0.70:
        status = "unknown"
        disease_display = "Uncertain / retake image"
    elif "healthy" in disease.lower():
        status = "healthy"
        disease_display = "Healthy"
    else:
        status = "disease"
        disease_display = disease.replace("_", " ")
    return {"status": status, "plant": plant.replace("_", " "), "disease": disease_display,
            "confidence": round(confidence * 100, 2), "class_name": class_name}



@app.route("/")
def dashboard():
    return render_template("index.html")



@app.route("/predict", methods=["POST"])
def predict_route():
    if not request.data:
        return jsonify({"status": "unknown", "error": "No image bytes received"}), 400
    try:
        # Validate image payload before inference
        Image.open(io.BytesIO(request.data)).verify()
        result = predict_image(request.data)
        # Store latest image and result for dashboard
        stamp = str(int(time.time()))
        image_path = UPLOADS / f"leaf_{stamp}.jpg"
        image_path.write_bytes(request.data)
        result["image"] = f"/uploads/{image_path.name}"
        result["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
        (BASE / "latest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return jsonify(result)
    except Exception as e:
        return jsonify({"status": "unknown", "error": f"Image processing error: {e}"}), 400



@app.route("/latest")
def latest():
    p = BASE / "latest.json"
    if p.exists():
        return jsonify(json.loads(p.read_text(encoding="utf-8")))
    return jsonify({"status": "unknown", "message": "No detection yet"})



@app.route("/uploads/<filename>")
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(UPLOADS, filename)



if __name__ == "__main__":
    print("Leaf disease AI server starting. Use your laptop IPv4 address in the ESP32 sketch.")
    print("Open dashboard at http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)

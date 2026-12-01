from flask import Flask, jsonify
import time
import random
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)

metrics = PrometheusMetrics(app)

metrics.info('app_info', 'Flask API Application Info', version='1.0.0')

@app.route("/")
def index():
    return jsonify({"message": "API Monitoring is Active!"}), 200

@app.route("/api/v1/orders", methods=["POST"])
def create_order():
    time.sleep(random.uniform(0.1, 0.4))
    
    # Lỗi 500 ngẫu nhiên xác suất 5% để test Error Rate panel
    if random.random() < 0.05:
        return jsonify({"error": "Internal Server Error"}), 500
        
    return jsonify({"order_id": random.randint(1000, 9999), "status": "created"}), 201

@app.route("/healthz")
def healthz():
    return jsonify({"status": "ok"}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
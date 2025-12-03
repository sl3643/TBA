# server.py
from flask import Flask, request, jsonify
from flask_cors import CORS

# 从你的算法文件里导入函数
from simulate import (
    simulate_experiment1_wtp,
    simulate_experiment2_usability,
)

app = Flask(__name__)
# 允许从本地打开的 HTML（file://） 或 http://127.0.0.1 来访问
CORS(app)


@app.route("/")
def health():
    return "TBA experiment API is running"


@app.route("/api/experiment1", methods=["POST"])
def api_experiment1():
    """
    调用 Experiment 1（WTP）的模拟函数。
    可以在请求 JSON 里传 {"n": 40} 来控制样本数，默认 30。
    """
    data = request.get_json(silent=True) or {}
    n = int(data.get("n", 30))

    summary = simulate_experiment1_wtp(n=n)
    # summary 形如 {"n":..., "yes":..., "no":..., "yes_rate":...}
    return jsonify(summary)


@app.route("/api/experiment2", methods=["POST"])
def api_experiment2():
    """
    调用 Experiment 2（Usability）的模拟函数。
    同样支持 {"n": 25} 控制样本数。
    """
    data = request.get_json(silent=True) or {}
    n = int(data.get("n", 25))

    summary = simulate_experiment2_usability(n=n)
    # {"n":..., "understanding_rate":..., "next_steps_rate":..., "avg_confidence":...}
    return jsonify(summary)


if __name__ == "__main__":
    # debug=True 方便你看 log；提交作业时可以关掉
    app.run(host="127.0.0.1", port=5000, debug=True)

import os
import re
import csv
from datetime import datetime

from flask import Flask, request, jsonify
import pdfplumber
from PIL import Image
import pytesseract
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# 日志文件
WTP_LOG = "wtp_log.csv"
EVENT_LOG = "event_log.csv"

# 上传目录
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER


def append_csv(path, row):
    file_exists = os.path.isfile(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=row.keys())
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


@app.route("/health", methods=["GET"])
def health():
    return "ok"


@app.route("/api/decoded_bill", methods=["GET"])
def get_decoded_bill():
    # 固定样例，用于前端 demo
    data = {
        "provider": "NYC Imaging Center",
        "service_date": "2025-05-12",
        "procedure": "MRI Brain (CPT 70551)",
        "billed_amount": 1400,
        "allowed_amount": 900,
        "insurer_paid": 620,
        "printed_owe": 780,
        "should_owe": 180,
        "estimated_overcharge": 600,
        "issues": [
            "Potential duplicate facility fee for the same date of service.",
            "\"Out-of-network\" label appears inconsistent with typical directory data.",
            "Billed amount is roughly 2x the usual range for this MRI in this ZIP code."
        ]
    }
    return jsonify(data)


@app.route("/api/action_plan", methods=["GET"])
def get_action_plan():
    data = {
        "phone_script": (
            "Hi, I received a bill for an MRI on May 12, 2025. "
            "The bill says I owe $780, but based on my understanding of my plan, "
            "I believe I should owe about $180. "
            "Can you help me review the allowed amount and coinsurance "
            "for CPT 70551 at NYC Imaging Center?"
        ),
        "email_template": (
            "Subject: Request to review MRI bill for possible overcharge\n\n"
            "Hello,\n\n"
            "I am writing about a bill for an MRI on May 12, 2025 at NYC Imaging Center. "
            "The bill lists $780 as my responsibility, but based on my plan's typical "
            "coinsurance, I believe the correct amount should be closer to $180. "
            "Could you please review the allowed amount and my cost share for CPT 70551 "
            "and let me know if an adjustment is possible?\n\n"
            "Thank you."
        ),
        "checklist": [
            "Download your Explanation of Benefits (EOB) for this service.",
            "Request an itemized bill from the provider.",
            "Write down the date, time, and name of anyone you speak with.",
            "Save any emails or letters you send or receive."
        ]
    }
    return jsonify(data)


@app.route("/api/wtp", methods=["POST"])
def post_wtp():
    payload = request.get_json(force=True)
    choice = payload.get("choice")
    reason = payload.get("reason", "")
    user_id = payload.get("user_id", "")
    ts = datetime.utcnow().isoformat()

    row = {
        "timestamp": ts,
        "choice": choice,
        "reason": reason,
        "user_id": user_id
    }
    append_csv(WTP_LOG, row)
    return jsonify({"status": "ok"})


@app.route("/api/session_event", methods=["POST"])
def post_event():
    payload = request.get_json(force=True)
    event_type = payload.get("event_type", "")
    user_id = payload.get("user_id", "")
    extra = payload.get("extra", {})
    ts = datetime.utcnow().isoformat()

    row = {
        "timestamp": ts,
        "event_type": event_type,
        "user_id": user_id,
        "extra": str(extra)
    }
    append_csv(EVENT_LOG, row)
    return jsonify({"status": "ok"})


def extract_text_from_file(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()

    # 文本 PDF：用 pdfplumber 抽文字
    if ext in [".pdf"]:
        text_parts = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                t = page.extract_text() or ""
                text_parts.append(t)
        return "\n".join(text_parts)

    # 图片：用 pytesseract 做 OCR
    if ext in [".png", ".jpg", ".jpeg", ".tiff", ".bmp"]:
        img = Image.open(path)
        text = pytesseract.image_to_string(img)
        return text

    # 其他类型暂时返回空
    return ""


def parse_bill_text(text: str) -> dict:
    """
    非常粗糙的规则解析：从纯文本里尽量抓出几个关键字段。
    不追求准确，先让功能全。
    """

    # provider：找第一行有 "Center" / "Clinic" / "Hospital" 的
    provider = ""
    for line in text.splitlines():
        if any(key in line for key in ["Center", "Clinic", "Hospital", "Medical"]):
            provider = line.strip()
            break

    # date：找类似 05/12/2025 或 2025-05-12 的
    date_pattern = r"(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})"
    date_match = re.search(date_pattern, text)
    service_date = date_match.group(1) if date_match else ""

    # CPT：找类似 CPT 70551
    cpt_pattern = r"(CPT\s*\d{4,5})"
    cpt_match = re.search(cpt_pattern, text, re.IGNORECASE)
    procedure = cpt_match.group(1) if cpt_match else ""

    # 金额：找所有 $xxx.xx
    amount_pattern = r"\$?\s?(\d{2,5}\.\d{2})"
    amounts = re.findall(amount_pattern, text)
    amounts = [float(a) for a in amounts]

    billed_amount = max(amounts) if amounts else 0.0

    # 非常粗暴假设：allowed_amount 大概是 billed 的 65%
    if billed_amount > 0:
        allowed_amount = round(billed_amount * 0.65, 2)
    else:
        allowed_amount = 0.0

    # 假设 printed_owe 是第二大的金额，没有就用 billed
    printed_owe = billed_amount
    if len(amounts) >= 2:
        sorted_amounts = sorted(amounts, reverse=True)
        printed_owe = sorted_amounts[1]

    # 假设 insurer_paid = allowed_amount - 20% coinsurance
    coinsurance_rate = 0.2
    insurer_paid = max(0.0, allowed_amount * (1 - coinsurance_rate))
    should_owe = round(allowed_amount * coinsurance_rate, 2)

    estimated_overcharge = max(0.0, printed_owe - should_owe)

    issues = []
    if billed_amount > allowed_amount * 1.5:
        issues.append("Billed amount appears significantly higher than a typical allowed amount.")
    if estimated_overcharge > 0:
        issues.append("Patient responsibility looks higher than expected for a typical coinsurance rate.")

    result = {
        "provider": provider or "Unknown provider",
        "service_date": service_date or "Unknown date",
        "procedure": procedure or "Unknown procedure",
        "billed_amount": billed_amount,
        "allowed_amount": allowed_amount,
        "insurer_paid": round(insurer_paid, 2),
        "printed_owe": printed_owe,
        "should_owe": should_owe,
        "estimated_overcharge": round(estimated_overcharge, 2),
        "issues": issues,
        "raw_text": text
    }
    return result


@app.route("/api/upload_bill", methods=["POST"])
def upload_bill():
    """
    接收 PDF 或图片，做 OCR/文本抽取 + 粗糙解析，返回 decoded 结果。
    """
    if "file" not in request.files:
        return jsonify({"error": "no file field"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "empty filename"}), 400

    filename = file.filename
    save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(save_path)

    text = extract_text_from_file(save_path)
    if not text.strip():
        return jsonify({"error": "could not extract text from file"}), 400

    decoded = parse_bill_text(text)
    return jsonify(decoded)


if __name__ == "__main__":
    app.run(debug=True)
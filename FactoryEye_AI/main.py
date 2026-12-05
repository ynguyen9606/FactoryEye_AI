"""FactoryEye AI - Tệp khởi chạy hợp nhất (Web Flask + Bảo mật + SQLite + Giám sát + REST API Mobile)."""

import base64
import csv
import hashlib
import hmac
import io
import json
import os
import secrets
import shutil
import sqlite3
import struct
import threading
import time
import uuid
from datetime import datetime, timedelta
from functools import wraps

import psutil
from flask import (
    Flask,
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

# ==============================================================================
# 1. CẤU HÌNH ĐƯỜNG DẪN & BÍ MẬT (ĐÃ TÁCH BIẾN MÔI TRƯỜNG - AN TOÀN KHI NỘP BÀI)
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "fruitqc.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
RESULT_DIR = os.path.join(BASE_DIR, "static", "results")
VIDEO_UPLOAD_DIR = os.path.join(UPLOAD_DIR, "videos")
VIDEO_RESULT_DIR = os.path.join(RESULT_DIR, "videos")
MODELS_DIR = os.path.join(BASE_DIR, "models")
DETECTOR_PATH = os.path.join(MODELS_DIR, "nhan_dien.pt")
# [CHE KHI CHỤP HỒ SƠ] Biến môi trường nhạy cảm (không hardcode mật khẩu/key trong code)
CLASSIFIER_OVERRIDE = os.environ.get("FACTORYEYE_MOBILENET_PATH")
CLASSIFIER_PATH = CLASSIFIER_OVERRIDE or os.path.join(MODELS_DIR, "tuoi_hong.pt")
SECRET_FILE = os.path.join(BASE_DIR, ".secret_key")  # [CHE KHI NỘP] Không đưa .secret_key lên GitHub
VIDEO_EXTENSIONS = {"mp4", "mov", "avi", "mkv"}

for _folder in (UPLOAD_DIR, RESULT_DIR, VIDEO_UPLOAD_DIR, VIDEO_RESULT_DIR):
    os.makedirs(_folder, exist_ok=True)

ROLES = ("sysadmin", "company_admin", "qc_staff", "supervisor")
ROLE_LABELS = {
    "sysadmin": "Quản trị hệ thống",
    "company_admin": "Quản lý doanh nghiệp",
    "qc_staff": "Nhân viên kiểm soát chất lượng",
    "supervisor": "Người giám sát",
}
DEFAULT_SETTINGS = {
    "company_name": "FactoryEye Demo",
    "alert_defect_threshold": "20",
    "retention_days": "90",
    "camera_roi": "0,0,1,1",
    "line_axis": "auto",
    "line_position": "50",
}
MAX_LOGIN_ATTEMPTS = 5
CAPTCHA_THRESHOLD = 3
LOCKOUT_MINUTES = 5

TRANSLATIONS = {
    "overview": ("Tổng quan", "Overview"),
    "reports": ("Báo cáo", "Reports"),
    "alerts": ("Cảnh báo", "Alerts"),
    "profile": ("Hồ sơ", "Profile"),
    "system_overview": ("Tổng quan hệ thống", "System Overview"),
    "system_active": ("Hệ thống hoạt động", "System Online"),
    "total_products": ("Tổng số sản phẩm", "Total Products"),
    "sessions_count": ("phiên kiểm tra", "sessions"),
    "passed_quality": ("Đạt chất lượng", "Passed Quality"),
    "fresh_products": ("Sản phẩm tươi", "Fresh products"),
    "failed_quality": ("Không đạt", "Defective"),
    "unknown_label": ("Chưa rõ", "Unknown"),
    "last_check": ("Lần kiểm tra gần nhất", "Last Inspection"),
    "sqlite_real": ("Dữ liệu thực tế SQLite", "Live SQLite Data"),
    "workflow": ("Quy trình kiểm tra", "Inspection Workflow"),
    "step_1": ("Bật camera hoặc tải video", "Start camera or upload video"),
    "step_2": ("Phân tích bằng AI (YOLO + MobileNet)", "AI Analysis (YOLO + MobileNet)"),
    "step_3": ("Trả kết quả & lưu báo cáo", "Return results & save report"),
    "start_new_check": ("Bắt đầu kiểm tra mới", "Start New Inspection"),
    "live_monitor": ("Giám sát & kiểm tra trực tiếp", "Live Monitoring & Inspection"),
    "quality_stats": ("Thống kê chất lượng", "Quality Statistics"),
    "by_fruit": ("Theo loại sản phẩm", "By Fruit Type"),
    "recent_history": ("Lịch sử kiểm tra gần đây", "Recent Inspections"),
    "view_all": ("Xem tất cả", "View all"),
    "trend_chart": ("Biểu đồ xu hướng chất lượng", "Quality Trend Chart"),
    "reports_title": ("Báo cáo & Thống kê", "Reports & Analytics"),
    "export_csv": ("Xuất CSV", "Export CSV"),
    "export_excel": ("Xuất Excel", "Export Excel"),
    "export_json": ("Xuất JSON", "Export JSON"),
    "print_pdf": ("In / Lưu PDF", "Print / Save PDF"),
    "filter_all": ("Tất cả", "All"),
    "filter_day": ("Hôm nay", "Today"),
    "filter_week": ("7 ngày qua", "Last 7 days"),
    "filter_month": ("30 ngày qua", "Last 30 days"),
    "alerts_title": ("Cảnh báo & Thông báo", "Alerts & Notifications"),
    "mark_all_read": ("Đánh dấu đã đọc tất cả", "Mark all as read"),
    "mark_read": ("Đã đọc", "Mark read"),
    "profile_title": ("Hồ sơ tài khoản", "Account Profile"),
    "personal_info": ("Thông tin cá nhân", "Personal Information"),
    "created_at": ("Ngày tạo", "Created at"),
    "checks_done": ("Lượt kiểm tra đã thực hiện", "Inspections completed"),
    "pw_status": ("Trạng thái mật khẩu", "Password status"),
    "change_pw": ("Đổi mật khẩu", "Change Password"),
    "save_pw": ("Lưu mật khẩu mới", "Save New Password"),
    "login_title": ("Đăng nhập hệ thống", "System Sign In"),
    "company_code": ("Mã doanh nghiệp", "Company Code"),
    "username": ("Tên đăng nhập", "Username"),
    "password": ("Mật khẩu", "Password"),
    "forgot_pw": ("Quên mật khẩu?", "Forgot password?"),
    "sign_in": ("Đăng nhập", "Sign In"),
}


def translate(key, lang="vi"):
    pair = TRANSLATIONS.get(key)
    return (pair[1] if lang == "en" else pair[0]) if pair else key


# ==============================================================================
# 2. CƠ SỞ DỮ LIỆU SQLITE (ĐA DOANH NGHIỆP, RBAC, PHIÊN, BÁO CÁO, CẢNH BÁO)
# ==============================================================================
def get_db_connection():
    conn = sqlite3.connect(DB_FILE, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _has_column(conn, table, column):
    return any(c["name"] == column for c in conn.execute(f"PRAGMA table_info({table})").fetchall())


def init_database():
    with get_db_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS companies (
                code TEXT PRIMARY KEY, name TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY, company_code TEXT NOT NULL DEFAULT 'default',
                password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'supervisor',
                active INTEGER NOT NULL DEFAULT 1, must_change_password INTEGER NOT NULL DEFAULT 0,
                mfa_enabled INTEGER NOT NULL DEFAULT 0, mfa_secret TEXT,
                recovery_hashes_json TEXT, last_totp_step INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        for col, ddl in (
            ("company_code", "TEXT NOT NULL DEFAULT 'default'"),
            ("active", "INTEGER NOT NULL DEFAULT 1"),
            ("mfa_enabled", "INTEGER NOT NULL DEFAULT 0"),
            ("mfa_secret", "TEXT"),
            ("recovery_hashes_json", "TEXT"),
            ("last_totp_step", "INTEGER"),
        ):
            if not _has_column(conn, "users", col):
                conn.execute(f"ALTER TABLE users ADD COLUMN {col} {ddl}")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_sessions (
                session_id TEXT PRIMARY KEY, username TEXT NOT NULL, company_code TEXT NOT NULL,
                device_name TEXT, ip_address TEXT, created_at TEXT NOT NULL,
                last_seen TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS mobile_tokens (
                token_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, token_type TEXT NOT NULL,
                username TEXT NOT NULL, company_code TEXT NOT NULL, expires_at TEXT NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS inspection_history (
                record_id TEXT PRIMARY KEY, company_code TEXT NOT NULL DEFAULT 'default',
                sort_order INTEGER NOT NULL, record_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_inspection_sort ON inspection_history(company_code, sort_order)")
        conn.execute("CREATE TABLE IF NOT EXISTS login_attempts (ip_address TEXT PRIMARY KEY, failures INTEGER NOT NULL DEFAULT 0, locked_until TEXT)")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
                company_code TEXT NOT NULL DEFAULT 'default', event TEXT NOT NULL,
                username TEXT, ip_address TEXT, detail TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, company_code TEXT NOT NULL DEFAULT 'default',
                level TEXT NOT NULL DEFAULT 'warning', title TEXT NOT NULL, message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
            )
        """)
        conn.execute("CREATE TABLE IF NOT EXISTS settings (company_code TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY (company_code, key))")
        conn.execute("INSERT OR IGNORE INTO companies(code, name, active) VALUES ('default', 'FactoryEye Demo', 1)")
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            # [CHE KHI NỘP] Mật khẩu khởi tạo demo, bắt buộc đổi ngay khi đăng nhập lần đầu
            conn.execute(
                "INSERT INTO users(username, company_code, password_hash, role, must_change_password) VALUES ('admin', 'default', ?, 'sysadmin', 1)",
                (generate_password_hash(os.environ.get("FACTORYEYE_INIT_PW", "admin123")),),
            )


def get_user(username, company_code=None):
    if not username:
        return None
    with get_db_connection() as conn:
        if company_code:
            return conn.execute("SELECT * FROM users WHERE username = ? AND company_code = ?", (username, company_code)).fetchone()
        return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def get_company(code):
    if not code:
        return None
    with get_db_connection() as conn:
        return conn.execute("SELECT * FROM companies WHERE code = ?", (code,)).fetchone()


def get_settings(company_code):
    data = dict(DEFAULT_SETTINGS)
    with get_db_connection() as conn:
        for r in conn.execute("SELECT key, value FROM settings WHERE company_code = ?", (company_code,)).fetchall():
            data[r["key"]] = r["value"]
        comp = conn.execute("SELECT name FROM companies WHERE code = ?", (company_code,)).fetchone()
        if comp:
            data["company_name"] = comp["name"]
    return data


def save_setting(company_code, key, value):
    with get_db_connection() as conn:
        conn.execute("INSERT OR REPLACE INTO settings(company_code, key, value) VALUES (?, ?, ?)", (company_code, key, str(value)))


def log_audit(event, username="-", company_code="default", ip_address="-", detail=""):
    with get_db_connection() as conn:
        conn.execute(
            "INSERT INTO audit_logs(timestamp, company_code, event, username, ip_address, detail) VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.now().strftime("%d/%m/%Y %H:%M:%S"), company_code or "default", event, username or "-", ip_address or "-", str(detail)[:300]),
        )


def create_alert(company_code, level, title, message):
    now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    with get_db_connection() as conn:
        last = conn.execute("SELECT created_at FROM alerts WHERE company_code = ? AND title = ? ORDER BY id DESC LIMIT 1", (company_code, title)).fetchone()
        if last:
            try:
                if (datetime.now() - datetime.strptime(last["created_at"], "%d/%m/%Y %H:%M:%S")).total_seconds() < 300:
                    return
            except ValueError:
                pass
        conn.execute("INSERT INTO alerts(company_code, level, title, message, is_read, created_at) VALUES (?, ?, ?, ?, 0, ?)", (company_code, level, title, message, now))


def load_history(company_code="default"):
    with get_db_connection() as conn:
        rows = conn.execute("SELECT record_json, company_code FROM inspection_history WHERE company_code = ? ORDER BY sort_order ASC, created_at DESC", (company_code,)).fetchall()
    out = []
    for row in rows:
        try:
            item = json.loads(row["record_json"])
            item.setdefault("company_code", row["company_code"])
            out.append(item)
        except json.JSONDecodeError:
            continue
    return out


def prepend_history(record, company_code="default"):
    record_id = str(record.get("id") or uuid.uuid4().hex[:10])
    record["id"] = record_id
    record["company_code"] = company_code
    with get_db_connection() as conn:
        conn.execute("UPDATE inspection_history SET sort_order = sort_order + 1 WHERE company_code = ?", (company_code,))
        conn.execute("INSERT INTO inspection_history(record_id, company_code, sort_order, record_json) VALUES (?, ?, 0, ?)", (record_id, company_code, json.dumps(record, ensure_ascii=False)))


def save_history(rows, company_code="default"):
    with get_db_connection() as conn:
        conn.execute("DELETE FROM inspection_history WHERE company_code = ?", (company_code,))
        for index, item in enumerate(rows):
            record_id = str(item.get("id") or uuid.uuid4().hex[:10])
            item["id"] = record_id
            item["company_code"] = company_code
            conn.execute("INSERT INTO inspection_history(record_id, company_code, sort_order, record_json) VALUES (?, ?, ?, ?)", (record_id, company_code, index, json.dumps(item, ensure_ascii=False)))


def compute_stats(history):
    sessions_count = len(history)
    total_products = total_good = total_bad = total_unknown = 0
    by_fruit = {}
    last_time = history[0].get("time") if history else "—"
    for item in history:
        good, bad, unknown, cnt = int(item.get("good") or 0), int(item.get("bad") or 0), int(item.get("unknown") or 0), int(item.get("count") or 0)
        if item.get("type") == "camera" and good == 0 and bad == 0 and unknown == 0 and cnt > 0:
            good, bad = (cnt, 0) if item.get("status") == "Đạt" else (0, cnt)
        total_good += good
        total_bad += bad
        total_unknown += unknown
        total_products += max(cnt, good + bad + unknown)
        for det in item.get("detections") or []:
            label = str(det.get("label") or "").strip()
            d_cnt = int(det.get("count") or 1)
            fn = label.split()[0] if label else "Khác"
            if fn == "Dâu":
                fn = "Dâu tây"
            elif fn not in ("Táo", "Chuối", "Xoài", "Cam"):
                fn = "Khác"
            by_fruit[fn] = by_fruit.get(fn, 0) + d_cnt
    return {
        "sessions_count": sessions_count,
        "total_products": total_products,
        "total_good": total_good,
        "total_bad": total_bad,
        "total_unknown": total_unknown,
        "good_rate": round((total_good / total_products) * 100, 1) if total_products else 0.0,
        "bad_rate": round((total_bad / total_products) * 100, 1) if total_products else 0.0,
        "last_time": last_time,
        "by_fruit": by_fruit,
    }


# ==============================================================================
# 3. BẢO MẬT: SECRET KEY, TOTP 2FA, RATE-LIMIT, QUẢN LÝ PHIÊN, GIÁM SÁT PHẦN CỨNG
# ==============================================================================
def load_or_create_secret_key():
    # [CHE KHI CHỤP HỒ SƠ] Lấy khóa phiên từ biến môi trường SECRET_KEY
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    if os.path.isfile(SECRET_FILE):
        with open(SECRET_FILE, "r", encoding="ascii") as f:
            key = f.read().strip()
            if len(key) >= 32:
                return key
    key = secrets.token_hex(32)
    with open(SECRET_FILE, "w", encoding="ascii") as f:
        f.write(key)
    return key


def valid_password(pw):
    return len(pw) >= 8 and any(c.isalpha() for c in pw) and any(c.isdigit() for c in pw)


def generate_totp_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_code(secret_b32, for_time=None, step=30):
    if not secret_b32:
        return ""
    padded = secret_b32.upper() + "=" * (-len(secret_b32) % 8)
    key = base64.b32decode(padded, casefold=True)
    counter = int((for_time if for_time is not None else time.time()) // step)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{code:06d}"


def verify_totp(secret_b32, code, window=1, last_step=None):
    cleaned = "".join(ch for ch in str(code or "") if ch.isdigit())
    if len(cleaned) != 6 or not secret_b32:
        return False
    now_step = int(time.time() // 30)
    for offset in range(-window, window + 1):
        step = now_step + offset
        if last_step is not None and step <= int(last_step):
            continue
        if hmac.compare_digest(totp_code(secret_b32, step * 30), cleaned):
            return step
    return False


def generate_recovery_codes(count=6):
    plain = [f"{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}" for _ in range(count)]
    return plain, json.dumps([generate_password_hash(c) for c in plain])


def consume_recovery_code(username, code):
    cleaned = str(code or "").strip().upper()
    if not cleaned:
        return False
    with get_db_connection() as conn:
        row = conn.execute("SELECT recovery_hashes_json FROM users WHERE username = ?", (username,)).fetchone()
        if not row or not row["recovery_hashes_json"]:
            return False
        hashes = json.loads(row["recovery_hashes_json"])
        for idx, h in enumerate(hashes):
            if check_password_hash(h, cleaned):
                hashes.pop(idx)
                conn.execute("UPDATE users SET recovery_hashes_json = ? WHERE username = ?", (json.dumps(hashes), username))
                return True
    return False


def get_login_state(ip):
    with get_db_connection() as conn:
        row = conn.execute("SELECT failures, locked_until FROM login_attempts WHERE ip_address = ?", (ip,)).fetchone()
        if not row:
            return 0, 0
        failures = int(row["failures"] or 0)
        if row["locked_until"]:
            until = datetime.fromisoformat(row["locked_until"])
            if datetime.now() < until:
                return failures, int((until - datetime.now()).total_seconds()) + 1
            conn.execute("DELETE FROM login_attempts WHERE ip_address = ?", (ip,))
            return 0, 0
        return failures, 0


def record_login_failure(ip):
    with get_db_connection() as conn:
        row = conn.execute("SELECT failures FROM login_attempts WHERE ip_address = ?", (ip,)).fetchone()
        failures = (row["failures"] if row else 0) + 1
        locked_until = (datetime.now() + timedelta(minutes=LOCKOUT_MINUTES)).isoformat() if failures >= MAX_LOGIN_ATTEMPTS else None
        conn.execute("INSERT OR REPLACE INTO login_attempts(ip_address, failures, locked_until) VALUES (?, ?, ?)", (ip, failures, locked_until))
        return failures


def clear_login_failures(ip):
    with get_db_connection() as conn:
        conn.execute("DELETE FROM login_attempts WHERE ip_address = ?", (ip,))


def register_session(username, company_code, device_name, ip_address):
    sid = secrets.token_urlsafe(24)
    now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    with get_db_connection() as conn:
        known = conn.execute("SELECT 1 FROM user_sessions WHERE username = ? AND ip_address = ? LIMIT 1", (username, ip_address)).fetchone()
        conn.execute("INSERT INTO user_sessions(session_id, username, company_code, device_name, ip_address, created_at, last_seen, revoked) VALUES (?, ?, ?, ?, ?, ?, ?, 0)", (sid, username, company_code, device_name[:120], ip_address, now, now))
    return sid, known is None


def is_session_active(sid):
    if not sid:
        return False
    with get_db_connection() as conn:
        row = conn.execute("SELECT revoked FROM user_sessions WHERE session_id = ?", (sid,)).fetchone()
        if not row or row["revoked"]:
            return False
        conn.execute("UPDATE user_sessions SET last_seen = ? WHERE session_id = ?", (datetime.now().strftime("%d/%m/%Y %H:%M:%S"), sid))
        return True


def revoke_session(sid, username=None):
    with get_db_connection() as conn:
        if username:
            conn.execute("UPDATE user_sessions SET revoked = 1 WHERE session_id = ? AND username = ?", (sid, username))
        else:
            conn.execute("UPDATE user_sessions SET revoked = 1 WHERE session_id = ?", (sid,))


def revoke_all_sessions(username):
    with get_db_connection() as conn:
        conn.execute("UPDATE user_sessions SET revoked = 1 WHERE username = ?", (username,))


def get_hardware_status():
    vm = psutil.virtual_memory()
    disk = psutil.disk_usage(BASE_DIR)
    gpu_info = {"available": False, "name": "Không có GPU CUDA", "vram_used_mb": 0, "vram_total_mb": 0}
    try:
        import torch
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            gpu_info = {"available": True, "name": props.name, "vram_used_mb": round(torch.cuda.memory_allocated(0) / (1024 * 1024), 1), "vram_total_mb": round(props.total_memory / (1024 * 1024), 1)}
    except Exception:
        pass
    db_ok = False
    try:
        with get_db_connection() as conn:
            conn.execute("SELECT 1").fetchone()
        db_ok = True
    except Exception:
        pass
    return {
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "ram_used_gb": round(vm.used / (1024 ** 3), 2),
        "ram_total_gb": round(vm.total / (1024 ** 3), 2),
        "ram_percent": vm.percent,
        "disk_free_gb": round(disk.free / (1024 ** 3), 2),
        "disk_total_gb": round(disk.total / (1024 ** 3), 2),
        "disk_percent": disk.percent,
        "gpu": gpu_info,
        "db_ok": db_ok,
        "db_size_kb": round(os.path.getsize(DB_FILE) / 1024, 1) if os.path.isfile(DB_FILE) else 0,
        "checked_at": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
    }


# ==============================================================================
# 4. KHỞI TẠO FLASK APP & NẠP MODEL AI
# ==============================================================================
import mimetypes

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")

app = Flask(__name__)
app.secret_key = load_or_create_secret_key()
app.config.update(
    MAX_CONTENT_LENGTH=300 * 1024 * 1024,
    SEND_FILE_MAX_AGE_DEFAULT=0,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("FRUITQC_SECURE_COOKIE") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)

init_database()


# ==============================================================================
# AI ENGINE HỢP NHẤT (FILTER + CORE BYTETRACK + YOLO/MOBILENET)
# ==============================================================================
from collections import Counter, deque
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import subprocess

"""Lọc vật thể ngoài danh mục trước khi đếm hoặc lưu kết quả."""

import hashlib
from math import isfinite
from pathlib import Path


NON_FRUIT = "khong_phai_trai_cay"
CONDITIONS = {"hong", "tuoi"}
GUARD_NAME = "yolo11n_coco.pt"
GUARD_SHA256 = "0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1"
GUARD_CLASSES = {"person", "chair", "couch", "bench", "dining table", "cell phone", "bottle",
                 "cup", "wine glass", "laptop", "keyboard", "mouse", "tv", "remote", "book",
                 "backpack", "handbag", "suitcase", "vase", "clock", "sports ball", "teddy bear",
                 "car", "bus", "truck", "train", "motorcycle", "bicycle"}
CONTAINING_NONFRUIT = {"car", "bus", "truck", "train", "chair", "couch", "bench",
                       "cell phone", "remote", "tv", "laptop", "bottle", "vase",
                       "book", "sports ball", "clock", "teddy bear"}


def condition_names(checkpoint):
    classes = list(checkpoint["classes"])
    if len(classes) not in (2, 3) or set(classes) != (
        CONDITIONS | {NON_FRUIT} if len(classes) == 3 else CONDITIONS
    ):
        raise ValueError("MobileNet cần hai nhãn hong, tuoi và có thể thêm khong_phai_trai_cay.")
    if "class_to_idx" in checkpoint and checkpoint["class_to_idx"] != dict(zip(classes, range(len(classes)))):
        raise ValueError("Thứ tự class_to_idx không khớp classes.")
    return classes


def accepted_condition(scores, classes):
    if (len(scores) != len(classes) or not all(isfinite(score) and 0 <= score <= 1 for score in scores)):
        return None
    winner = max(range(len(scores)), key=scores.__getitem__)
    if classes[winner] == NON_FRUIT:
        return None
    if NON_FRUIT in classes and scores[winner] <= scores[classes.index(NON_FRUIT)]:
        return None
    return winner


def fruit_states(classes):
    return [(index, label) for index, label in enumerate(classes) if label in CONDITIONS]


def condition_votes(scores, classes):
    return [score if label in CONDITIONS else 0.0 for score, label in zip(scores, classes)]


def overlaps_nonfruit(box, objects):
    x1, y1, x2, y2 = box
    area = (x2 - x1) * (y2 - y1)
    if x2 <= x1 or y2 <= y1:
        return True
    for (left, top, right, bottom), label in objects:
        if label == "person":
            # Detector boxes can cut off a hand or clothing near the silhouette.
            dx, dy = .08 * (right - left), .08 * (bottom - top)
            left, top, right, bottom = left - dx, top - dy, right + dx, bottom + dy
        overlap = max(0, min(x2, right) - max(x1, left)) * max(0, min(y2, bottom) - max(y1, top))
        if label == "person" and overlap >= .50 * area:
            return True
        # A small candidate entirely on a screen or printed surface can have very low IoU.
        if label in CONTAINING_NONFRUIT and overlap >= .90 * area:
            return True
        union = area + (right - left) * (bottom - top) - overlap
        if label != "person" and overlap >= .45 * union:
            return True
    return False


def display_percent(score):
    return round(100 * score, 2)


def format_score(score):
    percent = 100 * score
    return "99.9%+" if percent >= 99.95 else f"{percent:.1f}%"


def verify_guard(path):
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != GUARD_SHA256:
            raise ValueError("Sai SHA-256 của checkpoint YOLO11n COCO.")


class ObjectGuard:
    def __init__(self, folder, device):
        from ultralytics import YOLO

        path = Path(folder) / GUARD_NAME
        verify_guard(path)
        self.model = YOLO(str(path), task="detect")
        self.names = self.model.names
        self.ids = [i for i, name in self.names.items() if name in GUARD_CLASSES]
        if not GUARD_CLASSES <= set(self.names.values()):
            raise ValueError("Checkpoint loại vật thể không có đủ lớp COCO.")
        self.device = device

    def __call__(self, frame):
        result = self.model.predict(frame, imgsz=640, conf=.25, classes=self.ids,
                                    device=self.device, verbose=False)[0]
        return [(row[:4], self.names[int(row[5])]) for row in result.boxes.data.cpu().tolist()]

"""FactoryEye nh?n di?n, ??m v? xu?t video b?ng chuy?n."""

import argparse
import io
import json
import os
from collections import Counter, deque
from dataclasses import dataclass
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile




ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = ROOT / "nhan dien.pt"
DEFAULT_CLASSIFIER = ROOT / "tuoi hong.pt"

# Vach dem. x = doc, y = ngang, None = tu chon theo video.
LINE_AXIS = None
LINE_POSITION = 0.50  # 0..1, tinh tu trai (x) hoac tu tren (y).
LINE_SPAN = None     # Vi du (0.25, 0.75). None = het vung nhan dien.
LINE_THICKNESS = 4   # Do day net ve, tinh bang pixel (1..30).

REGIONS = {
    1: ("0", ".12", "1", ".86", "x"),
    2: ("0", ".18", "1", ".82", "x"),
    3: ("0", ".20", "1", ".80", "x"),
    4: (".06", "0", ".94", "1", "y"),
    5: (".11", "0", ".90", "1", "y"),
    6: (".12", "0", ".91", "1", "y"),
}

FRUITS = {
    "tao tuoi": "Tao", "tao hong": "Tao",
    "chuoi tuoi": "Chuoi", "chuoi hong": "Chuoi",
    "freshmango": "Xoai", "rottenmango": "Xoai",
    "cam tuoi": "Cam", "cam hong": "Cam",
    "freshstawberry": "Dau tay", "rottenstawberry": "Dau tay",
}
SPOILED_CLASSES = {"tao hong", "chuoi hong", "rottenmango", "cam hong", "rottenstawberry"}
KHONG_RO = -1
KHOANG_MAT_DAU = 12

def video_profile(video):
    profile = next(
        (region for number, region in REGIONS.items() if video.stem == str(number)),
        ("0", "0", "1", "1", "x"),
    )
    return profile[:4], profile[4]


def choose_video():
    import tkinter as tk
    from tkinter import filedialog

    window = tk.Tk()
    window.withdraw()
    try:
        filename = filedialog.askopenfilename(
            parent=window, title="Chọn video để nhận diện",
            filetypes=[("Video", "*.mp4 *.mov *.avi *.mkv *.m4v"), ("Tất cả tệp", "*.*")],
        )
        return Path(filename) if filename else None
    finally:
        window.destroy()

@dataclass(frozen=True)
class BoCuc:
    roi: tuple
    axis: str
    position: float
    span: tuple | None = None
    direction: str = 'ca-hai'

    def __post_init__(self):
        if len(self.roi) != 4 or (self.span is not None and len(self.span) != 2):
            raise ValueError('ROI cần bốn tọa độ và span cần hai tọa độ.')
        left, top, right, bottom = self.roi
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError('ROI cần 0 <= trái < phải <= 1 và 0 <= trên < dưới <= 1.')
        if self.axis not in ('x', 'y'):
            raise ValueError('Trục vạch dùng x (đứng) hoặc y (ngang).')
        directions = ('trai', 'phai') if self.axis == 'x' else ('len', 'xuong')
        if self.direction not in ('ca-hai', *directions):
            raise ValueError(f'Hướng đếm không phù hợp với trục {self.axis}.')
        start, end = (left, right) if self.axis == 'x' else (top, bottom)
        cross_start, cross_end = (top, bottom) if self.axis == 'x' else (left, right)
        if not start < self.position < end:
            raise ValueError('Tọa độ vạch phải nằm bên trong ROI.')
        if self.span is not None and not cross_start <= self.span[0] < self.span[1] <= cross_end:
            raise ValueError('Hai đầu vạch phải theo thứ tự và nằm trong ROI.')

    def pixels(self, width, height):
        left, top, right, bottom = bounds(self.roi, width, height)
        dimension, cross_dimension = (width, height) if self.axis == 'x' else (height, width)
        start, end = (left, right) if self.axis == 'x' else (top, bottom)
        low, high = (top, bottom - 1) if self.axis == 'x' else (left, right - 1)
        position = min(end - 1, max(start, round(self.position * dimension)))
        if self.span is not None:
            low = max(low, round(self.span[0] * cross_dimension))
            high = min(high, round(self.span[1] * cross_dimension))
        if low >= high:
            raise ValueError('Vạch quá ngắn ở độ phân giải video này.')
        return position, (low, high)


def bounds(roi, width, height):
    return tuple(round(v * size) for v, size in zip(roi, (width, height, width, height)))


def doc_moc(path, base):
    if path is None:
        return {}
    raw = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(raw, list) or not raw:
        raise ValueError('Bố cục cần một danh sách mốc frame trong file JSON.')
    result = {}
    previous = -1
    for item in raw:
        if not isinstance(item, dict) or item.keys() - {'frame', 'roi', 'line', 'span', 'huong', 'cat_canh'}:
            raise ValueError('Mỗi mốc chỉ dùng frame, roi, line, span, huong và cat_canh.')
        frame = item.get('frame')
        cut = item.get('cat_canh', False)
        if type(frame) is not int or not previous < frame or type(cut) is not bool:
            raise ValueError('Mốc frame cần là số nguyên không âm theo thứ tự tăng dần, cat_canh là true/false.')
        axis, position = item.get('line', (base.axis, base.position))
        span = item.get('span', None if axis != base.axis else base.span)
        direction = item.get('huong', 'ca-hai' if axis != base.axis else base.direction)
        base = BoCuc(tuple(item.get('roi', base.roi)), axis, float(position),
                     None if span is None else tuple(span), direction)
        result[frame] = base, cut
        previous = frame
    return result


class LineCounter:
    def __init__(self, layout, markers, thickness=2, window=12, after=4, threshold=.70):
        self.layout, self.markers = layout, markers
        self.thickness, self.window, self.after, self.threshold = thickness, window, after, threshold
        self.totals, self.fruit_totals = Counter(), Counter()
        self.event_count = 0
        self.clear_tracks()

    def clear_tracks(self):
        self.sides, self.history, self.pending = {}, {}, {}
        self.locked, self.confidence, self.locked_fruit = {}, {}, {}
        self.event_ids = {}

    def start_frame(self, frame):
        if frame not in self.markers:
            return False
        layout, cut = self.markers[frame]
        if cut:
            self.finish()
            self.clear_tracks()
        elif layout != self.layout:
            # A moved line cannot turn a stationary fruit into a crossing.
            self.sides.clear()
        self.layout = layout
        return cut

    def observe(self, tid, frame, box, probabilities, fruit, weight, position, extent):
        if tid in self.locked:
            return
        history = self.history.setdefault(tid, deque(maxlen=self.window))
        if tid not in self.pending and history and frame - history[-1][0] > KHOANG_MAT_DAU:
            history.clear()
            self.sides.pop(tid, None)
        history.append((frame, probabilities, fruit, weight))
        if tid in self.pending:
            return

        axis = int(self.layout.axis == 'y')
        distance = (box[axis] + box[axis + 2]) / 2 - position
        if abs(distance) <= 5:
            return
        along = (box[1 - axis] + box[3 - axis]) / 2
        previous = self.sides.get(tid)
        self.sides[tid] = frame, distance, along
        if previous is None or frame - previous[0] > KHOANG_MAT_DAU:
            return
        _, old_distance, old_along = previous
        ascending = self.layout.direction in ('ca-hai', 'phai', 'xuong')
        descending = self.layout.direction in ('ca-hai', 'trai', 'len')
        if not ((old_distance < 0 < distance and ascending) or (distance < 0 < old_distance and descending)):
            return
        crossing = old_along + (along - old_along) * (-old_distance / (distance - old_distance))
        if extent[0] <= crossing <= extent[1]:
            self.pending[tid] = frame + self.after

    def _lock(self, tid):
        samples = self.history.pop(tid)
        scores, fruits = Counter(), Counter()
        for _, probabilities, fruit, weight in samples:
            for index, probability in enumerate(probabilities):
                scores[index] += probability * weight
            if fruit is not None:
                fruits[fruit] += weight
        label, vote = scores.most_common(1)[0]
        score = vote / (scores.total() or 1)
        enough = len(samples) >= 3
        label = label if enough and score >= self.threshold else KHONG_RO
        fruit = 'Chua ro'
        if fruits and enough:
            candidate, support = fruits.most_common(1)[0]
            if support / (fruits.total() or 1) >= self.threshold:
                fruit = candidate
        self.locked[tid], self.confidence[tid], self.locked_fruit[tid] = label, score, fruit
        self.totals[label] += 1
        self.fruit_totals[fruit, label] += 1
        self.event_count += 1
        self.event_ids[tid] = self.event_count
        self.sides.pop(tid, None)
        del self.pending[tid]

    def settle(self, frame):
        for tid, due in list(self.pending.items()):
            if frame >= due:
                self._lock(tid)
        for tid, samples in list(self.history.items()):
            if tid not in self.pending and frame - samples[-1][0] > KHOANG_MAT_DAU:
                del self.history[tid]
                self.sides.pop(tid, None)

    def finish(self):
        for tid in list(self.pending):
            self._lock(tid)

def annotate_video(video, detector_path, output, device, transform, predict, classes,
                   *, detect_conf, detect_size, roi, track, tiles, counter, samples, guard=None,
                   detector=None, frame_step=1, guard_every=1, should_stop=None):
    with TemporaryDirectory(prefix=".factoryeye-", dir=output.parent) as directory:
        temporary = Path(directory) / "video.mp4"
        # Publish the finished file without overwriting a concurrent run.
        if os.name == "nt":
            # Media Foundation can fail to open output paths with Vietnamese characters.
            with TemporaryDirectory(prefix="factoryeye-video-") as scratch:
                encoded = Path(scratch) / "video.mp4"
                frames, detections = render_video(
                    video, detector_path, encoded, device, transform, predict, classes,
                    detect_conf=detect_conf, detect_size=detect_size, roi=roi, track=track,
                    tiles=tiles, counter=counter, samples=samples, guard=guard,
                    detector=detector, frame_step=frame_step, guard_every=guard_every, should_stop=should_stop,
                )
                copyfile(encoded, temporary)
            temporary.rename(output)
        else:
            frames, detections = render_video(
                video, detector_path, temporary, device, transform, predict, classes,
                detect_conf=detect_conf, detect_size=detect_size, roi=roi, track=track,
                tiles=tiles, counter=counter, samples=samples, guard=guard,
                detector=detector, frame_step=frame_step, guard_every=guard_every, should_stop=should_stop,
            )
            os.link(temporary, output)
    print(f"Saved {output} | {frames} frames | {detections} detections across frames")
    if counter is not None:
        states = [*fruit_states(classes), (KHONG_RO, 'chua ro')]
        print(" | ".join([f"Total: {counter.event_count}"] +
                         [f"{label}: {counter.totals[i]}" for i, label in states]))
        for fruit in (*dict.fromkeys(FRUITS.values()), "Chua ro"):
            if any((fruit, i) in counter.fruit_totals for i, _ in states):
                breakdown = ", ".join(f"{label} {counter.fruit_totals[fruit, i]}"
                                      for i, label in states)
                print(f"{fruit}: {breakdown}")


def detect_regions(detector, region, options, size, tiles):
    result = detector.predict(region, imgsz=size, **options)[0]
    if not tiles or region.shape[1] < 2:
        return result.boxes

    import torch
    from ultralytics.engine.results import Boxes
    from torchvision.ops import nms

    width = region.shape[1]
    tile_width = max(1, round(width * 0.575))
    all_boxes = [result.boxes.data]
    for left in (0, width - tile_width):
        tile = region[:, left:left + tile_width]
        boxes = detector.predict(tile, imgsz=min(size, 960), **options)[0].boxes.data.clone()
        boxes[:, [0, 2]] += left
        all_boxes.append(boxes)
    combined = torch.cat(all_boxes)
    keep = nms(combined[:, :4], combined[:, 4], 0.55)
    return Boxes(combined[keep], region.shape[:2])


def draw_captions(cv2, frame, captions, occupied):
    height, width = frame.shape[:2]
    font = cv2.FONT_HERSHEY_SIMPLEX
    for caption, (x, y, bottom), color in captions:
        (text_width, text_height), baseline = cv2.getTextSize(caption, font, .5, 1)
        w, h = text_width + 8, text_height + baseline + 6
        if w > width or h > height:
            continue
        x = min(x, width - w)
        for slot in range(8):
            candidates = (y - (slot + 1) * h, bottom + slot * h)
            for top in candidates:
                rect = (x, top, x + w, top + h)
                if top < 0 or top + h > height:
                    continue
                if any(x < r and x + w > l and top < b and top + h > t
                       for l, t, r, b in occupied):
                    continue
                occupied.append(rect)
                cv2.rectangle(frame, rect[:2], rect[2:], (22, 22, 22), -1)
                if slot or top >= bottom:
                    cv2.line(frame, (x, y if top < y else bottom),
                             (x, top + h if top < y else top), color, 1)
                cv2.putText(frame, caption, (x + 4, top + text_height + 3),
                            font, .5, color, 1, cv2.LINE_AA)
                break
            else:
                continue
            break


def render_video(video, detector_path, output, device, transform, predict, classes,
                 *, detect_conf, detect_size, roi, track, tiles, counter, samples, guard=None,
                 detector=None, frame_step=1, guard_every=1, should_stop=None):
    import cv2
    from PIL import Image
    from ultralytics import YOLO
    from ultralytics.engine.results import Boxes

    if detector is None:
        detector = YOLO(str(detector_path), task="detect")
    names = {i: name.lower().strip() for i, name in detector.names.items()}
    fruit_by_class = {i: FRUITS.get(name) for i, name in names.items()}
    if predict is None and set(names.values()) != set(FRUITS):
        raise ValueError("--yolo-only requires the FactoryEye 10-class detector.")
    detector_options = dict(
        device=0 if device.type == "cuda" else "cpu",
        conf=detect_conf, agnostic_nms=True, verbose=False,
    )
    if guard is None:
        guard = ObjectGuard(ROOT / "models", detector_options["device"])
    tracker = None
    if track or counter is not None:
        from ultralytics.trackers.byte_tracker import BYTETracker
        from ultralytics.utils import IterableSimpleNamespace, ROOT as ULTRALYTICS_ROOT, YAML

        settings = YAML.load(ULTRALYTICS_ROOT / "cfg" / "trackers" / "bytetrack.yaml")
        settings["track_high_thresh"] = max(detect_conf, 0.2)
        settings["new_track_thresh"] = settings["track_high_thresh"]
        tracker = BYTETracker(args=IterableSimpleNamespace(**settings))
    capture = cv2.VideoCapture(str(video))
    writer = None
    frames = detections = 0
    sampled = set()
    cached_obstacles = []
    step = max(1, int(frame_step))
    g_every = max(1, int(guard_every))
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        if not capture.isOpened() or not fps > 0:
            raise ValueError(f"Cannot open video: {video}")
        out_fps = max(1.0, fps / step)
        ok, frame = capture.read()
        while ok:
            if should_stop is not None and should_stop():
                raise InterruptedError("cancelled")
            height, width = frame.shape[:2]
            if counter is not None and counter.start_frame(frames):
                tracker.reset()
            current_roi = counter.layout.roi if counter is not None else roi or (0, 0, 1, 1)
            left_edge, top_edge, right_edge, bottom_edge = bounds(current_roi, width, height)
            if counter is not None:
                position, extent = counter.layout.pixels(width, height)
                if frames == 0 or frames in counter.markers:
                    print(f"Frame {frames}: ROI {current_roi} | line {counter.layout.axis} "
                          f"{counter.layout.position:g} | huong {counter.layout.direction}", flush=True)
            if left_edge >= right_edge or top_edge >= bottom_edge:
                raise ValueError("The selected region is empty at this video's resolution.")
            if writer is None:
                codec = "mp4v" if os.name == "nt" else "avc1"
                writer = cv2.VideoWriter(
                    str(output), cv2.CAP_FFMPEG, cv2.VideoWriter_fourcc(*codec), out_fps,
                    (width, height),
                )
                if not writer.isOpened():
                    raise ValueError(f"Cannot write video: {output}")
            region = frame[top_edge:bottom_edge, left_edge:right_edge]
            found = detect_regions(detector, region, detector_options, detect_size, tiles).cpu().numpy()
            if guard is not None and len(found):
                if frames % g_every == 0:
                    cached_obstacles = guard(frame)
                obstacles = cached_obstacles
            else:
                obstacles = []
            candidates, crops = [], []
            for detection, (left, top, right, bottom) in enumerate(found.xyxy.astype(int)):
                x1, y1 = left_edge + max(0, left), top_edge + max(0, top)
                x2, y2 = min(right_edge, left_edge + right), min(bottom_edge, top_edge + bottom)
                box = x1, y1, x2, y2
                if overlaps_nonfruit(box, obstacles):
                    continue
                yolo_class = int(found.cls[detection])
                if predict is None:
                    crops.append([1.0, 0.0] if names[yolo_class] in SPOILED_CLASSES else [0.0, 1.0])
                else:
                    rgb = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2RGB)
                    crops.append(transform(Image.fromarray(rgb)))
                candidates.append((detection, box, fruit_by_class[yolo_class], float(found.conf[detection])))
            raw_scores = predict(crops).softmax(dim=1).tolist() if crops and predict is not None else crops
            kept = [(item, scores) for item, scores in zip(candidates, raw_scores)
                    if item[2] is not None and accepted_condition(scores, classes) is not None]
            track_ids = {}
            if tracker is not None:
                # Only accepted fruit reaches ByteTrack. Keep coordinates in the full frame.
                full_boxes = found.data[[item[0] for item, _ in kept]].copy()
                full_boxes[:, [0, 2]] += left_edge
                full_boxes[:, [1, 3]] += top_edge
                track_ids = {int(row[-1]): int(row[4]) for row in tracker.update(Boxes(full_boxes, (height, width)))}
            boxes = [(*item[1], track_ids.get(index), item[2], item[3]) for index, (item, _) in enumerate(kept)]
            probabilities = [scores for _, scores in kept]
            captions, occupied = [], []
            for _ in range(step - 1):
                if not capture.grab():
                    break
            ok, next_frame = capture.read()
            if counter is not None:
                for (x1, y1, x2, y2, tid, fruit, weight), probs in zip(boxes, probabilities):
                    if tid is not None:
                        counter.observe(tid, frames, (x1, y1, x2, y2),
                                        condition_votes(probs, classes), fruit, weight, position, extent)
                counter.settle(frames)
                if not ok:
                    counter.finish()
            if boxes:
                raw_frame = frame.copy() if samples is not None else None
                for (x1, y1, x2, y2, track_id, fruit, weight), probs in zip(boxes, probabilities):
                    index = max(range(len(probs)), key=probs.__getitem__)
                    locked = counter.locked.get(track_id) if counter is not None else None
                    if locked is not None:
                        index = locked
                        fruit = counter.locked_fruit[track_id]
                        event = counter.event_ids[track_id]
                        if (samples is not None and index != KHONG_RO and event not in sampled
                                and counter.confidence[track_id] >= .98 and probs[index] >= .98
                                and min(x2 - x1, y2 - y1) >= 32):
                            rgb = cv2.cvtColor(raw_frame[y1:y2, x1:x2], cv2.COLOR_BGR2RGB)
                            Image.fromarray(rgb).save(samples / classes[index] / f"{event}.jpg")
                            sampled.add(event)
                    label = "chua ro" if index == KHONG_RO else classes[index]
                    color = {"tuoi": (40, 180, 40), "hong": (35, 35, 230)}.get(label, (0, 220, 255))
                    cv2.rectangle(frame, (x1, y1), (x2 - 1, y2 - 1), color, 2)
                    if locked is not None:
                        caption = f"{label} LOCK"
                    elif counter is not None and track_id in counter.pending:
                        caption = f"{label} (cho chot)"
                    elif predict is None:
                        caption = f"{label} YOLO {format_score(weight)}"
                    else:
                        caption = f"{label} YOLO {format_score(weight)} / TT {format_score(probs[index])}"
                    if fruit is not None:
                        caption = f"{fruit} {caption}"
                    if track_id is not None:
                        caption = f"#{track_id} {caption}"
                    captions.append((locked is not None, caption, (x1, y1, y2), color))
            if counter is not None:
                low, high = extent
                if counter.layout.axis == "x":
                    start, end = (position, low), (position, high)
                else:
                    start, end = (low, position), (high, position)
                cv2.line(frame, start, end, (0, 255, 255), counter.thickness)  # vàng (BGR)
                summary = "  ".join([f"Tong {counter.event_count}", *
                                     (f"{label} {counter.totals[i]}" for i, label in fruit_states(classes)),
                                     f"chua ro {counter.totals[KHONG_RO]}"])
                fruit_rows = [
                    f"{fruit}: " + " | ".join(f"{label} {counter.fruit_totals[fruit, i]}"
                                               for i, label in fruit_states(classes))
                    for fruit in (*dict.fromkeys(FRUITS.values()), "Chua ro")
                ] if all(fruit_by_class.values()) and fruit_by_class else []
                panel_width = max(325, cv2.getTextSize(summary, cv2.FONT_HERSHEY_SIMPLEX, .62, 2)[0][0] + 24)
                panel_height = 43 + 16 * len(fruit_rows)
                occupied.append((8, 8, panel_width, panel_height))
                cv2.rectangle(frame, (8, 8), (panel_width, panel_height), (20, 20, 20), -1)
                cv2.putText(frame, summary, (16, 33), cv2.FONT_HERSHEY_SIMPLEX, .62,
                            (255, 255, 255), 2, cv2.LINE_AA)
                for index, row in enumerate(fruit_rows):
                    cv2.putText(frame, row, (16, 51 + 16 * index), cv2.FONT_HERSHEY_SIMPLEX, 0.48,
                                (255, 255, 255), 1, cv2.LINE_AA)
            captions.sort(key=lambda entry: entry[0], reverse=True)
            draw_captions(cv2, frame, [(label, anchor, color) for _, label, anchor, color in captions],
                          occupied)
            writer.write(frame)
            frames += 1
            detections += len(boxes)
            if frames % 300 == 0:
                print(f"Processed {frames} frames", flush=True)
            frame = next_frame
        if frames == 0:
            raise ValueError(f"No readable frames: {video}")
    finally:
        capture.release()
        if writer is not None:
            writer.release()
    check = cv2.VideoCapture(str(output))
    try:
        if not check.read()[0] or int(check.get(cv2.CAP_PROP_FRAME_COUNT)) != frames:
            raise ValueError("The exported video is incomplete.")
    finally:
        check.release()
    return frames, detections


"""Bộ máy AI của FruitQC: YOLO (nhan_dien.pt) tìm từng quả + MobileNetV3-Small (tuoi_hong.pt) phân loại tươi/hỏng.

Phần xử lý video (theo dõi ByteTrack, vạch đếm, bỏ phiếu nhãn) dùng lại nguyên logic trong
factoryeye_py (chính là main.py của FactoryEye).
"""
import os
import shutil
import subprocess
import threading
from pathlib import Path


# ---- Cấu hình ảnh -------------------------------------------------------------------------
IMAGE_CONF = 0.25      # ngưỡng tin cậy YOLO khi kiểm tra ảnh
IMAGE_SIZE = 640       # kích thước ảnh đưa vào YOLO (tối ưu tốc độ trên CPU)

# ---- Cấu hình video (giữ như main.py) -----------------------------------------------------
VIDEO_CONF = 0.15
VIDEO_SIZE = 1280
VIDEO_SIZE_FAST = 640
# Nguồn nhãn cho CAMERA (video luôn chạy đúng quy trình main.py):
#   "mobilenet" = loại quả từ YOLO + tươi/hỏng từ MobileNet (giống main.py)
#   "yolo"      = đúng tên lớp YOLO đã train (Tao tuoi, rottenmango...)
LABEL_SOURCE = "mobilenet"
MIN_TRACK_FRAMES = 3   # một quả phải xuất hiện ít nhất bấy nhiêu khung mới được đếm

FRUIT_VI = {"Tao": "Táo", "Chuoi": "Chuối", "Xoai": "Xoài", "Cam": "Cam",
            "Dau tay": "Dâu tây", "Chua ro": "Chưa rõ"}
COND_VI = {"tuoi": "tươi", "hong": "hỏng"}
UNKNOWN = KHONG_RO


def vi_label(fruit, condition):
    """('Tao', 'hong') -> 'Táo hỏng'."""
    fruit_text = FRUIT_VI.get(fruit, fruit or "Khác")
    cond_text = COND_VI.get(condition, "chưa rõ")
    return f"{fruit_text} {cond_text}"


class FruitEngine:
    def __init__(self, detector_path, classifier_path):
        self.detector_path = Path(detector_path)
        self.classifier_path = Path(classifier_path)
        self.lock = threading.Lock()  # chỉ cho một lượt suy luận chạy tại một thời điểm
        self.torch = None
        self.device = None
        self.detector = None
        self.classes = None
        self.transform = None
        self.predict = None
        self.fruit_by_class = {}
        self.guard = None
        raw_roi = os.environ.get("FACTORYEYE_CAMERA_ROI")
        self.camera_roi = tuple(map(float, raw_roi.split(","))) if raw_roi else (0, 0, 1, 1)
        if len(self.camera_roi) != 4:
            raise ValueError("FACTORYEYE_CAMERA_ROI cần bốn tọa độ trái,trên,phải,dưới.")
        left, top, right, bottom = self.camera_roi
        if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
            raise ValueError("FACTORYEYE_CAMERA_ROI cần tọa độ tăng dần trong [0, 1].")

    # ------------------------------------------------------------------------------------
    def load(self):
        for path in (self.detector_path, self.classifier_path):
            if not path.is_file():
                raise FileNotFoundError(f"Chưa tìm thấy file model: {path.name} (đặt trong thư mục models/).")

        import torch
        from torchvision.models import mobilenet_v3_small
        from torchvision.transforms import Compose, PILToTensor, Resize
        from ultralytics import YOLO

        self.torch = torch
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        if self.device.type == "cpu":
            torch.set_num_threads(min(8, os.cpu_count() or 4))
        device_id = 0 if self.device.type == "cuda" else "cpu"
        self.guard = ObjectGuard(self.detector_path.parent, device_id)

        # 1) Bộ nhận diện YOLO
        self.detector = YOLO(str(self.detector_path), task="detect")
        names = {i: str(n).lower().strip() for i, n in self.detector.names.items()}
        if set(names.values()) != set(FRUITS):
            raise ValueError("nhan_dien.pt không phải bộ nhận diện 10 lớp của FactoryEye.")
        self.fruit_by_class = {i: FRUITS[n] for i, n in names.items()}
        self.class_names = names
        self.raw_names = {i: str(n).strip() for i, n in self.detector.names.items()}

        # 2) Bộ phân loại tươi/hỏng MobileNetV3-Small
        checkpoint = torch.load(self.classifier_path, map_location="cpu", weights_only=True)
        self.classes = condition_names(checkpoint)
        config = checkpoint["preprocessing"]
        model = mobilenet_v3_small(weights=None, num_classes=len(self.classes))
        model.load_state_dict(checkpoint["state_dict"])
        model.to(device=self.device, memory_format=torch.channels_last).eval()
        self.transform = Compose([Resize(tuple(config["size_hw"])), PILToTensor()])
        mean = torch.tensor(config["mean"], device=self.device)[None, :, None, None]
        std = torch.tensor(config["std"], device=self.device)[None, :, None, None]
        scale = config["pixel_scale"]

        def predict(images):
            batch = torch.stack(images).to(device=self.device, dtype=torch.float32,
                                           memory_format=torch.channels_last)
            return model((batch.div_(scale) - mean) / std)

        self.predict = predict

    @property
    def device_name(self):
        return "GPU" if self.device is not None and self.device.type == "cuda" else "CPU"

    # ------------------------------------------------------------------------------------
    def yolo_label(self, cls_id):
        """Tên lớp đúng như lúc train và trạng thái tươi/hỏng suy ra từ chính tên lớp đó."""
        name = self.raw_names[cls_id]
        condition = "hong" if name.lower() in SPOILED_CLASSES else "tuoi"
        return name, condition

    def detect_frame(self, frame, roi=None):
        """Nhận diện một khung hình BGR. Trả về list dict gồm box (pixel), nhãn, độ tin cậy."""
        import cv2
        from PIL import Image

        height, width = frame.shape[:2]
        x0, y0, x_end, y_end = bounds(roi or self.camera_roi, width, height)
        if x0 >= x_end or y0 >= y_end:
            raise ValueError("Vùng camera quá nhỏ ở độ phân giải hiện tại.")
        use_yolo = LABEL_SOURCE == "yolo"
        with self.lock, self.torch.inference_mode():
            result = self.detector.predict(
                frame[y0:y_end, x0:x_end], imgsz=IMAGE_SIZE, conf=IMAGE_CONF, agnostic_nms=True,
                device=0 if self.device.type == "cuda" else "cpu", verbose=False,
            )[0]
            boxes = result.boxes.xyxy.cpu().numpy().astype(int)
            classes = result.boxes.cls.cpu().numpy().astype(int)
            scores = result.boxes.conf.cpu().numpy()
            obstacles = self.guard(frame) if len(boxes) else []

            items, crops = [], []
            for (left, top, right, bottom), cls_id, score in zip(boxes, classes, scores):
                left, top = x0 + max(0, int(left)), y0 + max(0, int(top))
                right, bottom = min(x_end, x0 + int(right)), min(y_end, y0 + int(bottom))
                if overlaps_nonfruit((left, top, right, bottom), obstacles):
                    continue
                if not use_yolo:
                    rgb = cv2.cvtColor(frame[top:bottom, left:right], cv2.COLOR_BGR2RGB)
                    crops.append(self.transform(Image.fromarray(rgb)))
                items.append((left, top, right, bottom, int(cls_id), float(score)))
            probabilities = self.predict(crops).softmax(dim=1).tolist() if crops else []

        detections = []
        for k, (left, top, right, bottom, cls_id, score) in enumerate(items):
            fruit = self.fruit_by_class[cls_id]
            if use_yolo:
                label, condition = self.yolo_label(cls_id)
                raw, confidence = label, score
                condition_score = None
            else:
                probs = probabilities[k]
                index = accepted_condition(probs, self.classes)
                if index is None:
                    condition = "chua_ro"
                    confidence = max(probs) if probs else 0.0
                    raw = None
                    condition_score = confidence
                    label = vi_label(fruit, "chua_ro")
                else:
                    condition, confidence, raw = self.classes[index], probs[index], None
                    condition_score = confidence
                    label = vi_label(fruit, condition)
            detections.append({
                "box": [left, top, right, bottom],
                "label": label,
                "raw": raw,
                "fruit": fruit,
                "condition": condition,
                "confidence": min(99.9, display_percent(confidence)),
                "yolo_confidence": score,
                "condition_confidence": condition_score,
                "yolo_score_label": format_score(score),
                "condition_score_label": None if condition_score is None else format_score(condition_score),
            })
        return detections

    @staticmethod
    def decode_image(data):
        import cv2
        import numpy as np
        frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Không đọc được khung hình từ camera.")
        return frame

    def analyze_frame_bytes(self, data, roi=None):
        """Dùng cho camera trực tiếp: nhận bytes JPEG, trả về kích thước + phát hiện."""
        frame = self.decode_image(data)
        height, width = frame.shape[:2]
        return {"width": width, "height": height, "detections": self.detect_frame(frame, roi=roi)}

    def analyze_image(self, input_path, output_path):
        """Phân tích một ảnh (ví dụ ảnh chụp từ camera), lưu ảnh đã vẽ khung vào output_path."""
        import cv2
        import numpy as np

        data = np.fromfile(str(input_path), dtype=np.uint8)
        frame = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Không đọc được ảnh.")
        height, width = frame.shape[:2]
        detections = self.detect_frame(frame)

        thickness = max(2, round(min(height, width) / 300))
        font_scale = max(0.5, min(height, width) / 900)
        for d in detections:
            left, top, right, bottom = d["box"]
            color = {"tuoi": (40, 180, 40), "hong": (35, 35, 230)}.get(d["condition"], (0, 220, 255))
            cv2.rectangle(frame, (left, top), (right - 1, bottom - 1), color, thickness)
            caption = f"{d.get('raw') or (d['fruit'] + ' ' + d['condition'])} YOLO {d['yolo_score_label']}"
            if d["condition_score_label"] is not None:
                caption += f" / TT {d['condition_score_label']}"
            (tw, th), base = cv2.getTextSize(caption, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
            label_top = top - th - base - 6
            if label_top < 0:
                label_top = top
            cv2.rectangle(frame, (left, label_top), (left + tw + 8, label_top + th + base + 6), color, -1)
            cv2.putText(frame, caption, (left + 4, label_top + th + 2), cv2.FONT_HERSHEY_SIMPLEX,
                        font_scale, (255, 255, 255), 1, cv2.LINE_AA)

        ok, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
        if not ok:
            raise ValueError("Không lưu được ảnh kết quả.")
        buffer.tofile(str(output_path))
        return [{k: d[k] for k in ("label", "fruit", "condition", "confidence")} for d in detections]

    # ------------------------------------------------------------------------------------
    def analyze_video(self, input_path, output_path, profile_name=None, axis="auto", position=0.5, fast_mode=False, should_stop=None):
        """Chạy quy trình YOLO + MobileNet + ByteTrack + vạch đếm.

        fast_mode=True dùng 640px và tắt tiles để tăng tốc trên CPU.
        """
        import cv2

        if axis == "auto":
            default_roi, profile_axis = video_profile(Path(profile_name or "video.mp4"))
            roi = tuple(map(float, default_roi))
            axis, position = LINE_AXIS or profile_axis, LINE_POSITION
        else:
            roi = (0.0, 0.0, 1.0, 1.0)

        layout = BoCuc(roi, axis, float(position), None, "ca-hai")
        counter = LineCounter(layout, doc_moc(None, layout), LINE_THICKNESS, 12, 4)
        output_path = Path(output_path)
        detect_size = VIDEO_SIZE_FAST if fast_mode else VIDEO_SIZE

        with self.lock, self.torch.inference_mode():
            annotate_video(
                Path(input_path), self.detector_path, output_path, self.device,
                self.transform, self.predict, self.classes,
                detect_conf=VIDEO_CONF, detect_size=detect_size, roi=roi,
                track=True, tiles=not fast_mode, counter=counter, samples=None, guard=self.guard,
                detector=self.detector, frame_step=2 if fast_mode else 1, guard_every=3 if fast_mode else 1,
                should_stop=should_stop,
            )

        capture = cv2.VideoCapture(str(output_path))
        frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) if capture.isOpened() else 0
        capture.release()
        playable = make_browser_playable(output_path)

        bad_index = self.classes.index("hong") if "hong" in self.classes else None
        bad_count = counter.totals[bad_index] if bad_index is not None else 0
        good_count = counter.totals[self.classes.index("tuoi")]
        summary = []
        for (fruit, index), count in sorted(counter.fruit_totals.items(), key=lambda kv: -kv[1]):
            condition = self.classes[index] if index != UNKNOWN else None
            summary.append({"label": vi_label(fruit, condition), "count": count})
        return {
            "frames": frames,
            "count": counter.event_count,
            "bad": bad_count,
            "good": good_count,
            "unknown": counter.totals[UNKNOWN],
            "playable": playable,
            "summary": summary,
        }


def make_browser_playable(path):
    """OpenCV ghi mp4v, trình duyệt thường không phát được. Nếu có ffmpeg thì chuyển sang H.264."""
    exe = shutil.which("ffmpeg")
    if exe is None:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return False
    path = Path(path)
    temporary = path.with_name(path.stem + "_h264.mp4")
    try:
        subprocess.run(
            [exe, "-y", "-loglevel", "error", "-i", str(path), "-c:v", "libx264", "-preset", "ultrafast",
             "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(temporary)],
            check=True, timeout=1800,
        )
        os.replace(temporary, path)
        return True
    except Exception:
        try:
            if temporary.exists():
                temporary.unlink()
        except OSError:
            pass
        return False


model = None
model_error = None
try:
    if CLASSIFIER_OVERRIDE:
        with open(CLASSIFIER_PATH, "rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        # [CHE KHI CHỤP HỒ SƠ] Chuỗi SHA-256 kiểm tra toàn vẹn lấy từ biến môi trường
        if digest != os.environ.get("FACTORYEYE_MOBILENET_SHA256", "").lower():
            raise ValueError("Sai SHA-256 của checkpoint MobileNetV3.")
    model = FruitEngine(DETECTOR_PATH, CLASSIFIER_PATH)
    model.load()
    print(f"[FactoryEye] Đã nạp model (YOLO + MobileNetV3) trên {model.device_name}.")
except Exception as e:
    model = None
    model_error = str(e)
    print(f"[FactoryEye] Không nạp được model: {e}")

VIDEO_TASKS = {}
VIDEO_TASKS_LOCK = threading.Lock()


def client_ip():
    return request.remote_addr or "unknown"


def csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


@app.context_processor
def inject_globals():
    lang = session.get("lang", "vi")
    theme = session.get("theme", "light")
    unread = 0
    if session.get("logged_in"):
        with get_db_connection() as conn:
            unread = conn.execute("SELECT COUNT(*) FROM alerts WHERE company_code = ? AND is_read = 0", (session.get("company_code", "default"),)).fetchone()[0]
    return {
        "csrf_token": csrf_token,
        "current_role": session.get("role", "supervisor"),
        "current_company": session.get("company_code", "default"),
        "role_labels": ROLE_LABELS,
        "unread_alerts": unread,
        "lang": lang,
        "theme": theme,
        "t": lambda key: translate(key, lang),
    }


@app.before_request
def enforce_security():
    if request.path.startswith("/api/mobile/"):
        return None
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        expected = session.get("_csrf_token")
        provided = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
        if not expected or not provided or not hmac.compare_digest(expected, provided):
            if request.is_json or request.path.startswith(("/camera/", "/inspect-video")):
                return jsonify({"error": "Phiên làm việc không hợp lệ (CSRF). Hãy tải lại trang."}), 403
            abort(403)
    if session.get("logged_in"):
        sid = session.get("sid")
        user = get_user(session.get("username"), session.get("company_code"))
        if not user or not user["active"] or (sid and not is_session_active(sid)):
            session.clear()
            if request.is_json or request.path.startswith(("/camera/", "/inspect-video")):
                return jsonify({"error": "Phiên đăng nhập đã hết hạn hoặc bị thu hồi."}), 401
            flash("Phiên đăng nhập đã hết hạn hoặc bị thu hồi.", "warning")
            return redirect(url_for("login"))
        session["role"] = user["role"]
        if user["must_change_password"] and request.endpoint not in ("change_password", "profile_page", "logout", "set_preferences", "static"):
            if request.is_json or request.path.startswith(("/camera/", "/inspect-video")):
                return jsonify({"error": "Vui lòng đổi mật khẩu mặc định trước khi tiếp tục."}), 403
            flash("Bạn đang dùng mật khẩu mặc định. Vui lòng đổi mật khẩu mới để tiếp tục.", "warning")
            return redirect(url_for("change_password"))


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
        "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    if response.mimetype == "text/html" or request.path.startswith(("/login", "/2fa", "/change-password", "/users", "/audit", "/devices", "/api/", "/camera", "/dashboard", "/inspect-video")):
        response.headers["Cache-Control"] = "no-store"
    return response


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("logged_in"):
            if request.path.startswith(("/camera/", "/inspect-video")):
                return jsonify({"error": "Phiên đăng nhập đã hết hạn."}), 401
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def role_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if session.get("role") not in allowed_roles:
                if request.path.startswith(("/camera/", "/inspect-video")):
                    return jsonify({"error": "Tài khoản không có quyền thực hiện thao tác này."}), 403
                flash("Bạn không có quyền truy cập chức năng này.", "danger")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def allowed_video(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in VIDEO_EXTENSIONS


def valid_video_magic(stream):
    header = stream.read(16)
    stream.seek(0)
    if len(header) < 12:
        return False
    ftyp = header[4:8] == b"ftyp" or header.find(b"ftyp", 0, 16) >= 0
    avi = header[:4] == b"RIFF" and header[8:12] == b"AVI "
    mkv = header[:4] == b"\x1a\x45\xdf\xa3"
    return ftyp or avi or mkv


def csv_safe_cell(value):
    text = str(value if value is not None else "")
    return ("'" + text) if text and text[0] in ("=", "+", "-", "@", "\t", "\r") else text


def remove_record_files(record):
    for key in ("original", "result"):
        relative = record.get(key)
        if not relative:
            continue
        path = os.path.abspath(os.path.join(BASE_DIR, "static", relative))
        allowed_folders = (os.path.abspath(UPLOAD_DIR) + os.sep, os.path.abspath(RESULT_DIR) + os.sep)
        if any(path.startswith(folder) for folder in allowed_folders) and os.path.isfile(path):
            try:
                os.remove(path)
            except OSError:
                pass


def _new_captcha():
    a, b = secrets.randbelow(8) + 2, secrets.randbelow(8) + 2
    session["_captcha_q"], session["_captcha_a"] = f"{a} + {b} = ?", str(a + b)


def _complete_login(user):
    ip = client_ip()
    sid, is_new_ip = register_session(user["username"], user["company_code"], request.headers.get("User-Agent", "Trình duyệt")[:120], ip)
    session.clear()
    session.permanent = True
    session.update(logged_in=True, username=user["username"], company_code=user["company_code"], role=user["role"], sid=sid)
    csrf_token()
    log_audit("login_success", user["username"], user["company_code"], ip, "Web login")
    if is_new_ip:
        create_alert(user["company_code"], "warning", "Đăng nhập từ thiết bị/IP mới", f"Tài khoản {user['username']} đăng nhập từ IP {ip}.")
    if user["must_change_password"]:
        flash("Vui lòng đổi mật khẩu mặc định trước khi sử dụng.", "warning")
        return redirect(url_for("change_password"))
    return redirect(url_for("dashboard"))


# ==============================================================================
# 5. ROUTES WEB & API
# ==============================================================================
@app.route("/preferences", methods=["POST"])
def set_preferences():
    if request.form.get("lang") in ("vi", "en"):
        session["lang"] = request.form["lang"]
    if request.form.get("theme") in ("light", "dark"):
        session["theme"] = request.form["theme"]
    return redirect(request.referrer or url_for("index"))


@app.route("/", methods=["GET"])
def index():
    return redirect(url_for("dashboard") if session.get("logged_in") else url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    ip = client_ip()
    failures, wait_sec = get_login_state(ip)
    need_captcha = failures >= CAPTCHA_THRESHOLD
    if need_captcha and not session.get("_captcha_q"):
        _new_captcha()
    if request.method == "POST":
        if wait_sec > 0:
            flash(f"Quá nhiều lần đăng nhập sai. Vui lòng thử lại sau {wait_sec} giây.", "danger")
            return render_template("login.html", need_captcha=True, captcha_q=session.get("_captcha_q")), 429
        if need_captcha and request.form.get("captcha", "").strip() != session.get("_captcha_a"):
            _new_captcha()
            flash("Mã CAPTCHA không đúng.", "danger")
            return render_template("login.html", need_captcha=True, captcha_q=session.get("_captcha_q")), 400
        company_code = request.form.get("company_code", "default").strip() or "default"
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        comp, user = get_company(company_code), get_user(username, company_code)
        if comp and comp["active"] and user and user["active"] and check_password_hash(user["password_hash"], password):
            clear_login_failures(ip)
            session.pop("_captcha_q", None)
            session.pop("_captcha_a", None)
            if user["mfa_enabled"] and user["mfa_secret"]:
                session.update(pending_2fa_user=user["username"], pending_2fa_company=user["company_code"], pending_2fa_expires=time.time() + 300)
                return redirect(url_for("verify_2fa"))
            return _complete_login(user)
        new_fail = record_login_failure(ip)
        log_audit("login_failed", username or "-", company_code, ip)
        if new_fail >= CAPTCHA_THRESHOLD:
            _new_captcha()
        flash("Mã doanh nghiệp, tên đăng nhập hoặc mật khẩu không chính xác.", "danger")
        return render_template("login.html", need_captcha=new_fail >= CAPTCHA_THRESHOLD, captcha_q=session.get("_captcha_q"))
    return render_template("login.html", need_captcha=need_captcha, captcha_q=session.get("_captcha_q"))


@app.route("/2fa", methods=["GET", "POST"])
def verify_2fa():
    username, company_code, expires = session.get("pending_2fa_user"), session.get("pending_2fa_company"), float(session.get("pending_2fa_expires") or 0)
    if not username or not company_code or time.time() > expires:
        for k in ("pending_2fa_user", "pending_2fa_company", "pending_2fa_expires"):
            session.pop(k, None)
        if username:
            flash("Phiên xác thực 2FA đã hết hạn. Vui lòng đăng nhập lại.", "warning")
        return redirect(url_for("login"))
    user = get_user(username, company_code)
    if not user or not user["active"]:
        session.clear()
        return redirect(url_for("login"))
    rate_key = f"2fa:{client_ip()}:{username}"
    _, wait_sec = get_login_state(rate_key)
    if wait_sec > 0:
        session.clear()
        flash(f"Nhập sai mã 2FA quá nhiều lần. Vui lòng thử lại sau {wait_sec} giây.", "danger")
        return redirect(url_for("login"))
    if request.method == "POST":
        code, recovery = request.form.get("otp", "").strip(), request.form.get("recovery_code", "").strip()
        step = verify_totp(user["mfa_secret"], code, last_step=user["last_totp_step"]) if code else False
        if step is not False:
            clear_login_failures(rate_key)
            with get_db_connection() as conn:
                conn.execute("UPDATE users SET last_totp_step = ? WHERE username = ?", (int(step), username))
            return _complete_login(user)
        if recovery and consume_recovery_code(username, recovery):
            clear_login_failures(rate_key)
            return _complete_login(user)
        fails = record_login_failure(rate_key)
        log_audit("2fa_failed", username, company_code, client_ip())
        if fails >= 5:
            session.clear()
            flash("Đã nhập sai mã 2FA quá 5 lần. Tài khoản tạm khóa xác thực 5 phút.", "danger")
            return redirect(url_for("login"))
        flash("Mã xác thực 2FA hoặc mã khôi phục không hợp lệ.", "danger")
    return render_template("two_factor.html", username=username, company_code=company_code)


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        company_code = request.form.get("company_code", "default").strip() or "default"
        username, recovery, new_pw = request.form.get("username", "").strip(), request.form.get("recovery_code", "").strip(), request.form.get("new_password", "")
        user = get_user(username, company_code)
        if not user or not user["mfa_enabled"] or not consume_recovery_code(username, recovery):
            flash("Thông tin tài khoản hoặc mã khôi phục 2FA không hợp lệ.", "danger")
        elif not valid_password(new_pw):
            flash("Mật khẩu mới tối thiểu 8 ký tự, gồm chữ và số.", "danger")
        else:
            with get_db_connection() as conn:
                conn.execute("UPDATE users SET password_hash = ?, must_change_password = 0 WHERE username = ?", (generate_password_hash(new_pw), username))
            revoke_all_sessions(username)
            log_audit("password_recovered", username, company_code, client_ip())
            flash("Khôi phục mật khẩu thành công. Hãy đăng nhập lại.", "success")
            return redirect(url_for("login"))
    return render_template("forgot_password.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    if session.get("sid"):
        revoke_session(session["sid"], session.get("username"))
    log_audit("logout", session.get("username"), session.get("company_code"), client_ip())
    session.clear()
    return redirect(url_for("login"))


@app.route("/profile")
@login_required
def profile_page():
    user = get_user(session.get("username"), session.get("company_code"))
    my_count = sum(1 for x in load_history(session.get("company_code")) if x.get("operator") == user["username"])
    return render_template("profile.html", user=user, my_count=my_count)


@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        cur_pw, new_pw, conf_pw = request.form.get("current_password", ""), request.form.get("new_password", ""), request.form.get("confirm_password", "")
        user = get_user(session.get("username"), session.get("company_code"))
        if not user or not check_password_hash(user["password_hash"], cur_pw):
            flash("Mật khẩu hiện tại không chính xác.", "danger")
        elif not valid_password(new_pw):
            flash("Mật khẩu mới phải có ít nhất 8 ký tự, gồm cả chữ và số.", "danger")
        elif new_pw != conf_pw:
            flash("Xác nhận mật khẩu mới không khớp.", "danger")
        elif check_password_hash(user["password_hash"], new_pw):
            flash("Mật khẩu mới phải khác mật khẩu hiện tại.", "warning")
        else:
            with get_db_connection() as conn:
                conn.execute("UPDATE users SET password_hash = ?, must_change_password = 0 WHERE username = ?", (generate_password_hash(new_pw), user["username"]))
            revoke_all_sessions(user["username"])
            log_audit("password_changed", user["username"], user["company_code"], client_ip())
            session.clear()
            flash("Đổi mật khẩu thành công. Hãy đăng nhập lại bằng mật khẩu mới.", "success")
            return redirect(url_for("login"))
    return render_template("change_password.html")


@app.route("/security/2fa", methods=["GET", "POST"])
@login_required
def setup_2fa():
    user = get_user(session.get("username"), session.get("company_code"))
    new_recovery = None
    if request.method == "POST":
        action = request.form.get("action")
        if action == "enable":
            secret_b32, otp, pw = session.get("_pending_totp_secret"), request.form.get("otp", ""), request.form.get("password", "")
            if not check_password_hash(user["password_hash"], pw):
                flash("Mật khẩu xác nhận không đúng.", "danger")
            else:
                step = verify_totp(secret_b32, otp) if secret_b32 else False
                if step is False:
                    flash("Mã OTP 6 số chưa đúng. Hãy thử lại.", "danger")
                else:
                    plain_codes, hashes_json = generate_recovery_codes()
                    with get_db_connection() as conn:
                        conn.execute("UPDATE users SET mfa_enabled = 1, mfa_secret = ?, recovery_hashes_json = ?, last_totp_step = ? WHERE username = ?", (secret_b32, hashes_json, int(step), user["username"]))
                    session.pop("_pending_totp_secret", None)
                    new_recovery = plain_codes
                    log_audit("2fa_enabled", user["username"], user["company_code"], client_ip())
                    flash("Đã bật xác thực hai yếu tố (2FA). Hãy lưu các mã khôi phục bên dưới!", "success")
                    user = get_user(user["username"], user["company_code"])
        elif action == "disable":
            if not check_password_hash(user["password_hash"], request.form.get("password", "")):
                flash("Mật khẩu xác nhận không đúng.", "danger")
            else:
                with get_db_connection() as conn:
                    conn.execute("UPDATE users SET mfa_enabled = 0, mfa_secret = NULL, recovery_hashes_json = NULL WHERE username = ?", (user["username"],))
                log_audit("2fa_disabled", user["username"], user["company_code"], client_ip())
                flash("Đã tắt xác thực 2FA.", "warning")
                user = get_user(user["username"], user["company_code"])
    pending_secret = otpauth_uri = None
    if not user["mfa_enabled"]:
        pending_secret = session.get("_pending_totp_secret") or generate_totp_secret()
        session["_pending_totp_secret"] = pending_secret
        otpauth_uri = f"otpauth://totp/FactoryEye:{user['username']}?secret={pending_secret}&issuer=FactoryEyeAI"
    return render_template("setup_2fa.html", user=user, pending_secret=pending_secret, otpauth_uri=otpauth_uri, new_recovery=new_recovery)


@app.route("/devices", methods=["GET", "POST"])
@login_required
def devices_page():
    username = session.get("username")
    if request.method == "POST":
        action = request.form.get("action")
        if action == "revoke":
            revoke_session(request.form.get("session_id"), username)
            flash("Đã thu hồi phiên đăng nhập.", "success")
        elif action == "revoke_all":
            revoke_all_sessions(username)
            session.clear()
            flash("Đã đăng xuất khỏi tất cả thiết bị.", "success")
            return redirect(url_for("login"))
        return redirect(url_for("devices_page"))
    with get_db_connection() as conn:
        sessions = conn.execute("SELECT * FROM user_sessions WHERE username = ? ORDER BY created_at DESC LIMIT 30", (username,)).fetchall()
    return render_template("devices.html", sessions=sessions, current_sid=session.get("sid"))


@app.route("/dashboard")
@login_required
def dashboard():
    comp = session.get("company_code", "default")
    history = load_history(comp)
    stats = compute_stats(history)
    cfg = get_settings(comp)
    return render_template("dashboard.html", stats=stats, recent=history[:6], model_ready=model is not None, model_error=model_error, default_roi=cfg.get("camera_roi", "0,0,1,1"))


@app.route("/camera")
@role_required("sysadmin", "company_admin", "qc_staff")
def camera():
    cfg = get_settings(session.get("company_code", "default"))
    return render_template("camera.html", model_ready=model is not None, model_error=model_error, default_roi=cfg.get("camera_roi", "0,0,1,1"))


def _parse_camera_roi(raw_roi):
    if not raw_roi:
        return None
    try:
        parts = tuple(map(float, raw_roi.split(",")))
        if len(parts) == 4 and 0 <= parts[0] < parts[2] <= 1 and 0 <= parts[1] < parts[3] <= 1:
            return parts
    except ValueError:
        pass
    return None


@app.route("/camera/detect", methods=["POST"])
@role_required("sysadmin", "company_admin", "qc_staff")
def camera_detect():
    if model is None:
        return jsonify({"error": model_error or "Model chưa được nạp."}), 503
    file = request.files.get("frame")
    if not file:
        return jsonify({"error": "Không nhận được khung hình."}), 400
    roi = _parse_camera_roi(request.form.get("roi"))
    try:
        return jsonify(model.analyze_frame_bytes(file.read(), roi=roi))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "Không thể phân tích khung hình."}), 500


@app.route("/camera/save", methods=["POST"])
@role_required("sysadmin", "company_admin", "qc_staff")
def camera_save():
    if model is None:
        return jsonify({"error": model_error or "Model chưa được nạp."}), 503
    file = request.files.get("frame")
    if not file:
        return jsonify({"error": "Không nhận được khung hình."}), 400
    roi = _parse_camera_roi(request.form.get("roi"))
    comp, unique = session.get("company_code", "default"), uuid.uuid4().hex[:10]
    try:
        t0 = time.perf_counter()
        detections = model.analyze_frame_bytes(file.read(), roi=roi)["detections"]
        if not detections:
            return jsonify({"error": "Không phát hiện trái cây để lưu."}), 422
        good = sum(1 for d in detections if d["condition"] == "tuoi")
        bad = sum(1 for d in detections if d["condition"] == "hong")
        status = "Không đạt" if bad > 0 else "Đạt"
        top = max(detections, key=lambda d: d["confidence"])
        record = {
            "id": unique, "time": datetime.now().strftime("%d/%m/%Y %H:%M"), "status": status,
            "count": len(detections), "good": good, "bad": bad, "unknown": len(detections) - good - bad,
            "main_label": top["label"], "confidence": top["confidence"],
            "processing_ms": round((time.perf_counter() - t0) * 1000, 1),
            "model_version": "YOLOv8s + MobileNetV3-Small",
            "detections": [{k: d[k] for k in ("label", "confidence", "yolo_confidence", "condition_confidence")} for d in detections],
            "type": "camera", "operator": session.get("username", "-"),
        }
        prepend_history(record, comp)
        threshold = float(get_settings(comp).get("alert_defect_threshold", 20))
        if (bad / len(detections)) * 100 > threshold:
            create_alert(comp, "danger", "Tỷ lệ sản phẩm hỏng vượt ngưỡng", f"Phiên camera {unique}: {bad}/{len(detections)} hỏng.")
        return jsonify(record)
    except Exception:
        return jsonify({"error": "Không thể lưu kết quả."}), 500


@app.route("/inspect-video/cancel/<task_id>", methods=["POST"])
@role_required("sysadmin", "company_admin", "qc_staff")
def cancel_inspect_video(task_id):
    with VIDEO_TASKS_LOCK:
        if task_id in VIDEO_TASKS:
            VIDEO_TASKS[task_id]["cancel"] = True
    return jsonify({"ok": True})


@app.route("/inspect-video", methods=["GET", "POST"])
@role_required("sysadmin", "company_admin", "qc_staff")
def inspect_video():
    if request.method == "POST":
        file = request.files.get("video")
        if not file or file.filename == "":
            return jsonify({"error": "Vui lòng chọn video cần kiểm tra."}), 400
        if not allowed_video(file.filename) or not valid_video_magic(file.stream):
            return jsonify({"error": "Tệp video không hợp lệ (hỗ trợ MP4, MOV, AVI, MKV)."}), 400
        if model is None:
            return jsonify({"error": model_error or "Model chưa được nạp."}), 503
        axis = request.form.get("axis", "auto")
        if axis not in ("auto", "x", "y"):
            axis = "auto"
        fast_mode = request.form.get("mode", "fast") != "accurate"
        try:
            position = min(0.9, max(0.1, float(request.form.get("position", "0.5"))))
        except ValueError:
            position = 0.5
        comp, unique = session.get("company_code", "default"), uuid.uuid4().hex[:10]
        raw_tid = str(request.form.get("task_id") or "").strip()
        task_id = raw_tid if (raw_tid and raw_tid.isalnum() and len(raw_tid) <= 32) else unique
        safe_name = secure_filename(file.filename) or "video.mp4"
        input_name, output_name = f"{unique}_{safe_name}", f"analyzed_{unique}.mp4"
        input_path, output_path = os.path.join(VIDEO_UPLOAD_DIR, input_name), os.path.join(VIDEO_RESULT_DIR, output_name)
        file.save(input_path)
        with VIDEO_TASKS_LOCK:
            VIDEO_TASKS[task_id] = {"cancel": False}
        try:
            t0 = time.perf_counter()
            info = model.analyze_video(
                input_path, output_path, profile_name=safe_name, axis=axis, position=position,
                fast_mode=fast_mode, should_stop=lambda: VIDEO_TASKS.get(task_id, {}).get("cancel", False),
            )
            if info["frames"] == 0:
                return jsonify({"error": "Video không có khung hình để xử lý."}), 400
            status, summary = ("Không đạt" if info["bad"] > 0 else "Đạt"), info["summary"]
            record = {
                "id": unique, "time": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "original": f"uploads/videos/{input_name}", "result": f"results/videos/{output_name}",
                "status": status, "count": info["count"],
                "main_label": summary[0]["label"] if summary else "Không có sản phẩm qua vạch",
                "confidence": 0, "detections": summary, "type": "video",
                "frames": info["frames"], "good": info["good"], "bad": info["bad"], "unknown": info.get("unknown", 0),
                "processing_sec": round(time.perf_counter() - t0, 2),
                "model_version": "YOLOv8s + MobileNetV3-Small + ByteTrack",
                "playable": info.get("playable", True), "operator": session.get("username", "-"),
            }
            prepend_history(record, comp)
            create_alert(comp, "info" if status == "Đạt" else "danger", "Hoàn thành phân tích video", f"{safe_name}: {info['count']} sản phẩm (Tươi {info['good']}, Hỏng {info['bad']}).")
            return jsonify(record)
        except InterruptedError:
            for p in (input_path, output_path):
                if os.path.isfile(p):
                    try:
                        os.remove(p)
                    except OSError:
                        pass
            return jsonify({"cancelled": True, "error": "Đã dừng kiểm tra video giữa chừng."}), 499
        except Exception:
            create_alert(comp, "danger", "Lỗi phân tích video", f"Không thể xử lý video {safe_name}.")
            return jsonify({"error": "Không thể phân tích video."}), 500
        finally:
            with VIDEO_TASKS_LOCK:
                VIDEO_TASKS.pop(task_id, None)
    return render_template("inspect_video.html", model_ready=model is not None, model_error=model_error)


@app.route("/history")
@login_required
def history_page():
    comp = session.get("company_code", "default")
    q, sf, tf = request.args.get("q", "").strip().lower(), request.args.get("status", "").strip(), request.args.get("type", "").strip()
    items = load_history(comp)
    if q:
        items = [x for x in items if q in str(x.get("main_label", "")).lower() or q in str(x.get("id", "")).lower()]
    if sf in ("Đạt", "Không đạt"):
        items = [x for x in items if x.get("status") == sf]
    if tf in ("video", "camera"):
        items = [x for x in items if x.get("type") == tf]
    return render_template("history.html", history=items, q=request.args.get("q", ""), status_filter=sf, type_filter=tf)


@app.route("/reports")
@login_required
def reports_page():
    comp, period = session.get("company_code", "default"), request.args.get("period", "all")
    history, now, filtered = load_history(comp), datetime.now(), []
    for item in history:
        if period == "all":
            filtered.append(item)
            continue
        try:
            days = (now - datetime.strptime(item.get("time", ""), "%d/%m/%Y %H:%M")).days
            if (period == "day" and days < 1) or (period == "week" and days < 7) or (period == "month" and days < 30):
                filtered.append(item)
        except ValueError:
            filtered.append(item)
    return render_template("reports.html", history=filtered, stats=compute_stats(filtered), period=period)


@app.route("/history/export.csv")
@login_required
def export_history_csv():
    items = load_history(session.get("company_code", "default"))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["ID", "Loại", "Sản phẩm chính", "Thời gian", "Số lượng", "Tươi", "Hỏng", "Chưa rõ", "Trạng thái"])
    for i in items:
        w.writerow([csv_safe_cell(i.get(k, "")) for k in ("id", "type", "main_label", "time", "count", "good", "bad", "unknown", "status")])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=factoryeye_report.csv"})


@app.route("/history/export.xls")
@login_required
def export_history_excel():
    items = load_history(session.get("company_code", "default"))
    rows_xml = ["<Row>" + "".join(f"<Cell><Data ss:Type='String'>{csv_safe_cell(h)}</Data></Cell>" for h in ("ID", "Loại", "Sản phẩm chính", "Thời gian", "Số lượng", "Tươi", "Hỏng", "Trạng thái")) + "</Row>"]
    for i in items:
        rows_xml.append("<Row>" + "".join(f"<Cell><Data ss:Type='String'>{csv_safe_cell(i.get(k, ''))}</Data></Cell>" for k in ("id", "type", "main_label", "time", "count", "good", "bad", "status")) + "</Row>")
    xml = '<?xml version="1.0" encoding="UTF-8"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="BaoCao"><Table>' + "".join(rows_xml) + "</Table></Worksheet></Workbook>"
    return Response(xml, mimetype="application/vnd.ms-excel; charset=utf-8", headers={"Content-Disposition": "attachment; filename=factoryeye_report.xls"})


@app.route("/history/export.json")
@login_required
def export_history_json():
    items = load_history(session.get("company_code", "default"))
    return Response(json.dumps(items, ensure_ascii=False, indent=2), mimetype="application/json; charset=utf-8", headers={"Content-Disposition": "attachment; filename=factoryeye_report.json"})


@app.route("/history/delete/<record_id>", methods=["POST"])
@role_required("sysadmin", "company_admin", "qc_staff")
def delete_history_item(record_id):
    comp = session.get("company_code", "default")
    history, new_history, deleted = load_history(comp), [], None
    for item in history:
        if str(item.get("id")) == str(record_id) and deleted is None:
            deleted = item
        else:
            new_history.append(item)
    if deleted:
        remove_record_files(deleted)
        save_history(new_history, comp)
        flash("Đã xóa lượt kiểm tra thành công!", "success")
    return redirect(url_for("history_page"))


@app.route("/history/clear", methods=["POST"])
@role_required("sysadmin", "company_admin")
def clear_history():
    comp = session.get("company_code", "default")
    for item in load_history(comp):
        remove_record_files(item)
    save_history([], comp)
    flash("Đã làm mới toàn bộ dữ liệu kiểm tra!", "success")
    return redirect(url_for("history_page"))


@app.route("/alerts", methods=["GET", "POST"])
@login_required
def alerts_page():
    comp = session.get("company_code", "default")
    if request.method == "POST":
        with get_db_connection() as conn:
            if request.form.get("action") == "read_all":
                conn.execute("UPDATE alerts SET is_read = 1 WHERE company_code = ?", (comp,))
            elif request.form.get("action") == "read_one":
                conn.execute("UPDATE alerts SET is_read = 1 WHERE id = ? AND company_code = ?", (request.form.get("alert_id"), comp))
        return redirect(url_for("alerts_page"))
    level = request.args.get("level", "")
    with get_db_connection() as conn:
        items = conn.execute(
            "SELECT * FROM alerts WHERE company_code = ?" + (" AND level = ?" if level in ("info", "warning", "danger") else "") + " ORDER BY id DESC LIMIT 100",
            (comp, level) if level in ("info", "warning", "danger") else (comp,),
        ).fetchall()
    return render_template("alerts.html", alerts=items, level_filter=level)


@app.route("/users", methods=["GET", "POST"])
@role_required("sysadmin", "company_admin")
def users_page():
    my_role, my_comp = session.get("role"), session.get("company_code", "default")
    if request.method == "POST":
        action = request.form.get("action")
        if action == "create_company" and my_role == "sysadmin":
            code, name = request.form.get("code", "").strip().lower(), request.form.get("name", "").strip()
            if code and name and code.replace("-", "").replace("_", "").isalnum() and not get_company(code):
                with get_db_connection() as conn:
                    conn.execute("INSERT INTO companies(code, name, active) VALUES (?, ?, 1)", (code, name))
                flash(f"Đã tạo doanh nghiệp '{name}'.", "success")
        elif action == "create":
            u, p, role = request.form.get("username", "").strip(), request.form.get("password", ""), request.form.get("role", "supervisor")
            target_comp = request.form.get("company_code", my_comp) if my_role == "sysadmin" else my_comp
            allowed = ROLES if my_role == "sysadmin" else ("qc_staff", "supervisor")
            if role in allowed and len(u) >= 3 and u.replace("_", "").replace("-", "").isalnum() and valid_password(p) and not get_user(u):
                with get_db_connection() as conn:
                    conn.execute("INSERT INTO users(username, company_code, password_hash, role, active, must_change_password) VALUES (?, ?, ?, ?, 1, 0)", (u, target_comp, generate_password_hash(p), role))
                flash(f"Đã tạo tài khoản '{u}'.", "success")
            else:
                flash("Thông tin tài khoản không hợp lệ hoặc đã tồn tại.", "danger")
        elif action in ("toggle", "delete"):
            target = request.form.get("username", "").strip()
            u = get_user(target) if target != session.get("username") else None
            if u and (my_role == "sysadmin" or u["company_code"] == my_comp):
                with get_db_connection() as conn:
                    if action == "toggle":
                        ns = 0 if u["active"] else 1
                        conn.execute("UPDATE users SET active = ? WHERE username = ?", (ns, target))
                        if ns == 0:
                            revoke_all_sessions(target)
                    else:
                        conn.execute("DELETE FROM users WHERE username = ?", (target,))
                        revoke_all_sessions(target)
                flash(f"Đã cập nhật tài khoản '{target}'.", "success")
        return redirect(url_for("users_page"))
    with get_db_connection() as conn:
        users = conn.execute("SELECT * FROM users" + ("" if my_role == "sysadmin" else " WHERE company_code = ?") + " ORDER BY created_at", () if my_role == "sysadmin" else (my_comp,)).fetchall()
        companies = conn.execute("SELECT * FROM companies" + ("" if my_role == "sysadmin" else " WHERE code = ?") + " ORDER BY created_at", () if my_role == "sysadmin" else (my_comp,)).fetchall()
    return render_template("users.html", users=users, companies=companies, my_role=my_role)


@app.route("/settings", methods=["GET", "POST"])
@role_required("sysadmin", "company_admin")
def settings_page():
    comp = session.get("company_code", "default")
    if request.method == "POST":
        if request.form.get("action") == "backup_db" and session.get("role") == "sysadmin":
            return send_file(DB_FILE, as_attachment=True, download_name=f"factoryeye_{datetime.now().strftime('%Y%m%d_%H%M')}.db")
        for key in ("alert_defect_threshold", "retention_days", "camera_roi", "line_axis", "line_position"):
            if key in request.form:
                save_setting(comp, key, request.form[key].strip())
        if request.form.get("company_name", "").strip():
            with get_db_connection() as conn:
                conn.execute("UPDATE companies SET name = ? WHERE code = ?", (request.form["company_name"].strip(), comp))
        flash("Đã lưu cài đặt hệ thống.", "success")
        return redirect(url_for("settings_page"))
    return render_template("settings.html", cfg=get_settings(comp))


# ==============================================================================
# 6. REST API MOBILE (CHO 04_Mobile_App - CHỈ ĐỌC BÁO CÁO & CẢNH BÁO)
# ==============================================================================
def _issue_mobile_tokens(username, company_code):
    access, refresh, now = secrets.token_urlsafe(32), secrets.token_urlsafe(32), datetime.now()
    with get_db_connection() as conn:
        for tok, kind, exp in ((access, "access", (now + timedelta(minutes=30)).isoformat()), (refresh, "refresh", (now + timedelta(days=7)).isoformat())):
            conn.execute("INSERT INTO mobile_tokens(token_id, token_hash, token_type, username, company_code, expires_at, revoked) VALUES (?, ?, ?, ?, ?, ?, 0)", (uuid.uuid4().hex[:12], hashlib.sha256(tok.encode("ascii")).hexdigest(), kind, username, company_code, exp))
    return access, refresh


def _auth_mobile():
    # [CHE KHI CHỤP HỒ SƠ] Xác thực Bearer Token từ Header Authorization
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    th = hashlib.sha256(auth[7:].strip().encode("ascii")).hexdigest()
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM mobile_tokens WHERE token_hash = ? AND token_type = 'access' AND revoked = 0", (th,)).fetchone()
    if not row or datetime.fromisoformat(row["expires_at"]) < datetime.now():
        return None
    user = get_user(row["username"], row["company_code"])
    return user if (user and user["active"]) else None


@app.route("/api/mobile/auth/login", methods=["POST"])
def mobile_login():
    data = request.get_json(silent=True) or {}
    comp_code, username, password, otp = str(data.get("company", "default")).strip() or "default", str(data.get("username", "")).strip(), str(data.get("password", "")), str(data.get("otp", "")).strip()
    comp, user = get_company(comp_code), get_user(username, comp_code)
    if not comp or not comp["active"] or not user or not user["active"] or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "invalid_credentials"}), 401
    if user["mfa_enabled"]:
        step = verify_totp(user["mfa_secret"], otp, last_step=user["last_totp_step"])
        if step is False:
            return jsonify({"error": "invalid_otp"}), 401
        with get_db_connection() as conn:
            conn.execute("UPDATE users SET last_totp_step = ? WHERE username = ?", (int(step), user["username"]))
    access, refresh = _issue_mobile_tokens(user["username"], user["company_code"])
    return jsonify({"access_token": access, "refresh_token": refresh, "user": {"username": user["username"], "company": user["company_code"], "role": user["role"], "mfa_enabled": bool(user["mfa_enabled"])}})


@app.route("/api/mobile/change-password", methods=["POST"])
def mobile_change_password():
    user = _auth_mobile()
    if not user:
        return jsonify({"error": "unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    cur_pw = str(data.get("current_password", ""))
    new_pw = str(data.get("new_password", ""))
    if not check_password_hash(user["password_hash"], cur_pw):
        return jsonify({"error": "invalid_current_password"}), 400
    if not valid_password(new_pw):
        return jsonify({"error": "weak_password"}), 400
    with get_db_connection() as conn:
        conn.execute("UPDATE users SET password_hash = ?, must_change_password = 0 WHERE username = ?", (generate_password_hash(new_pw), user["username"]))
        conn.execute("UPDATE mobile_tokens SET revoked = 1 WHERE username = ?", (user["username"],))
    return ("", 204)


@app.route("/api/mobile/auth/refresh", methods=["POST"])
def mobile_refresh():
    th = hashlib.sha256(str((request.get_json(silent=True) or {}).get("refresh_token", "")).strip().encode("ascii")).hexdigest()
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM mobile_tokens WHERE token_hash = ? AND token_type = 'refresh' AND revoked = 0", (th,)).fetchone()
        if not row or datetime.fromisoformat(row["expires_at"]) < datetime.now():
            return jsonify({"error": "unauthorized"}), 401
        conn.execute("UPDATE mobile_tokens SET revoked = 1 WHERE token_id = ?", (row["token_id"],))
    access, refresh = _issue_mobile_tokens(row["username"], row["company_code"])
    return jsonify({"access_token": access, "refresh_token": refresh})


@app.route("/api/mobile/auth/logout", methods=["POST"])
def mobile_logout():
    raw = str((request.get_json(silent=True) or {}).get("refresh_token", "")).strip()
    if raw:
        with get_db_connection() as conn:
            conn.execute("UPDATE mobile_tokens SET revoked = 1 WHERE token_hash = ?", (hashlib.sha256(raw.encode("ascii")).hexdigest(),))
    return ("", 204)


@app.route("/api/mobile/dashboard", methods=["GET"])
def mobile_dashboard():
    user = _auth_mobile()
    if not user:
        return jsonify({"error": "unauthorized"}), 401
    history = load_history(user["company_code"])
    return jsonify({"stats": compute_stats(history), "recent": history[:10]})


@app.route("/api/mobile/reports", methods=["GET"])
def mobile_reports():
    user = _auth_mobile()
    if not user:
        return jsonify({"error": "unauthorized"}), 401
    return jsonify({"items": load_history(user["company_code"])[:50]})


@app.route("/api/mobile/alerts", methods=["GET"])
def mobile_alerts():
    user = _auth_mobile()
    if not user:
        return jsonify({"error": "unauthorized"}), 401
    with get_db_connection() as conn:
        rows = conn.execute("SELECT id, level, title, message, is_read, created_at FROM alerts WHERE company_code = ? ORDER BY id DESC LIMIT 30", (user["company_code"],)).fetchall()
    return jsonify({"items": [dict(r) for r in rows]})


@app.route("/api/mobile/system", methods=["GET"])
def mobile_system():
    user = _auth_mobile()
    if not user:
        return jsonify({"error": "unauthorized"}), 401
    return jsonify({"hardware": get_hardware_status(), "model_loaded": model is not None})


def _run_https_server(host, port):
    """Chạy WSGI HTTPS đa luồng, thực hiện TLS handshake trong worker thread để không treo accept()."""
    import socket
    from werkzeug.serving import ThreadedWSGIServer, generate_adhoc_ssl_context

    class ThreadedHTTPSWSGIServer(ThreadedWSGIServer):
        def __init__(self, bind_host, bind_port, wsgi_app, ssl_ctx):
            super().__init__(bind_host, bind_port, wsgi_app, ssl_context=None)
            self.ssl_context = ssl_ctx

        def process_request_thread(self, request, client_address):
            try:
                request.settimeout(5.0)
                tls_sock = self.ssl_context.wrap_socket(request, server_side=True)
                tls_sock.settimeout(None)
            except Exception:
                try:
                    request.close()
                except OSError:
                    pass
                return
            super().process_request_thread(tls_sock, client_address)

    ssl_ctx = generate_adhoc_ssl_context()
    server = ThreadedHTTPSWSGIServer(host, port, app, ssl_ctx)
    print(f"[FactoryEye] HTTPS đang chạy tại https://127.0.0.1:{port}", flush=True)
    if host == "0.0.0.0":
        try:
            for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
                if not ip.startswith("127."):
                    print(f"[FactoryEye] Mở trên iPhone (cùng Wi-Fi): https://{ip}:{port}", flush=True)
        except OSError:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--https", action="store_true")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=5000)
    cli_args, _ = parser.parse_known_args()
    bind_host = cli_args.host or ("0.0.0.0" if cli_args.https else "127.0.0.1")
    if cli_args.https:
        _run_https_server(bind_host, cli_args.port)
    else:
        app.run(host=bind_host, port=cli_args.port, debug=(os.environ.get("FLASK_DEBUG") == "1"), use_reloader=False)

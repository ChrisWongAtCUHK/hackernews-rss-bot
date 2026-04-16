import os
import sys
import time
import requests
import html
import threading
import json
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, HTTPServer
from huggingface_hub import InferenceClient


# --- 1. Web 伺服器邏輯 ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")

    def do_POST(self):
        content_length = int(self.headers["Content-Length"])
        post_data = self.rfile.read(content_length)
        try:
            update = json.loads(post_data.decode("utf-8"))
            if "callback_query" in update:
                callback_id = update["callback_query"]["id"]
                callback_data = update["callback_query"]["data"]
                if callback_data == "refresh_news":
                    print("🚀 收到手動更新指令！執行中...", flush=True)
                    self.answer_callback(callback_id, "正在為您抓取最新新聞...")
                    threading.Thread(target=run_tech_daily).start()
            self.send_response(200)
            self.end_headers()
        except Exception as e:
            print(f"❌ Webhook 處理失敗: {e}")
            self.send_response(500)
            self.end_headers()

    def answer_callback(self, callback_id, text):
        token = os.getenv("TELEGRAM_TOKEN", "").strip()
        # 修正網址：加上 api.
        url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
        requests.post(
            url, json={"callback_query_id": callback_id, "text": text}, timeout=10
        )


def run_health_server():
    server = HTTPServer(("0.0.0.0", 7860), HealthCheckHandler)
    print("✅ 健康檢查伺服器已啟動於 7860 端口", flush=True)
    server.serve_forever()


# --- 2. 機器人核心邏輯 ---
def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    url = f"https://api.telegram.org/bot{token}/sendMessage"

    keyboard = {
        "inline_keyboard": [
            [
                {"text": "🔄 立即更新", "callback_data": "refresh_news"},
                {"text": "🌐 開啟 Hacker News", "url": "https://news.ycombinator.com"},
            ]
        ]
    }

    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "reply_markup": json.dumps(keyboard),
    }

    try:
        r = requests.post(url, json=payload, timeout=10)
        print(f"Telegram 回應: {r.json().get('description', 'OK')}", flush=True)
    except Exception as e:
        print(f"❌ 通訊失敗: {e}", flush=True)


def run_tech_daily():
    print("--- [階段 1] 準備獲取新聞 ---", flush=True)
    hf_token = os.getenv("HF_TOKEN")
    client = InferenceClient(model="Qwen/Qwen2.5-7B-Instruct", token=hf_token)

    titles = []
    rss_url = "https://news.ycombinator.com/rss"

    try:
        print("--- [階段 2] 請求 RSS 內容 ---", flush=True)
        headers = {"User-Agent": "Mozilla/5.0"}
        r = requests.get(rss_url, headers=headers, timeout=20)
        r.raise_for_status()

        root = ET.fromstring(r.text)
        for item in root.findall(".//item")[:15]:
            title_text = item.find("title").text
            link_text = item.find("link").text
            titles.append(f"- {title_text} ({link_text})")
        print(f"✅ 成功獲取 {len(titles)} 條新聞", flush=True)
    except Exception as e:
        print(f"❌ 獲取 RSS 失敗: {e}", flush=True)
        return

    if not titles:
        return

    news_list = "\n".join(titles)
    ai_prompt = f"請挑選 3 條最值得關注的新聞並用繁體中文總結：\n{news_list}"

    try:
        ai_completion = client.chat_completion(
            messages=[{"role": "user", "content": ai_prompt}], max_tokens=500
        )
        # 修正存取邏輯
        if isinstance(ai_completion, list):
            content = ai_completion[0].get("message", {}).get("content", "")
        else:
            content = ai_completion.choices[0].message.content

        safe_content = html.escape(content)
        final_msg = f"📰 <b>OpenClaw 科技日報</b>\n\n{safe_content}"
        send_telegram(final_msg)
        print("✅ 任務執行成功！", flush=True)
    except Exception as e:
        print(f"❌ AI 處理失敗: {e}", flush=True)


# --- 3. 入口點 ---
if __name__ == "__main__":
    print("===== 🚀 程式已進入入口點 =====", flush=True)

    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    space_url = "https://chriswongatcuhk-openclaw-bot.hf.space"

    # 修正網址：加上 api.
    try:
        requests.get(
            f"https://api.telegram.org/bot{token}/setWebhook?url={space_url}",
            timeout=10,
        )
        print("📡 Webhook 註冊指令已發送", flush=True)
    except:
        pass

    threading.Thread(target=run_health_server, daemon=True).start()

    try:
        send_telegram("🚀 OpenClaw AI 機器人已在雲端啟動！")
    except Exception as e:
        print(f"⚠️ Telegram 初始啟動訊息發送失敗: {e}", flush=True)

    while True:
        print(f"--- 📅 任務開始時間: {time.ctime()} ---", flush=True)
        try:
            run_tech_daily()
        except Exception as e:
            print(f"❌ 執行異常: {e}", flush=True)

        print("😴 進入等待（8 小時）...", flush=True)
        time.sleep(28800)

import os
import sys
import time
from xmlrpc import client
from click import prompt
import requests
import html
import threading
import json
import xml.etree.ElementTree as ET  # 解析 RSS 用
from http.server import BaseHTTPRequestHandler, HTTPServer

from huggingface_hub import InferenceClient


# 1. 定義一個極簡的 Web 伺服器，讓 Spaces 認為程式已啟動
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")


class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # 保持健康檢查功能
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")

    def do_POST(self):
        # 1. 讀取 Telegram 傳來的 JSON 資料
        content_length = int(self.headers["Content-Length"])
        post_data = self.rfile.read(content_length)

        try:
            update = json.loads(post_data.decode("utf-8"))

            # 2. 檢查是否為按鈕點擊 (callback_query)
            if "callback_query" in update:
                callback_id = update["callback_query"]["id"]
                callback_data = update["callback_query"]["data"]

                if callback_data == "refresh_news":
                    print("🚀 收到手動更新指令！執行中...")

                    # 3. 告訴 Telegram 收到指令了 (這會讓手機上的 Loading... 消失)
                    self.answer_callback(callback_id, "正在為您抓取最新新聞...")

                    # 4. 非同步執行更新，避免阻塞 Webhook 回應
                    threading.Thread(target=run_tech_daily).start()

            # 必須回傳 200 給 Telegram
            self.send_response(200)
            self.end_headers()

        except Exception as e:
            print(f"❌ Webhook 處理失敗: {e}")
            self.send_response(500)
            self.end_headers()

    def answer_callback(self, callback_id, text):
        # 呼叫 answerCallbackQuery 讓 Telegram 端的等待動畫結束
        token = os.getenv("TELEGRAM_TOKEN", "").strip()
        url = f"https://telegram.org/bot{token}/answerCallbackQuery"
        requests.post(url, json={"callback_query_id": callback_id, "text": text})


def run_health_server():
    server = HTTPServer(
        ("0.0.0.0", 7860), HealthCheckHandler
    )  # Spaces 預設使用 7860 端口
    print("✅ 健康檢查伺服器已啟動於 7860 端口")
    server.serve_forever()


def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    url = f"https://api.telegram.org/bot{token}/sendMessage"

    # 1. 確保 inline_keyboard 是「嵌套列表」格式 (列表中的列表)
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "🔄 立即更新", "callback_data": "refresh_news"},
                {"text": "🌐 開啟 Hacker News", "url": "https://ycombinator.com"},
            ]
        ]
    }

    # 2. reply_markup 必須轉成 JSON 字串！
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "reply_markup": json.dumps(keyboard),  # <--- 關鍵就在這裡
    }

    try:
        r = requests.post(url, json=payload, timeout=10)
        # 檢查 API 回傳，如果按鈕格式錯了，這裡的 description 會寫錯誤原因
        print(f"Telegram 回應: {r.json().get('description', 'OK')}")
    except Exception as e:
        print(f"❌ 通訊失敗: {e}")


def run_tech_daily():
    print("--- [階段 1] 準備啟動瀏覽器 ---", flush=True)
    hf_token = os.getenv("HF_TOKEN")
    # 將原本的 72B 改為 7B 或 72B-Instruct-AWQ
    client = InferenceClient(model="Qwen/Qwen2.5-7B-Instruct", token=hf_token)

    titles = []
    # 使用 Hacker News 官方 RSS 網址，這對 API 機器人非常友善
    rss_url = "https://news.ycombinator.com/rss"

    try:
        print("--- [階段 2] 請求 RSS 內容 ---", flush=True)
        # 模仿一般請求，避免被誤認為惡意存取
        headers = {"User-Agent": "Mozilla/5.0"}
        r = requests.get(rss_url, headers=headers, timeout=20)
        r.raise_for_status()

        # 解析 XML 格式的 RSS
        root = ET.fromstring(r.text)
        # 抓取前 15 條新聞的標題與連結
        for item in root.findall(".//item")[:15]:
            title = item.find("title").text
            link = item.find("link").text
            titles.append(f"- {title} ({link})")

        print(f"✅ 成功獲取 {len(titles)} 條新聞", flush=True)

    except Exception as e:
        print(f"❌ 獲取 RSS 失敗: {e}", flush=True)
        return

    if not titles:
        return

    # --- 環節 B: AI 生成重試 ---
    news_list = "\n".join(titles)
    prompt = f"請挑選 3 條最值得關注的新聞並用繁體中文總結：\n{news_list}"

    try:
        # AI 總結 - 將變數名從 response 改為 ai_completion
        ai_completion = client.chat_completion(
            messages=[{"role": "user", "content": prompt}], max_tokens=500
        )

        # 修正存取邏輯
        if isinstance(ai_completion, list):
            # 如果回傳是列表，取第一個元素
            content = ai_completion[0].get("message", {}).get("content", "")
        else:
            # 如果回傳是對象，使用 .choices[0]
            content = ai_completion.choices[0].message.content

        safe_content = html.escape(content)
        final_msg = f"📰 <b>OpenClaw 科技日報</b>\n\n{safe_content}"
        send_telegram(final_msg)
        print("✅ 任務執行成功！", flush=True)
    except Exception as e:
        print(f"❌ AI 處理失敗: {e}", flush=True)


# 2. 在 main 入口啟動執行緒
if __name__ == "__main__":
    print("===== 🚀 程式已進入入口點 =====", flush=True)

    # 自動註冊 Webhook (建議加入)
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    space_url = "https://chriswongatcuhk-openclaw-bot.hf.space"  # 替換成你的 Spaces URL
    requests.get(f"https://telegram.org/bot{token}/setWebhook?url={space_url}")

    # 啟動 Web 服務執行緒（這不會阻塞後面的邏輯）
    threading.Thread(target=run_health_server, daemon=True).start()

    try:
        send_telegram("🚀 OpenClaw AI 機器人已在雲端啟動！")
    except Exception as e:
        print(f"⚠️ Telegram 初始啟動訊息發送失敗: {e}", flush=True)

    while True:
        print(f"--- 📅 任務開始執行時間: {time.ctime()} ---", flush=True)
        try:
            run_tech_daily()
        except Exception as e:
            print(f"❌ 執行異常: {str(e)}", flush=True)
            send_telegram(f"⚠️ 任務執行異常: {str(e)}")

        print("😴 任務完成，進入等待（8 小時）...", flush=True)
        time.sleep(28800)

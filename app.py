import os
import sys
import time
import requests
import html
import threading
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from playwright.sync_api import sync_playwright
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

    # 設定重試參數
    max_retries = 3
    retry_delay = 5  # 失敗後等 5 秒再試

    with sync_playwright() as p:
        # --- 環節 A: 網頁抓取重試 ---
        titles = []
        for attempt in range(max_retries):
            try:
                print(
                    f"--- [階段 2] 執行瀏覽器 (第 {attempt+1} 次嘗試) ---", flush=True
                )
                # 1. 模擬真實瀏覽器的 User-Agent
                user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

                browser = p.chromium.launch(args=["--no-sandbox", "--disable-gpu"])
                # 2. 建立 context 並設定 User-Agent
                context = browser.new_context(user_agent=user_agent)
                page = context.new_page()

                # 3. 使用 wait_until="networkidle" 確保網路請求都結束了
                page.goto(
                    "https://ycombinator.com", timeout=60000, wait_until="networkidle"
                )

                # 4. 增加等待時間到 20 秒
                page.wait_for_selector(".titleline", timeout=20000)

                # 同時抓取文字與連結（優化版）
                elements = page.locator(".titleline > a").all()
                news_data = []
                for el in elements[:15]:
                    news_data.append(
                        f"- {el.inner_text()} ({el.get_attribute('href')})"
                    )

                if news_data:
                    titles = news_data
                    browser.close()
                    break  # 成功抓取，跳出重試迴圈
            except Exception as e:
                # 失敗時截圖 (選做，有助於除錯)
                # page.screenshot(path="error.png")
                print(f"⚠️ 抓取失敗 (嘗試 {attempt+1}/{max_retries}): {e}")
                if "browser" in locals():
                    browser.close()
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)

        if not titles:
            print("❌ 最終失敗：無法抓取新聞內容")
            return

        # --- 環節 B: AI 生成重試 ---
        content = ""
        news_list = "\n".join(titles)
        prompt = f"請挑選 3 條最值得關注的新聞並用繁體中文總結：\n{news_list}"

        for attempt in range(max_retries):
            try:
                print(f"--- [階段 3] 呼叫 AI (第 {attempt+1} 次嘗試) ---", flush=True)
                response = client.chat_completion(
                    messages=[{"role": "user", "content": prompt}], max_tokens=500
                )

                # 兼容格式判斷
                if isinstance(response, list):
                    content = response[0].get("message", {}).get("content", "")
                else:
                    content = response.choices[0].message.content

                if content:
                    break  # 成功生成，跳出
            except Exception as e:
                print(f"⚠️ AI 生成失敗 (嘗試 {attempt+1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)

        if content:
            safe_content = html.escape(content)
            final_msg = f"📰 <b>OpenClaw 科技日報</b>\n\n{safe_content}"
            send_telegram(final_msg)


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

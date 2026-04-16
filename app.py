import os
import sys
import time

if __name__ == "__main__":
    # 強制不緩衝輸出
    print("===== 🚀 程式已進入入口點 =====", flush=True)

    # 1. 先發送啟動通知 (如果這步卡住，代表 Telegram Token 有問題)
    print("--- 正在發送 Telegram 啟動訊息 ---", flush=True)
    try:
        send_telegram("🚀 OpenClaw AI 機器人已在雲端啟動！")
    except Exception as e:
        print(f"⚠️ Telegram 初始啟動訊息發送失敗: {e}", flush=True)

    # 2. 進入無限循環
    while True:
        print(f"--- 📅 任務開始執行時間: {time.ctime()} ---", flush=True)
        try:
            run_tech_daily()
        except Exception as e:
            print(f"❌ 執行異常: {str(e)}", flush=True)
            send_telegram(f"⚠️ 任務執行異常: {str(e)}")

        print("😴 任務完成，進入等待（8 小時）...", flush=True)
        time.sleep(28800)

sys.stdout.flush()

import requests
from playwright.sync_api import sync_playwright
from huggingface_hub import InferenceClient


def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID").strip()
    # 修正：必須加上 api. 且 bot 後面直接接 token
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
    try:
        r = requests.post(url, json=payload, timeout=10)
        print(f"Telegram 回應: {r.status_code}")
    except Exception as e:
        print(f"❌ 通訊失敗: {e}")


def run_tech_daily():
    print("--- [階段 1] 準備啟動瀏覽器 ---", flush=True)
    with sync_playwright() as p:
        try:
            print("--- [階段 2] 執行 p.chromium.launch ---", flush=True)
            # 增加 --disable-gpu 減少資源消耗
            browser = p.chromium.launch(
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                ]
            )

            print("--- [階段 3] 建立新頁面 ---", flush=True)
            page = browser.new_page()

            print("--- [階段 4] 導航至網頁 ---", flush=True)
            page.goto("https://ycombinator.com", timeout=90000)

            # ... 剩下的爬取與 AI 代碼 ...
            print("✅ 抓取成功！", flush=True)

        except Exception as e:
            print(f"❌ 發生錯誤: {str(e)}", flush=True)
        finally:
            if "browser" in locals():
                browser.close()

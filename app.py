import os
import sys
import time
from urllib import response
import requests
from playwright.sync_api import sync_playwright
from huggingface_hub import InferenceClient

# --- 1. 定義所有函數 ---


def send_telegram(message):
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
    try:
        r = requests.post(url, json=payload, timeout=10)
        print(f"Telegram 回應: {r.status_code}")
    except Exception as e:
        print(f"❌ 通訊失敗: {e}")


def run_tech_daily():
    print("--- [階段 1] 準備啟動瀏覽器 ---", flush=True)
    hf_token = os.getenv("HF_TOKEN")
    # 將原本的 72B 改為 7B 或 72B-Instruct-AWQ
    client = InferenceClient(model="Qwen/Qwen2.5-7B-Instruct", token=hf_token)

    with sync_playwright() as p:
        try:
            print("--- [階段 2] 執行 p.chromium.launch ---", flush=True)
            browser = p.chromium.launch(
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                ]
            )
            page = browser.new_page()

            print("--- [階段 4] 導航至網頁 ---", flush=True)
            # 1. 修正網址為 Hacker News
            page.goto("https://news.ycombinator.com", timeout=90000)

            # 2. 等待標題元素出現，避免抓空
            page.wait_for_selector(".titleline", timeout=10000)

            # 3. 抓取標題
            titles = page.locator(".titleline > a").all_inner_texts()[:15]

            print(f"✅ 成功抓取 {len(titles)} 條新聞", flush=True)
            news_list = "\n".join([f"- {t}" for t in titles])

            # AI 總結
            prompt = f"以下是今日科技新聞標題，請挑選 3 條最值得關注的並用繁體中文簡短總結：\n{news_list}"
            response = client.chat_completion(
                messages=[{"role": "user", "content": prompt}], max_tokens=500
            )

            # 修正：先取得列表的第一個元素，再用字典或對象方式取值
            if isinstance(response, list):
                content = response[0].get("message", {}).get("content", "")
            else:
                # 這是為了兼容對象格式
                content = response.choices[0].message.content

            final_msg = f"📰 <b>OpenClaw 科技日報</b>\n\n{content}"
            send_telegram(final_msg)

        except Exception as e:
            print(f"❌ 執行中發生錯誤: {str(e)}", flush=True)
        finally:
            if "browser" in locals():
                browser.close()


# --- 2. 最後才是執行進入點 ---

if __name__ == "__main__":
    print("===== 🚀 程式已進入入口點 =====", flush=True)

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

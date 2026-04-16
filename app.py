import os
import time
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
    hf_token = os.getenv("HF_TOKEN")
    client = InferenceClient(model="Qwen/Qwen2.5-72B-Instruct", token=hf_token)

    with sync_playwright() as p:
        print("--- [1] 正在開啟 Hacker News ---")
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-setuid-sandbox"])
        page = browser.new_page()

        # 1. 增加 wait_until 確保 DOM 載入完成
        page.goto(
            "https://ycombinator.com", timeout=60000, wait_until="domcontentloaded"
        )

        # 2. 強制等待特定的標籤出現 (最多等 10 秒)
        try:
            page.wait_for_selector(".titleline", timeout=10000)
        except Exception:
            print("❌ 等待超時：網頁標籤 .titleline 未出現")

        # 3. 使用更精確的選取器
        # Hacker News 的標題通常在 <span class="titleline"><a href="...">標題</a></span>
        titles = page.locator(".titleline > a").all_inner_texts()

        if not titles:
            # 備用方案：如果上面抓不到，嘗試抓取所有連結文字
            titles = page.evaluate(
                "() => Array.from(document.querySelectorAll('.titleline a')).map(el => el.innerText)"
            )

        if not titles or len(titles) == 0:
            print("❌ 失敗：仍然抓取不到新聞內容")
            # 偵錯用：印出當前網頁 HTML 前 500 字，看看抓到了什麼
            # print(f"網頁內容預覽: {page.content()[:500]}")
            browser.close()
            return

        # 只取前 15 條
        selected_titles = titles[:15]
        news_list = "\n".join([f"- {t}" for t in selected_titles])
        print(f"✅ 成功抓取 {len(selected_titles)} 條新聞")


if __name__ == "__main__":
    # 這裡會立即觸發一次通知
    send_telegram("🚀 <b>機器人已啟動</b>\n正在開始第一次掃描...")

    while True:
        try:
            # 這裡會立即執行第一次任務
            run_tech_daily()
        except Exception as e:
            send_telegram(f"⚠️ 異常: {str(e)}")

        print("任務完成，進入等待（8 小時）...")
        time.sleep(28800)

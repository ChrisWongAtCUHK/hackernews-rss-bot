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
        # 修正：使用正確的新聞網址
        page.goto("https://ycombinator.com", timeout=60000)

        # 抓取標題
        titles = page.locator(".titleline > a").all_inner_texts()[:15]

        if not titles:
            print("❌ 失敗：抓取不到新聞內容")
            browser.close()
            return

        news_list = "\n".join([f"- {t}" for t in titles])
        print(f"✅ 成功抓取 {len(titles)} 條新聞")

        print("--- [2] AI 正在篩選與總結 ---")
        prompt = f"以下是 Hacker News 新聞：\n{news_list}\n請挑選 3 條最值得關注的並用繁體中文簡短總結。"

        response = client.chat_completion(
            messages=[{"role": "user", "content": prompt}], max_tokens=500
        )

        summary = response.choices.message.content
        final_msg = f"📰 <b>OpenClaw 科技日報</b>\n\n{summary}"

        send_telegram(final_msg)
        browser.close()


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

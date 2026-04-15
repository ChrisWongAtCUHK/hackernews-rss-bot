import os
import time
from playwright.sync_api import sync_playwright
from huggingface_hub import InferenceClient


def run_ai_task():
    # 讀取你在 Settings > Secrets 設定的 HF_TOKEN
    token = os.getenv("HF_TOKEN")
    client = InferenceClient(model="mistralai/Mistral-7B-Instruct-v0.2", token=token)

    with sync_playwright() as p:
        print("--- 正在啟動無頭瀏覽器 ---")
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-setuid-sandbox"])
        page = browser.new_page()

        # 動作 1：前往網頁
        target_url = "https://wikipedia.org"
        print(f"正在前往：{target_url}")
        page.goto(target_url)

        # 動作 2：抓取內容
        content = page.inner_text("body")[:500]
        print("成功獲取網頁文本片段。")

        # 動作 3：AI 總結
        print("正在要求 AI 進行分析...")
        response = client.chat_completion(
            messages=[
                {"role": "user", "content": f"請簡單總結這段網頁內容：{content}"}
            ],
            max_tokens=150,
        )

        print("\n" + "=" * 30)
        print("AI 總結結果：")
        print(response.choices.message.content)
        print("=" * 30 + "\n")

        browser.close()


if __name__ == "__main__":
    try:
        run_ai_task()
    except Exception as e:
        print(f"程式執行出錯: {e}")

    # 重要：保持 Space 運行，否則會顯示 Crashed
    print("任務結束，進入待命狀態...")
    while True:
        time.sleep(3600)

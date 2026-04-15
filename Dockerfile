# 使用官方 Python 映像檔
FROM ://microsoft.com

# 設定工作目錄
WORKDIR /app

# 安裝 OpenClaw 或其他依賴 (這裡以常見的 web agent 依賴為例)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 複製所有代碼
COPY . .

# Hugging Face 的預設 Port
EXPOSE 7860

# 啟動腳本 (假設你的主程式是 app.py)
CMD ["python", "app.py"]

# 使用更輕量的 Python 映像檔
FROM python:3.11-slim

# 設定環境變數：不生成 .pyc 檔案，並讓輸出直接印在 Log 中（不緩存）
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 安裝基礎運行依賴（RSS 模式不需要 GUI 函式庫）
# 如果你確定只用 RSS，這裡甚至可以不裝任何 apt 套件
RUN apt-get update && apt-get install -y --no-install-recommends \
  ca-certificates \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 先複製 requirements.txt 以利用 Docker 層緩存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 複製其餘代碼
COPY . .

# 開放 Hugging Face Spaces 要求的 7860 端口
EXPOSE 7860

# 啟動命令
CMD ["python", "app.py"]

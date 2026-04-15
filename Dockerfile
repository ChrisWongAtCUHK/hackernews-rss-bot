FROM mcr.microsoft.com/vscode/devcontainers/python:3.10-bullseye
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 7860
CMD ["python", "-u", "app.py"]

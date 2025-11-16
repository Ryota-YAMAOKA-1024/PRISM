# PRISM

Ray と Reflection で感情や作品をやりとりするミニSNS。NiceGUI + SQLite で動くローカルWebアプリです。

## ローカル実行手順
1. `python -m venv .venv`
2. `.venv/bin/activate`（Windows の場合は `.\.venv\Scripts\activate`）
3. `pip install -r requirements.txt`
4. `python app/main.py`

## .env に設定するキー
- `SECRET_KEY`
- `DEBUG`
- `DATABASE_URL`

## Run with Docker
1. `docker build -t prism-app .` でイメージをビルドします。
2. `./run_docker.sh` を実行すると、ローカルの `prism.db` と `app/static/uploads` をそのまま使用しつつ http://localhost:8080 で PRISM が立ち上がります。
3. 実行時に `python: can't open file '/app/backup/auto_backup.py'` というログが出ますが、現在は無害でアプリも正常に起動します（後日整理予定）。

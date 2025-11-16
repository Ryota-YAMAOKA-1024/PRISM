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

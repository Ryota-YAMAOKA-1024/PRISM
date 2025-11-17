# app/main.py
# imports（最小）
from nicegui import ui, app as nice_app
from fastapi import FastAPI
from sqlmodel import SQLModel, Field, Session, create_engine, select
from sqlalchemy import text, desc
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import ClassVar
from sqlalchemy.exc import IntegrityError
from dotenv import load_dotenv
import hashlib, asyncio, html
import os

import logging
load_dotenv()
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)

DEBUG = os.getenv("DEBUG", "False") == "True"   # ← 一旦Falseに（必要になったらTrueに）
SECRET_KEY = os.getenv("SECRET_KEY", "default-dev-key")
def d(*args):
    if DEBUG:
        print(*args, flush=True)

BASE_DIR = Path(__file__).resolve().parent      # app/
DB_PATH = BASE_DIR.parent / 'prism.db'          # /Users/.../PRISM/prism.db
DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")

print("DEBUG DB_PATH =", DB_PATH, flush=True)

try:
    ino = os.stat(DB_PATH).st_ino
    d("DEBUG DB_INODE =", ino)
except Exception as e:
    d("DEBUG stat inode failed:", repr(e))

engine = create_engine(
    DB_URL,
    connect_args={"check_same_thread": False},
    echo=False,                     # ← まず完全にOFF
)

# ---------- utility ----------
def now_utc_iso() -> str:
    """UTCのISO 8601形式文字列を返す"""
    return datetime.now(timezone.utc).isoformat()


# ---------- Paths (絶対パスで安定化) ----------
# BASE_DIR はこれだけでOK
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = STATIC_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ---------- Models ----------
class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    passhash: str

class Post(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    type: str                      # 'ray' or 'reflection'
    parent_id: int | None = None   # reflectionなら親Rayのid
    author: str
    text: str | None = None
    file_path: str | None = None
    created_at: str = Field(default_factory=now_utc_iso)  

class Like(SQLModel, table=True):
    __tablename__: ClassVar[str] = "likes"  # ← テーブル名は固定でOK
    id: int | None = Field(default=None, primary_key=True)
    post_id: int
    user: str
    created_at: str = Field(default_factory=now_utc_iso)  

class InboxState(SQLModel, table=True):
    __tablename__: ClassVar[str] = "inbox_state"
    id: int | None = Field(default=None, primary_key=True)
    user: str
    post_id: int
    dismissed_at: str | None = None
    snooze_until: str | None = None
    created_at: str = Field(default_factory=now_utc_iso)
    updated_at: str = Field(default_factory=now_utc_iso)

def init_db():
    SQLModel.metadata.create_all(engine)
    # ★ ここを Session.exec(...) ではなく connection で実行
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_likes_unique ON likes(post_id, user)"
        )
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_inbox_user_post ON inbox_state(user, post_id)"
        )
        conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS idx_post_parent_created ON post(parent_id, created_at)"
        )
        conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS idx_post_type_created ON post(type, created_at)"
        )

    # 既存ユーザーの投入はこれまでどおりセッションでOK
    with Session(engine) as s:
        for name in ["Ryota", "Koharu"]:
            exists = s.exec(select(User).where(User.name == name)).first()
            if not exists:
                pw = "lighthouse0615"
                s.add(User(name=name, passhash=hashlib.sha256(pw.encode()).hexdigest()))
        s.commit()
        
    with engine.connect() as conn:
        rows = conn.exec_driver_sql("PRAGMA database_list;").all()
        d("DEBUG PRAGMA database_list:", rows)
        ver = conn.exec_driver_sql("select sqlite_version()").scalar_one()
        d("DEBUG sqlite_version:", ver)

init_db()
session_state = {"user": None}

# Lazily inject head tags at first page render (avoid creating UI in global scope)
HEAD_DONE = False
# Fixed top bar base height (without safe area). Tune if buttons wrap/grow.
TOPBAR_H = 100
def ensure_head():
    global HEAD_DONE
    if HEAD_DONE:
        return
    ui.add_head_html('<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">')
    ui.add_head_html(f"""
<style>
  :root {{
    --sat: env(safe-area-inset-top, 0px); /* iPhone notch safe area */
  }}

  /* Prevent the page (body) from scrolling; we scroll only inside .prism-content */
  html, body {{
    height: 100%;
    overflow: hidden;            /* stop body scroll which could move the header */
  }}
  body {{ margin: 0; }}

  /* Fixed top bar: pinned even if the viewport is panned horizontally on iOS */
  .prism-topbar {{
    position: fixed;
    top: 0; left: 0; right: 0;
    height: calc({TOPBAR_H}px + var(--sat));
    padding-top: var(--sat);
    padding-left: env(safe-area-inset-left, 0px);
    padding-right: env(safe-area-inset-right, 0px);
    background: rgba(255,255,255,0.9);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid rgba(0,0,0,0.08);
    z-index: 9999;
    width: 100%;
    box-sizing: border-box;
  }}

  /* Scrollable content area sits underneath the fixed header */
  .prism-content {{
    height: 100vh;
    box-sizing: border-box;
    overflow-y: auto;            /* vertical scroll lives here */
    overflow-x: hidden;          /* prevent page-level horizontal scroll */
    -webkit-overflow-scrolling: touch;
    overscroll-behavior: contain;
    padding-left: env(safe-area-inset-left, 0px);
    padding-right: env(safe-area-inset-right, 0px);
    padding-top: calc({TOPBAR_H}px + var(--sat) + 8px);
  }}

  /* Utility: a horizontally scrollable track can still scroll on x */
  .prism-x-scroll {{
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }}
</style>
""")
    HEAD_DONE = True



# ---------- helpers ----------
def verify_login(name: str, pw: str) -> bool:
    with Session(engine) as s:
        u = s.exec(select(User).where(User.name == name)).first()
        return bool(u and u.passhash == hashlib.sha256(pw.encode()).hexdigest())

def list_posts():
    with Session(engine) as s:
        return s.exec(
            select(Post).order_by(desc(Post.created_at))
        ).all()

def insert_post(ptype, parent_id, author, text, file_path):
    with Session(engine) as s:
        post = Post(type=ptype, parent_id=parent_id, author=author,
                    text=text, file_path=file_path)
        s.add(post)
        s.commit()
        s.refresh(post)
        d("DEBUG insert_post:", {"id": post.id, "type": post.type,
                                 "parent": post.parent_id,
                                 "has_text": bool(text and str(text).strip()),
                                 "has_file": bool(file_path)})
        return post.id

def has_liked(post_id: int, user: str) -> bool:
    """指定ユーザーが既に like 済みか"""
    with Session(engine) as s:
        return s.exec(
            select(Like).where(Like.post_id == post_id, Like.user == user)
        ).first() is not None

def toggle_like(post_id: int, user: str) -> bool:
    with Session(engine) as s:
        existing = s.exec(
            select(Like).where(Like.post_id == post_id, Like.user == user)
        ).first()

        if existing:
            s.delete(existing)
            s.commit()
            # 直後に読み直し（本当に消えた？）
            again = s.exec(
                select(Like).where(Like.post_id == post_id, Like.user == user)
            ).first()
            d("DEBUG toggle_like: removed", {
                "post_id": post_id, "user": user, "exists_after": bool(again)
            })
            return False

        try:
            new_like = Like(post_id=post_id, user=user)
            s.add(new_like)
            s.commit()
            # 直後に読み直し（本当に入った？）
            check = s.exec(
                select(Like).where(Like.post_id == post_id, Like.user == user)
            ).first()
            d("DEBUG toggle_like: added", {
                "post_id": post_id, "user": user, "exists_after": bool(check), "id": getattr(check, "id", None)
            })
            return True
        except IntegrityError as e:
            s.rollback()
            d("ERROR toggle_like IntegrityError:", repr(e))
            # 競合時は「既に入ってる」と解釈して True を返すか、もう一度読み直す
            check = s.exec(
                select(Like).where(Like.post_id == post_id, Like.user == user)
            ).first()
            return bool(check)

def render_plain(text: str):
    if not text:
        return
    safe = html.escape(text)  # ユーザー入力をHTMLエスケープ
    ui.html(
        f'<div style="white-space:pre-wrap;word-break:break-word">{safe}</div>',
        sanitize=lambda s: s,  # NiceGUI v3 は callable を要求（True/False は不可）
    )

def fmt_time(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str)
        jst = dt.astimezone(timezone(timedelta(hours=9)))
        return jst.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return iso_str[:16]
def list_children(parent_id: int):
    with Session(engine) as s:
        return s.exec(
            select(Post)
            .where(Post.parent_id == parent_id)
            .order_by(desc(Post.created_at))
        ).all()


def list_rays():
    with Session(engine) as s:
        return s.exec(
            select(Post)
            .where(Post.type == "ray")
            .order_by(desc(Post.created_at))
        ).all()


# --- 新規: ユーザーのお気に入りPost一覧を新しい順で返す
def list_favorites_posts(user: str):
    """ログイン中ユーザーが「いいね」した Post を新しい順で返す"""
    with Session(engine) as s:
        stmt = (
            select(Post)
            .join(Like, Like.post_id == Post.id)
            .where(Like.user == user)
            .order_by(desc(Post.created_at))
        )
        return s.exec(stmt).all()


# --- Inbox helpers -----------------------------------------------------------

def _counterpart(name: str) -> str:
    """Return counterpart username for the two-user setup (legacy + current)."""
    mapping = {
        "Ray": "Reflection",
        "Reflection": "Ray",
        "Ryota": "Koharu",
        "Koharu": "Ryota",
    }
    return mapping.get(name, name)


def _is_suppressed_clause(alias: str) -> str:
    """Common SQL WHERE fragment to ignore dismissed/snoozed items for :user."""
    return (
        f"(s.dismissed_at IS NULL) AND (s.snooze_until IS NULL OR s.snooze_until <= :now)"
    )


def list_inbox_candidates(user: str, limit: int = 30) -> list[Post]:
    """Return Post list for the user's Inbox (random order).

    Rule A: counterpart's RAY that **user has not yet reflected to**.
    Rule B: counterpart's REFLECTION **to user's RAY** that user has not yet replied to.
    Dismissed / snoozed items (inbox_state) are excluded.
    """
    now_iso = now_utc_iso()
    counterpart = _counterpart(user)

    # Compose one UNION ALL over two rules; final ORDER BY RANDOM to shuffle.
    sql = f"""
    SELECT id FROM (
      -- A) counterpart's Rays without user's reflection yet
      SELECT p.id AS id
      FROM post AS p
      LEFT JOIN inbox_state AS s
        ON s.post_id = p.id AND s.user = :user
      WHERE p.type = 'ray'
        AND p.author = :counterpart
        AND NOT EXISTS (
          SELECT 1 FROM post AS c
          WHERE c.parent_id = p.id AND c.author = :user
        )
        AND {_is_suppressed_clause('s')}

      UNION ALL

      -- B) counterpart's Reflection to user's Ray, not yet replied by user
      SELECT r.id AS id
      FROM post AS r
      JOIN post AS parent ON parent.id = r.parent_id
      LEFT JOIN inbox_state AS s
        ON s.post_id = r.id AND s.user = :user
      WHERE r.type = 'reflection'
        AND r.author = :counterpart
        AND parent.author = :user
        AND NOT EXISTS (
          SELECT 1 FROM post AS c2
          WHERE c2.parent_id = r.id AND c2.author = :user
        )
        AND {_is_suppressed_clause('s')}
    )
    ORDER BY RANDOM()
    LIMIT :limit
    """

    ids: list[int] = []
    with engine.connect() as conn:
        rows = conn.exec_driver_sql(
            sql,
            {
                "user": user,
                "counterpart": counterpart,
                "now": now_iso,
                "limit": limit,
            },
        ).all()
        ids = [int(r[0]) for r in rows]

    if not ids:
        return []

    # Fetch Post rows and preserve the randomized order
    with Session(engine) as s:
        posts = s.exec(select(Post).where(Post.id.in_(ids))).all()
        by_id = {p.id: p for p in posts}
        return [by_id[i] for i in ids if i in by_id]


# Inbox state mutators --------------------------------------------------------

def inbox_dismiss(user: str, post_id: int) -> None:
    """Mark a card as dismissed (won't show again unless state is cleared manually)."""
    now_iso = now_utc_iso()
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            INSERT INTO inbox_state (user, post_id, dismissed_at, created_at, updated_at)
            VALUES (:user, :post_id, :now, :now, :now)
            ON CONFLICT(user, post_id)
            DO UPDATE SET dismissed_at = :now, updated_at = :now
            """,
            {"user": user, "post_id": post_id, "now": now_iso},
        )


def inbox_snooze(user: str, post_id: int, minutes: int = 60) -> None:
    """Temporarily hide a card until now + minutes (default 60)."""
    until = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()
    now_iso = now_utc_iso()
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            INSERT INTO inbox_state (user, post_id, snooze_until, created_at, updated_at)
            VALUES (:user, :post_id, :until, :now, :now)
            ON CONFLICT(user, post_id)
            DO UPDATE SET snooze_until = :until, updated_at = :now
            """,
            {"user": user, "post_id": post_id, "until": until, "now": now_iso},
        )

# --- 新規: Post単体の取得と祖先チェーンの取得（Rayまで遡る）
def get_post(post_id: int) -> Post | None:
    with Session(engine) as s:
        return s.get(Post, post_id)


def get_ancestors_inclusive(p: Post) -> list[Post]:
    """p自身を含め、最上位Rayまでのリストを親方向に辿って返す（先頭がRay）。"""
    chain: list[Post] = []
    with Session(engine) as s:
        cur: Post | None = p
        while cur is not None:
            chain.append(cur)
            if cur.parent_id is None:
                break
            cur = s.get(Post, cur.parent_id)
    return list(reversed(chain))

# --- New helpers for thread root ---
def get_root_post_id(p: Post) -> int:
    """Return the root Ray id for any post p."""
    with Session(engine) as s:
        cur = p
        while cur.parent_id is not None:
            cur = s.get(Post, cur.parent_id)
        return cur.id  # type: ignore[return-value]


def collect_leaf_ids(post: Post) -> set[int]:
    """Return the set of Post IDs that are leaves (no children) under the given post."""
    children = list_children(post.id)
    if not children:
        return {post.id}
    leaves: set[int] = set()
    for child in children:
        leaves.update(collect_leaf_ids(child))
    return leaves

def render_inbox_slide(root_post: Post, pending_ids: set[int], session_user: str, track_container):
    """
    Render one horizontally-snap slide that shows the entire thread starting at root_post.
    Highlight cards that sit at the deepest level of the tree (no children). If the inbox
    candidates specify particular pending IDs, only the deepest cards that match those IDs
    are highlighted; otherwise all leaves are highlighted.
    """
    leaf_ids = collect_leaf_ids(root_post)
    highlight_ids = leaf_ids & pending_ids if pending_ids else leaf_ids
    if not highlight_ids:
        # Fallback: if pending IDs were provided but none are leaves (shouldn't happen),
        # highlight all leaves so the user still sees the actionable tips.
        highlight_ids = leaf_ids
    with track_container:
        with ui.element('div').classes(
            "snap-center flex justify-center shrink-0"
        ).style(
            "min-width:90vw; max-width:90vw;"
        ):
            thread_holder = ui.column().classes("w-full max-w-xl items-stretch gap-3")
            render_post_card(
                root_post,
                session_user=session_user,
                container=thread_holder,
                indent_level=0,
                highlight_ids=highlight_ids,
            )


# --- 再帰レンダラ（ハイライト＆子描画のON/OFF対応）
def render_card_visual(
    p: Post,
    session_user: str,
    card_extra: str,
    bind_like_button,
):
    # ----- CARD_VISUAL_START -----
    with ui.card().classes(
        f"w-full {card_extra} bg-white/95 border border-gray-200 rounded-xl shadow-sm"
    ):
        with ui.row().classes("w-full items-baseline justify-between"):
            ui.label(p.type.upper()).classes(
                "text-xs font-semibold tracking-wide text-gray-600"
            )
            ui.label(fmt_time(p.created_at)).classes(
                "text-xs text-gray-400"
            )

        ui.label(f"by {p.author}").classes("text-xs text-gray-500 mb-1")

        if p.file_path:
            ui.image(p.file_path).classes("mt-2 w-full rounded")

        if p.text:
            render_plain(p.text)

        with ui.row().classes("mt-2 items-center justify-between"):
            liked_now = has_liked(p.id, session_user)
            heart_btn = ui.button("❤️" if liked_now else "♡")
            bind_like_button(heart_btn)
            ui.button(
                "Reflect",
                on_click=lambda pid=p.id: ui.navigate.to(f"/reflect/{pid}"),
            )
    # ----- CARD_VISUAL_END -----


def render_post_card(
    p: Post,
    session_user: str,
    container,
    indent_level: int = 0,
    highlight: bool = False,
    render_children: bool = True,
    highlight_ids: set[int] | None = None,
):
    indent_cls = "" if indent_level == 0 else f"pl-{min(12, 6 + 2*indent_level)} border-l border-gray-300"
    is_highlighted = bool(highlight or (highlight_ids and p.id in highlight_ids))
    card_extra = "border-2 border-amber-400 shadow-lg" if is_highlighted else ""
    with container, ui.column().classes(f"w-full max-w-xl {indent_cls} gap-3"):
        def bind_like_button(btn):
            def handler(pid=p.id, btn=btn):
                try:
                    now_liked = toggle_like(pid, session_user)
                    btn.text = "❤️" if now_liked else "♡"
                    btn.update()
                    ui.notify("Light received ✨" if now_liked else "Light returned 🪽")
                except Exception as e:
                    ui.notify("Like failed", color="negative")
                    d("ERROR on_like:", repr(e))

            btn.on_click(handler)

        render_card_visual(
            p=p,
            session_user=session_user,
            card_extra=card_extra,
            bind_like_button=bind_like_button,
        )

        # 子を取得して再帰的に描画（必要な場合のみ）
        if render_children:
            children = list_children(p.id)
            for c in children:
                render_post_card(
                    c,
                    session_user,
                    container,
                    indent_level + 1,
                    highlight_ids=highlight_ids,
                )


# --- 新規: Favorites 専用レンダラ（対象ノードをハイライトし、祖先→対象→子の順に描画）

def render_favorite_thread(target: Post, session_user: str, container):
    """Favorites行で1件ずつ、祖先チェーン（Rayまで）→対象（ハイライト）→その子を描く。"""
    path = get_ancestors_inclusive(target)
    # 祖先から順に（子は展開しない）
    for idx, node in enumerate(path):
        is_target = (node.id == target.id)
        render_post_card(
            node,
            session_user,
            container,
            indent_level=idx,
            highlight=is_target,
            render_children=False,
        )
    # 対象ノードの直下の子は展開する
    for c in list_children(target.id):
        render_post_card(
            c,
            session_user,
            container,
            indent_level=len(path),
            highlight=False,
            render_children=True,
        )


# ---------- FastAPI (将来API用の土台) ----------
api = FastAPI()
@api.get("/api/health")
def health():
    return {"ok": True}

# ---------- Fixed Top Bar (always visible) ----------

def topbar():
    """Fixed top navigation bar that stays visible on scroll (both axes)."""
    bar = ui.element('div').classes('prism-topbar')
    with bar:
        with ui.row().classes('justify-between items-center px-3 py-2 max-w-3xl mx-auto'):
            ui.label('PRISM').classes('text-base font-medium text-gray-700')
            with ui.row().classes('gap-2'):
                ui.button('Inbox', on_click=lambda: ui.navigate.to('/inbox'))
                ui.button('Atelier', on_click=lambda: ui.navigate.to('/atelier'))
                ui.button('New Ray', on_click=lambda: ui.navigate.to('/new-ray'))
                ui.button('Favorites', on_click=lambda: ui.navigate.to('/favorites'))
                ui.button('Logout', on_click=lambda: ui.navigate.to('/logout'))

# Helper to render topbar and return scrollable content container
def page_frame():
    """Create the scrollable content container with a fixed topbar outside the scroller."""
    frame = ui.element('div').classes('prism-frame w-full')
    with frame:
        topbar()
        content = ui.element('div').classes('prism-content')
    return content

# ---------- Logout page ----------
@ui.page("/logout")
def logout_page():
    # clear login and go back to top (login)
    session_state["user"] = None
    ui.notify("Signed out")
    ui.navigate.to("/")

# ---------- NiceGUI pages ----------
@ui.page("/")
def login_page():
    if session_state.get("user"):   # ← 追加：すでにログイン済みなら即Inboxへ
        ui.navigate.to("/inbox")
        return
    ensure_head()

    ui.markdown("## **PRISM — Atelier**\nTwo lights meet, refract, and return as color.")
    name = ui.select(["Ryota", "Koharu"], label="User")
    pw = ui.input("Passcode", password=True, password_toggle_button=True)
    
    def do_login():
        if verify_login(name.value, pw.value):
            session_state["user"] = name.value
            ui.navigate.to("/inbox")   # ← ログイン成功時もInboxへ
        else:
            ui.notify("Oops, wrong passcode.", color="negative")

    ui.button("Enter", on_click=do_login)



@ui.page("/atelier")
def atelier():
    if not session_state.get("user"):
        ui.navigate.to("/")
        return

    ensure_head()
    session_user = session_state["user"]
    content = page_frame()
    with content:
        ui.label(f"Welcome, {session_user}").classes("text-lg")

        # 見た目をまとめて入れるコンテナ
        feed = ui.column().classes("w-full items-center gap-4")

        # ① 上位は Ray のみを起点に、再帰でReflectionをネスト表示
        for p in list_rays():
            render_post_card(p, session_user, feed, indent_level=0)

@ui.page("/new-ray")
def new_ray():
    if not session_state.get("user"):
        ui.navigate.to("/")
        return

    ensure_head()
    content = page_frame()
    with content:
        ui.label("Send a new Ray ✨")
        text = ui.textarea("Words (optional)").classes("w-full")

        file_holder = {"path": None}
        uploading = {"busy": False}

        # 送信ボタン（最初は無効）
        send_btn = ui.button("Send the light")
        send_btn.disable()

        # ---- ボタン状態管理：差分チェック＋デバウンス ----
        last_state = {"busy": None, "has_text": None, "has_file": None}
        _debounce = {"task": None}

        def has_text() -> bool:
            return bool(text.value and text.value.strip())

        def has_file() -> bool:
            return bool(file_holder["path"])

        async def _apply_state():
            # ちょい待ってイベントをまとめる
            await asyncio.sleep(0.05)
            busy, ht, hf = uploading["busy"], has_text(), has_file()

            # 変化がなければ何もしない
            if (busy, ht, hf) == (last_state["busy"], last_state["has_text"], last_state["has_file"]):
                return
            last_state["busy"], last_state["has_text"], last_state["has_file"] = busy, ht, hf

            if busy:
                send_btn.text = "Uploading…"
                send_btn.disable()
            else:
                send_btn.text = "Send the light"
                if ht or hf:
                    send_btn.enable()
                else:
                    send_btn.disable()

            d("DEBUG new_ray.update_btn:", {"busy": busy, "has_text": ht, "has_file": hf})

        def update_btn(*_):
            # 既存のタスクがあればキャンセルして張り替え
            t = _debounce["task"]
            if t and not t.done():
                t.cancel()
            _debounce["task"] = asyncio.create_task(_apply_state())

        # 入力変化を監視（※二重バインドはしない）
        text.on_value_change(update_btn)
        update_btn()  # 初期評価

        # 画像アップロード（完了したらパスをセット→ボタン再評価）
        async def on_uploaded(e):
            uploading["busy"] = True
            update_btn()
            try:
                f = getattr(e, "file", None)
                if not f:
                    ui.notify("No file payload", color="negative")
                    return
                import re, time
                base = re.sub(r'[^A-Za-z0-9._-]', '_', getattr(f, "name", "upload.bin"))
                fname = f"{int(time.time())}_{base}"
                dest = UPLOAD_DIR / fname
                await f.save(str(dest))
                file_holder["path"] = f"/static/uploads/{fname}"
                d("DEBUG new_ray.file_holder:", file_holder["path"])
                ui.notify(f"Uploaded {base}")
            finally:
                uploading["busy"] = False
                update_btn()

        ui.upload(label="Image (optional)", auto_upload=True, on_upload=on_uploaded)\
          .props('accept="image/*"')

        def submit():
            # 念のための最終チェック
            if uploading["busy"]:
                ui.notify("Still uploading…", color="warning")
                return
            if not (has_text() or has_file()):
                ui.notify("Please add words or an image.", color="negative")
                return

            send_btn.disable()
            try:
                new_id = insert_post("ray", None, session_state["user"], text.value, file_holder["path"])
                d("DEBUG new_ray.saved id:", new_id)
                ui.navigate.to("/atelier")
            finally:
                send_btn.enable()

        send_btn.on_click(submit)

@ui.page("/reflect/{parent_id}")
def reflect(parent_id: int):
    if not session_state.get("user"):
        ui.navigate.to("/")
        return

    ensure_head()
    content = page_frame()
    with content:
        ui.label("Reflect this feeling 🪞")
        text = ui.textarea("Words (optional)").classes("w-full")

        file_holder = {"path": None}
        uploading = {"busy": False}

        # 送信ボタン（最初は無効）
        send_btn = ui.button("Reflect")
        send_btn.disable()

        # ---- ボタン状態管理：差分チェック＋デバウンス ----
        last_state = {"busy": None, "has_text": None, "has_file": None}
        _debounce = {"task": None}

        def has_text() -> bool:
            return bool(text.value and text.value.strip())

        def has_file() -> bool:
            return bool(file_holder["path"])

        async def _apply_state():
            # 連打でも落ち着いてから反映
            await asyncio.sleep(0.05)
            busy, ht, hf = uploading["busy"], has_text(), has_file()

            # 変化なければ何もしない
            if (busy, ht, hf) == (last_state["busy"], last_state["has_text"], last_state["has_file"]):
                return
            last_state["busy"], last_state["has_text"], last_state["has_file"] = busy, ht, hf

            if busy:
                send_btn.text = "Uploading…"
                send_btn.disable()
            else:
                send_btn.text = "Reflect"
                if ht or hf:
                    send_btn.enable()
                else:
                    send_btn.disable()

            d("DEBUG reflect.update_btn:", {"busy": busy, "has_text": ht, "has_file": hf})

        def update_btn(*_):
            t = _debounce["task"]
            if t and not t.done():
                t.cancel()
            _debounce["task"] = asyncio.create_task(_apply_state())

        # 入力変化は on_value_change だけに統一
        text.on_value_change(update_btn)
        update_btn()  # 初期評価

        # 画像アップロード
        async def on_uploaded(e):
            uploading["busy"] = True
            update_btn()
            try:
                f = getattr(e, "file", None)
                if not f:
                    ui.notify("No file payload", color="negative")
                    return

                import re, time
                base = re.sub(r'[^A-Za-z0-9._-]', '_', getattr(f, "name", "upload.bin"))
                fname = f"{int(time.time())}_{base}"
                dest = UPLOAD_DIR / fname
                await f.save(str(dest))

                file_holder["path"] = f"/static/uploads/{fname}"
                d("DEBUG reflect.file_holder:", file_holder["path"])
                ui.notify(f"Uploaded {base}")
            finally:
                uploading["busy"] = False
                update_btn()

        ui.upload(label="Image (optional)", auto_upload=True, on_upload=on_uploaded)\
          .props('accept="image/*"')

        def submit():
            if uploading["busy"]:
                ui.notify("Still uploading…", color="warning")
                return
            if not (has_text() or has_file()):
                ui.notify("Please add words or an image.", color="negative")
                return

            send_btn.disable()
            try:
                pid = int(parent_id)
                new_id = insert_post("reflection", pid, session_state["user"], text.value, file_holder["path"])
                d("DEBUG reflect.saved id:", new_id)
                ui.navigate.to("/atelier")
            finally:
                send_btn.enable()

        send_btn.on_click(submit)

@ui.page("/favorites")
def favorites():
    if not session_state.get("user"):
        ui.navigate.to("/")
        return

    ensure_head()
    session_user = session_state["user"]
    content = page_frame()
    with content:
        ui.label("Favorites 💖").classes("text-lg")

        holder = ui.column().classes("w-full items-center gap-4")

        fav_posts = list_favorites_posts(session_user)
        if not fav_posts:
            ui.label("No favorites yet.").classes("text-gray-500")
            return

        for p in fav_posts:
            render_favorite_thread(p, session_user, holder)

@ui.page("/inbox")
def inbox():
    if not session_state.get("user"):
        ui.navigate.to("/")
        return

    ensure_head()
    user = session_state["user"]
    content = page_frame()
    with content:
        ui.label(f"Inbox for {user}").classes("text-lg")

        hits = list_inbox_candidates(user, limit=50)
        if not hits:
            ui.label("No pending cards.").classes("text-gray-500")
            return

        # グループ化：同じルートRayに属するカードは1スライドにまとめ、
        # pending_ids で返信待ちのカードをハイライトする。
        thread_order: list[int] = []
        thread_map: dict[int, dict[str, object]] = {}
        for post in hits:
            root_id = get_root_post_id(post)
            if root_id not in thread_map:
                thread_map[root_id] = {
                    "pending": [],
                    "root": get_post(root_id),
                }
                thread_order.append(root_id)
            thread_map[root_id]["pending"].append(post)  # type: ignore[index]

        # 横スクロール（1枚ずつスナップ）
        track = ui.element('div').classes(
            "prism-x-scroll flex flex-nowrap snap-x snap-mandatory gap-4 px-4"
        ).style(
            "scroll-padding-inline: 12px; "
            "overscroll-behavior-x: contain;"
        )

        for root_id in thread_order:
            bucket = thread_map[root_id]
            root_post = bucket["root"]
            if not isinstance(root_post, Post):
                continue
            pending_ids = {p.id for p in bucket["pending"]}  # type: ignore[index]
            render_inbox_slide(
                root_post,
                pending_ids,
                session_user=user,
                track_container=track,
            )


# Tiny debug page for inbox candidates
@ui.page("/inbox-debug")
def inbox_debug():
    if not session_state.get("user"):
        ui.navigate.to("/")
        return
    ensure_head()
    user = session_state["user"]
    ui.label(f"Inbox candidates for {user}")
    hits = list_inbox_candidates(user, limit=20)
    ui.label(f"count = {len(hits)}")
    for p in hits:
        ui.label(f"#{p.id} {p.type} by {p.author} → parent={p.parent_id} at {p.created_at}")

# 静的ファイル（画像）を配信：絶対パスでマウント
nice_app.add_static_files("/static", str(STATIC_DIR))

# uvicorn から使う ASGI アプリ
app = nice_app  # デプロイ用ASGIアプリ

# ローカル開発のときだけ ui.run を実行
if __name__ == "__main__":
    ui.run(title="PRISM", host="0.0.0.0", port=8080, reload=False)

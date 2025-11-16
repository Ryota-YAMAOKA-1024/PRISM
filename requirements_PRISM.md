PRISM 開発日報・要件定義・ロードマップ（Day1〜Day4）

プロジェクト概要

名称：PRISM
目的：
自分の思考・創作・感情を「Ray（光）」として投稿し、他者のRayに「Reflection（反射）」として応答する。
「いいね」ではなく「光の反射」でつながる、新しい創作共有型SNS。

開発構成：
NiceGUI + SQLite + SQLAlchemy + Python
ローカルアプリとして実行。将来的にはブラウザ上で完結するミニSNSとして稼働予定。

⸻

要件定義（Day4ローンチまで）

コア要件

機能	概要	状態
投稿（Ray）	テキスト・画像ファイルを投稿可能	完了（Day1）
応答（Reflection）	他の投稿への返信構造。parent_id による階層管理	完了（Day1）
いいね（Like）	Ray・Reflectionに対する「いいね」トグル機能（DB保存）	完了（Day1）
データベース構造	user / post / likes の3テーブル構成	完了（Day1）
ログイン機能	ユーザー名 + パスワード（SHA-256）による認証	動作確認済み
UI構成	NiceGUIによるタイムライン表示・Reflectionツリー	基本実装済み


⸻

データベース仕様（Day1時点）

テーブル構成

user(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE,
  passhash TEXT
)

post(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  type TEXT CHECK(type IN ('ray','reflection')),
  parent_id INTEGER,
  author TEXT,
  text TEXT,
  file_path TEXT,
  created_at TEXT
)

likes(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER,
  user TEXT,
  created_at TEXT,
  UNIQUE(post_id, user)
)

主な機能
	•	toggle_like(post_id, user)：いいね／取り消しをトグル処理
	•	load_posts()：投稿を新しい順に取得
	•	render_post()：投稿カードUI生成
	•	render_reflection_tree()：Reflectionの階層を描画
	•	hash_password()：SHA256でパスワードハッシュ化

⸻

Day1 成果概要

実装達成内容
	•	SQLiteのCRUD処理安定化
	•	likesトグル機能のDB反映（INSERT/DELETE・COMMIT確認済み）
	•	postテーブルでのRay/Reflection階層構造確立
	•	NiceGUIを用いたUI構造（Rayカード・Reflectionツリー）
	•	SQLAlchemyログによる完全なクエリ追跡
	•	ファイルアップロード・画像表示確認済み

技術的知見
	•	SQLiteの journal_mode とファイルキャッシュ挙動の理解
	•	SQLAlchemyにおける暗黙的 ROLLBACK タイミングの把握
	•	DBファイルの inode 一致確認によるバグ切り分け

Day1完了宣言

PRISMは、光（Ray）を投稿し、反射（Reflection）を返し合う「対話する創作空間」として、
データ・UI・ロジックの三層構造が完成した。
これを基盤としてDay2以降ではUXとセッション層を整備する。

⸻

ロードマップ（Day2〜Day4）

Day2：UXアップデート（操作体験と視覚表現）

目的：基本動作を気持ちよく使える体験に仕上げる。

実施内容
	•	投稿カードのレイアウト整理（RayとReflectionを階層的に表示）
	•	ハートアニメーション実装（クリック時フェード）
	•	ui.notify のデザイン統一（配色・透過）
	•	Reflection入力フォームをカード下部に常設
	•	投稿画像のサムネイル最適化（アスペクト比維持）

ゴール
	•	「使っていて気持ちいい」操作体験の完成

⸻

Day3：アカウント・セッション整備

目的：複数ユーザーのやり取りを自然に運用できる状態にする。

実施内容
	•	Cookieベースの簡易セッション保持
	•	ログイン状態をヘッダーに常時表示
	•	作者名クリックでそのユーザーの投稿一覧へジャンプ
	•	いいね数を投稿カードに表示
	•	外部キー制約・孤児likesの整理

ゴール
	•	ユーザー同士の「光の往復」が自然に成立する状態

⸻

Day4：ローンチ前最終調整

目的：安定稼働・見た目の統一・最終仕上げ。

実施内容
	•	CSS/Tailwind風デザイン統一（余白・配色・フォント）
	•	投稿ソート／フィルタ機能（最新順・人気順）
	•	投稿およびReflectionの削除機能
	•	“About PRISM” ページ追加（理念・クレジット）
	•	初期サンプルユーザー／投稿のプリロード

ゴール
	•	PRISM β版ローンチ
	•	最低限の「創作→反応→つながり」サイクルを確立

⸻

チェックリスト（Day1完了後）

機能
	•	ログイン未状態で /atelier 直アクセス時にリダイレクト
	•	Reflectionが正しいparent_idを持つ
	•	画像アップロード・表示確認済み
	•	likesテーブルのユニーク制約動作確認

データ整合性
	•	likes(post_id, user) にUNIQUE INDEX存在
	•	孤児データ発生なし（削除はアプリ側で対応予定）
	•	UTC ISO8601形式のcreated_at採用

セキュリティ
	•	投稿テキストのエスケープ・サニタイズ処理
	•	パスワードはSHA256ハッシュ（salt追加予定）

⸻

今後の技術タスク
	•	likesボタンの連打防止（UI disable処理）
	•	MIMEチェック・画像サイズ制限
	•	投稿削除時の物理ファイル削除
	•	Tailwind風デザイン適用（NiceGUI拡張利用）

⸻

次ステップ（Day2準備）
	1.	render_post() のUI構築をモジュール化（カード化）
	2.	いいね数の表示追加
	3.	Reflection入力フォームを動的追加
	4.	ui.refresh() による即時反映処理
	5.	軽量アニメーション演出（CSSまたはNiceGUI Transition）

⸻

進行スケジュール

Day	内容	状態
Day1	基盤実装・DB確立・トグル修正	完了
Day2	UXアップデート・UI整備	予定
Day3	セッション・ユーザー機能強化	予定
Day4	デザイン統一・βローンチ	予定


⸻

python-dotenv

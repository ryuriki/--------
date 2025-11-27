# 論文サマリーくん

Streamlit ベースで PDF 論文を取り込み、テキストと図版を抽出し、決め打ち 7 セクションのサマリーとモック図を生成し、コメントや Notion 連携まで一括で扱う MVP です。データは SQLite に永続化され、`data/` 配下へ自動保存されます。

## 機能

- PDF をアップロードし SHA1 で重複判定、`data/pdf/` に保存。
- PyMuPDF でページテキストを抽出し簡易ルールでセクション分割（`app/core/segment.py`）。
- 埋め込み図を PNG として保存し簡易キャプションを付与（`app/core/figures.py`）。
- 7 つのサマリースロットを決定論的スタブで生成（`app/core/summarize.py`）。※ TODO: 実運用では LLM と差し替え。
- Pillow を使ったモック図生成（`app/core/genimage.py`）で image_id と seed を記録。
- ページ単位のコメント追加/削除と履歴リスト表示。
- Notion 公式クライアントによる同期（資格情報が無ければ警告のみ）。
- SQLAlchemy を使った SQLite 永続化（`app/core/storage.py`）。

## セットアップ

1. Python 3.11 を用意。
2. 仮想環境を作成し依存をインストール:

   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. `.env.example` を元に `.env` を作り、`DATA_DIR` や Notion の資格情報を設定。

## 起動方法

```bash
streamlit run app/ui/streamlit_app.py
```

ブラウザで http://localhost:8501 が開きます。

## データディレクトリ構成

`DATA_DIR`（既定は `./data`）配下に次を自動作成します。

- `pdf/` … アップロード PDF と `{paper_id}_sections.json`
- `figures/` … 抽出した図の PNG
- `gen/` … 生成図の PNG
- `logs/` … インジェストログ
- `papers.db` … SQLite DB

## Notion 連携

1. Notion でインテグレーションを作成し対象 DB と共有。
2. DB に `Name`, `Short overview`, `Novelty bullets`, `Tags`, `Detail URL`, `Diagram URL` などのプロパティを用意。
3. `.env` に `NOTION_API_KEY`, `NOTION_DATABASE_ID` を設定。
4. UI のボタンから対象論文を同期。

## MVP からの拡張ポイント

- `SummaryLLMStub` を OpenAI/Anthropic など実 LLM クライアントへ差し替え（seed 引数は維持推奨）。
- `app/core/genimage.py` を画像生成 API 呼び出しに置換し、`(image_id, path)` の返却契約を維持。
- `app/core/embeds.py` に埋め込み/検索ロジックを実装し、UI と連携。
- `app/core/pdf.py` にある OCR スタブへ実装を追加し、スキャン PDF への対応を強化。

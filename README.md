# Sandbox

各種ツールや GitHub Actions ワークフローの動作検証用サンドボックスリポジトリです。

## 現在の検証対象

- [`asabon/ai-review-status-labeler`](https://github.com/asabon/ai-review-status-labeler): CodeRabbit 等の AI レビュー結果に応じた PR ステータスラベルの同期
- [`asabon/antigravity-coderabbit-autofix`](https://github.com/asabon/antigravity-coderabbit-autofix): 未解決の CodeRabbit レビュー指摘の自動修正・テスト検証・コミット
- [`asabon/asabon.github.io`](https://github.com/asabon/asabon.github.io)（`ai-review-retry.yml`）: 対象ラベル付き PR の定期監視および `@coderabbitai review` の自動再キック連携

## 構成

```text
.
├── .github/
│   └── workflows/
│       ├── ai-review-status.yml   # asabon/ai-review-status-labeler@v1 の実行ワークフロー
│       ├── ci.yml                 # uv を使ったサンプルコード用の簡易テストワークフロー
│       └── coderabbit-autofix.yml # asabon/antigravity-coderabbit-autofix@main の実行ワークフロー
├── src/
│   └── calculator.py              # レビュー対象のサンプルコード
├── tests/
│   └── test_calculator.py         # ユニットテスト
├── AGENTS.md
├── pyproject.toml
├── uv.lock
└── README.md
```

## 付与されるラベル

| ラベル | 説明 |
| :--- | :--- |
| `ai: not-reviewed` | 既存ラベル付き PR に新規コミットが push された場合、または自動レビューがスキップ/一時停止された場合 |
| `ai: skipped` | レートリミットまたは `check_run` の失敗・タイムアウト等でレビューがスキップされた場合 |
| `ai: changes-requested` | AI レビューで対応が必要な指摘（actionable comments）が検出された場合 |
| `ai: approved` | AI レビューで指摘事項なしで完了した場合 |

※ 初回実行時にリポジトリへ自動作成されます（`auto-create-labels: 'true'` デフォルト）。

## 動作確認手順

1. **GitHub に `main` ブランチを push & Secrets 設定**
   ワークフロー定義をデフォルトブランチに反映し、リポジトリに CodeRabbit GitHub App がインストールされていることを確認してください。
   また、`coderabbit-autofix.yml` を動作させるため、リポジトリの **Settings > Secrets and variables > Actions** に `ANTIGRAVITY_API_KEY` を登録してください。

2. **テスト用ブランチを作成して Pull Request を開く**
   - **指摘あり & 自動修正ループの確認（`ai: changes-requested` → 自動修正 → `ai: approved`）**:
     例として `src/calculator.py` にゼロ除算チェック漏れやバグのある関数を追加して PR を作成します。
     CodeRabbit が指摘付きレビューを投稿すると、`ai-review-status-labeler` が `ai: changes-requested` を付与し、`antigravity-coderabbit-autofix` が自動修正と `uv run pytest` による検証・コミット・push を実行します。その後、再レビューで指摘が解消されると `ai: approved` に遷移します。
   - **スキップ & 自動再キック連携の確認（`ai: not-reviewed` / `ai: skipped`）**:
     スター数が 10 未満の Public リポジトリ等で自動レビューがスキップされた場合や、`@coderabbitai pause`・レート制限でスキップされた場合の挙動を確認します（手動実行は PR コメントで `@coderabbitai review`、自動実行は `asabon/asabon.github.io` の毎時 17 分オーケストレーターにより再キックされます）。

## ローカルテスト実行

```bash
uv sync
uv run pytest -v
```

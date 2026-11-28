# Sandbox

`asabon/ai-review-status-labeler` の動作検証用リポジトリです。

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
├── docs/
│   └── ai-review-workflow.md      # CodeRabbit × Antigravity PR レビュー＆自動修正ワークフロー
├── pyproject.toml
├── uv.lock
└── README.md
```

CodeRabbit × Antigravity PR レビュー＆自動修正ワークフローの詳細は [docs/ai-review-workflow.md](docs/ai-review-workflow.md) を参照してください。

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
   - **指摘あり（`ai: changes-requested`）の確認**:
     例として `src/calculator.py` にゼロ除算チェック漏れやバグのある関数を追加して PR を作成します。
   - **指摘なし（`ai: approved`）の確認**:
     指摘を修正するコミットを push し、まず `pull_request (synchronize)` によって `ai: not-reviewed` に遷移すること、その後 CodeRabbit の再レビュー完了で `ai: approved` に遷移することを確認します。
   - **スキップ（`ai: not-reviewed` / `ai: skipped`）の確認**:
     リポジトリのスター数が 10 未満の Public リポジトリ等で自動レビューがスキップされた場合や、`@coderabbitai pause` 等でスキップされた場合の挙動を確認します（手動レビューは PR コメントで `@coderabbitai review` を実行できます）。

## ローカルテスト実行

```bash
uv sync
uv run pytest -v
```

# Sandbox

各種ツールや GitHub Actions ワークフローの動作検証用サンドボックスリポジトリです。

## 現在の検証対象

- [`asabon/ai-review-status-labeler`](https://github.com/asabon/ai-review-status-labeler): CodeRabbit 等の AI レビュー結果に応じた PR ステータスラベルの同期
- [`asabon/asabon.github.io`](https://github.com/asabon/asabon.github.io)（`ai-review-retry.yml`）: 対象ラベル付き PR の定期監視および `@coderabbitai review` の自動再キック連携

## 構成

```text
.
├── .github/
│   └── workflows/
│       ├── ai-review-status.yml   # asabon/ai-review-status-labeler@v1 の実行ワークフロー
│       └── ci.yml                 # uv を使ったサンプルコード用の簡易テストワークフロー
├── src/
│   └── calculator.py              # レビュー対象のサンプルコード
├── tests/
│   └── test_calculator.py         # ユニットテスト
├── AGENTS.md
├── docs/
│   └── ai-review-workflow.md      # CodeRabbit PR レビュー＆ステータス管理ワークフロー
├── pyproject.toml
├── uv.lock
└── README.md
```

AI レビュー連携ワークフローの詳細は [docs/ai-review-workflow.md](docs/ai-review-workflow.md) を参照してください。

## 付与されるラベル

| ラベル | 説明 |
| :--- | :--- |
| `ai: not-reviewed` | 既存ラベル付き PR に新規コミットが push された場合、または自動レビューがスキップ/一時停止された場合 |
| `ai: skipped` | レートリミットまたは `check_run` の失敗・タイムアウト等でレビューがスキップされた場合 |
| `ai: changes-requested` | AI レビューで対応が必要な指摘（actionable comments）が検出された場合 |
| `ai: approved` | AI レビューで指摘事項なしで完了した場合 |

※ 初回実行時にリポジトリへ自動作成されます（`auto-create-labels: 'true'` デフォルト）。

## 動作確認手順

1. **GitHub に `main` ブランチを push**
   ワークフロー定義をデフォルトブランチに反映し、リポジトリに CodeRabbit GitHub App がインストールされていることを確認してください。

2. **テスト用ブランチを作成して Pull Request を開く**
   - **指摘あり（`ai: changes-requested`）の確認**:
     例として `src/calculator.py` にゼロ除算チェック漏れやバグのある関数を追加して PR を作成します。
   - **指摘なし（`ai: approved`）の確認**:
     指摘を修正するコミットを push し、まず `pull_request (synchronize)` によって `ai: not-reviewed` に遷移すること、その後 CodeRabbit の再レビュー完了で `ai: approved` に遷移することを確認します（※ 別の実行が進行中で `synchronize` が待機中になった場合、後続の CodeRabbit イベントにより待機中ランがキャンセルされ、`ai: not-reviewed` を経由せず直接 `ai: approved` に遷移することがあります。中間ラベルが現れない場合は `.github/workflows/ai-review-status.yml` のワークフロー実行履歴を確認してください。また、Fork PR で通常の読み取り専用 `GITHUB_TOKEN` が使われる場合は `synchronize` および `pull_request_review` 時にラベルを更新できないため、`issue_comment` / `check_run` で更新されるまで直前のラベルが残ります）。
   - **スキップ & 自動再キック連携の確認（`ai: not-reviewed` / `ai: skipped`）**:
     スター数が 10 未満の Public リポジトリ等で自動レビューがスキップされた場合や、`@coderabbitai pause`・レート制限でスキップされた場合の挙動を確認します（手動実行は PR コメントで `@coderabbitai review`、自動実行は `asabon/asabon.github.io` の毎時 17 分オーケストレーターにより再キックされます）。

## ローカルテスト実行

```bash
uv sync
uv run pytest -v
```

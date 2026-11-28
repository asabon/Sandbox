# AGENTS.md

## リポジトリ概要

このリポジトリは各種ツール・GitHub Actions ワークフローの動作検証用サンドボックスです（現在は `asabon/ai-review-status-labeler`、`asabon/antigravity-coderabbit-autofix`、および `asabon/asabon.github.io` の監視ワークフローとの連携検証などを実施しています）。

## Git 運用ルール

- **`main` ブランチへの直接 `push` は禁止**されています（GitHub 側でブランチ保護設定が有効です）。
- 変更を行う際は必ず作業用ブランチを作成して作業し、Pull Request を経由してマージしてください。

## 開発・テスト手順

Python 環境には `uv` を使用します。

```bash
uv sync
uv run pytest -v
```

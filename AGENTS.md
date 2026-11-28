# AGENTS.md

## リポジトリ概要

このリポジトリは `asabon/ai-review-status-labeler` の動作検証用サンドボックスです。

## Git 運用ルール

- **`main` ブランチへの直接 `push` は禁止**されています（GitHub 側でブランチ保護設定が有効です）。
- 変更を行う際は必ず作業用ブランチを作成して作業し、Pull Request を経由してマージしてください。

## 開発・テスト手順

Python 環境には `uv` を使用します。

```bash
uv sync
uv run pytest -v
```

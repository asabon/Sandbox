# ワークフロー構成と使用 Actions リファレンス

このドキュメントでは、`Sandbox` リポジトリに導入されている GitHub Actions ワークフローの全体構成、外部監視ワークフローとの連携フロー、および各ワークフローで使用している Action の仕様をまとめています。

---

## 1. 全体構成図（アーキテクチャ）

リポジトリ内のワークフローと、外部の AI サービス・監視リポジトリがどのように連携して「レビュー → ラベル管理 → 自動修正 → 再レビュー」のループを構成しているかの全体像です。

```mermaid
flowchart LR
    Dev["開発者"] -->|"PR作成 / push"| PR["GitHub PR"]

    subgraph Sandbox["Sandbox リポジトリ (GitHub Actions)"]
        CI["ci.yml (uv run pytest)"]
        Labeler["ai-review-status.yml (ai-review-status-labeler)"]
        Autofix["coderabbit-autofix.yml (antigravity-coderabbit-autofix)"]
    end

    subgraph External["外部サービス / 外部リポジトリ"]
        CR["CodeRabbit"]
        AGY["Antigravity / Gemini API"]
        Retry["asabon/asabon.github.io (ai-review-retry.yml)"]
    end

    PR -->|"pull_request"| CI
    PR <-->|"レビュー / コメント"| CR
    CR -->|"レビュー結果・スキップ通知"| Labeler
    Labeler -->|"排他ラベル付与・更新"| PR

    CR -->|"指摘ありレビュー"| Autofix
    Autofix <-->|"コード修正依頼"| AGY
    Autofix -->|"テスト検証・修正コミット push・Resolve"| PR

    Retry -->|"毎時17分 ラベル監視"| PR
    Retry -->|"@coderabbitai review で再キック"| PR
```

---

## 2. 処理シーケンス（連携フロー）

Pull Request の作成からテスト実行、AI コードレビュー、ステータスラベル同期、自動修正、定期再キックまでの流れは以下のとおりです。

```mermaid
sequenceDiagram
    autonumber
    actor Dev as 開発者
    participant PR as GitHub PR
    participant CI as ci.yml
    participant CR as CodeRabbit
    participant Labeler as ai-review-status.yml
    participant Autofix as coderabbit-autofix.yml
    participant Retry as asabon.github.io<br/>(ai-review-retry.yml)

    Dev->>PR: ブランチ push / PR 作成
    PR->>CI: pull_request
    CI-->>PR: uv sync --locked && uv run pytest -v

    PR->>CR: 自動レビュー起動
    alt 自動レビューがスキップされた場合 (< 10 stars 等)
        CR-->>PR: スキップコメント / check_run (skipped)
        PR->>Labeler: issue_comment / check_run
        Labeler-->>PR: ラベル付与 (ai: not-reviewed)
        Note over Retry,PR: 毎時17分 (55分クールダウン経過後)
        Retry->>PR: @coderabbitai review をコメント
        PR->>CR: 再レビュー開始
    end

    alt 指摘事項あり (changes_requested 等)
        CR-->>PR: pull_request_review (submitted)
        PR->>Labeler: pull_request_review / issue_comment
        Labeler-->>PR: ラベル更新 (ai: changes-requested)
        PR->>Autofix: pull_request_review (state != approved)
        Autofix->>Autofix: Antigravity SDK で修正 & uv run pytest 検証
        Autofix-->>PR: 修正コミット push & スレッド返信/Resolve
        Note over CR,PR: 新規コミットに対し再レビュー (または Retry 経由で再キック)
    else 指摘事項なし (clean)
        CR-->>PR: pull_request_review / サマリーコメント
        PR->>Labeler: pull_request_review / issue_comment
        Labeler-->>PR: ラベル更新 (ai: approved)
    end
```

---

## 3. ワークフロー一覧

### 3.1 `.github/workflows/ci.yml`（CI テスト）

- **目的**: サンプルコードのユニットテストを `uv` 環境で実行し、PR や `main` への変更に問題がないか検証します。
- **トリガー**:
  - `pull_request`（`branches: [main]`）
  - `push`（`branches: [main]`）
- **実行内容**:
  1. `actions/checkout@v4` でコードを取得
  2. `astral-sh/setup-uv@v5`（`enable-cache: true`）で `uv` をセットアップ
  3. `uv sync --locked` で依存関係をロックファイルどおりにインストール
  4. `uv run pytest -v` でテストを実行

---

### 3.2 `.github/workflows/ai-review-status.yml`（AI レビューステータス同期）

- **目的**: CodeRabbit のレビュー結果や PR の更新状況に応じて、排他的なステータスラベルを PR に付与・更新します。
- **トリガー**:
  - `issue_comment`（`created`, `edited` / `coderabbitai[bot]` のみ）
  - `pull_request_review`（`submitted` / `coderabbitai[bot]` のみ）
  - `check_run`（`completed` / `app.slug == 'coderabbitai'` のみ）
  - `pull_request`（`synchronize`）
- **権限 (`permissions`)**:
  - `pull-requests: write`（ラベル付与・削除、PR 情報取得）
  - `issues: write`（不足ラベルの自動作成）
  - `contents: read`
  - `checks: read`（`check_run` メタデータ参照）
- **Concurrency**:
  - `group: ai-review-status-${{ ... }}`（PR 単位または head SHA 単位でグループ化、`cancel-in-progress: false`）

#### 管理されるラベル

| ラベル | 色 | 付与条件 |
| :--- | :--- | :--- |
| `ai: not-reviewed` | `#cfd3d7` | 既存 AI ラベル付き PR への新規コミット push、または自動レビューのスキップ／一時停止 |
| `ai: skipped` | `#fbca04` | レート制限や `check_run` の失敗・タイムアウト等による中断 |
| `ai: changes-requested` | `#d93f0b` | `changes_requested` または actionable comments 検出時 |
| `ai: approved` | `#0e8a16` | 指摘事項なしでレビュー完了時 |

---

### 3.3 `.github/workflows/coderabbit-autofix.yml`（AI レビュー自動修正）

- **目的**: CodeRabbit が投稿した未解決のレビュー指摘（`nitpick` 以外）を Antigravity SDK で自動修正し、テスト通過後にコミット・push・スレッド解決を行います。
- **トリガー**:
  - `pull_request_review`（`types: [submitted]`）
  - **条件 (`if`)**: `github.event.review.user.login == 'coderabbitai[bot]' && github.event.review.state != 'approved'`
- **権限 (`permissions`)**:
  - `contents: write`（修正コミットの push）
  - `pull-requests: write`（レビューコメント返信・スレッド Resolve）
- **Concurrency**:
  - `group: coderabbit-autofix-${{ github.event.pull_request.number }}`（`cancel-in-progress: true`）
- **前提環境・Secrets**:
  - リポジトリ Secrets に `ANTIGRAVITY_API_KEY` の登録が必要です。
  - `test-command: "uv run pytest"` を実行するため、ジョブ内で事前に `astral-sh/setup-uv@v5` と `uv sync --locked` を実行しています。

---

### 3.4 外部連携: `asabon/asabon.github.io`（`ai-review-retry.yml`）

- **目的**: `asabon` / `asabon-lab` 配下の全リポジトリを横断監視し、レビューがスキップまたは未実施のままになっている PR に対して自動で `@coderabbitai review` を再キックします。
- **スケジュール**: 毎時 17 分（`cron: '17 * * * *'`）および手動実行（`workflow_dispatch`）
- **対象ラベル**: `ai: skipped`, `ai: changes-requested`（新コミットがある場合）, `ai: not-reviewed`
- **主なガード条件**:
  - クールダウン: 直近の AI アクティビティ（レビュー／コメント／再キック）から **55 分以上** 経過していること
  - コミット猶予: 最新コミットから **10 分以上** 経過していること（自動レビュー進行中との重複防止）
  - 実行上限: 1 回の実行につき全リポジトリ合計で **最大 1 件** までキック（1 時間あたりのレート制限保護）

---

## 4. 使用している主な GitHub Actions

| Action | 指定バージョン | 用途 | 備考 |
| :--- | :--- | :--- | :--- |
| `asabon/ai-review-status-labeler` | `@v1` | CodeRabbit の結果から PR ラベルを排他同期 | デフォルト設定（`provider: coderabbit`, `auto-create-labels: true`）で動作 |
| `asabon/antigravity-coderabbit-autofix` | `@main` | 未解決レビュー指摘の自動修正・検証・push | `max-attempts: 3`, `ignore-nitpicks: true`, `test-command: "uv run pytest"` を指定（タグ未作成のため `@main` 参照） |
| `astral-sh/setup-uv` | `@v5` | Python パッケージマネージャ `uv` の導入 | `enable-cache: true` でキャッシュ有効化 |
| `actions/checkout` | `@v4` | リポジトリのチェックアウト | `coderabbit-autofix.yml` では PR ブランチへ直接コミットするため `ref` と `fetch-depth: 0` を指定 |

---

## 5. 運用上の注意点

1. **`< 10 stars` の Public リポジトリにおける初回レビュー**
   スター数が 10 未満の Public リポジトリでは CodeRabbit の自動レビューがスキップされるため、PR 作成直後は `ai: not-reviewed` が付与されます。手動で `@coderabbitai review` をコメントするか、`asabon/asabon.github.io` の定期再キック（55 分クールダウン後）をお待ちください。
2. **`GITHUB_TOKEN` による push とワークフロー連鎖**
   `coderabbit-autofix.yml` はデフォルトの `GITHUB_TOKEN` を使用して修正コミットを push します。GitHub Actions の仕様により、`GITHUB_TOKEN` による push 自体は他の GitHub Actions ワークフロー（`pull_request: synchronize` 等）を連鎖起動しませんが、CodeRabbit の再レビューや定期監視オーケストレーターは通常どおり機能します。
3. **無限ループ防止**
   `antigravity-coderabbit-autofix` は `max-attempts: 3` により 1 つの PR あたりの自動修正コミット数を上限 3 回に制限しています。

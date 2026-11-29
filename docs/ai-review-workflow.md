# CodeRabbit × Antigravity PR レビュー＆自動修正ワークフロー

このドキュメントでは、CodeRabbit による AI コードレビュー、ステータスラベル同期、Antigravity SDK を用いた自動修正、および外部の定期監視による再キックを組み合わせた PR レビュー＆自動修正ワークフローの構成と使用 Actions をまとめています。

---

## 1. 全体構成図（アーキテクチャ）

リポジトリ内のワークフローと、外部の AI サービス・監視リポジトリがどのように連携して「レビュー → ラベル管理 → 自動修正 → 再レビュー」のループを構成しているかの全体像です。

```mermaid
flowchart LR
    Dev["開発者"] -->|"push / PR"| PR["PR"]

    subgraph Sandbox["Sandbox"]
        Labeler["状態更新"]
        Autofix["自動修正"]
    end

    subgraph OtherRepo["別リポジトリ"]
        Retry["定期監視"]
    end

    subgraph External["外部サービス"]
        CR["CodeRabbit"]
        AGY["Antigravity"]
    end

    PR -->|"PR通知"| CR
    CR -->|"結果通知"| Labeler
    Labeler -->|"ラベル更新"| PR

    Retry -->|"状態監視"| PR
    Retry -->|"再キック"| PR

    CR -->|"指摘あり"| Autofix
    Autofix <-->|"修正案"| AGY
    Autofix -->|"修正 push"| PR
```

> ※ 時系列の処理順は [2. 処理シーケンス（連携フロー）](#2-処理シーケンス連携フロー) を、各ブロックに対応するワークフローファイル・Action 名は [3. ワークフロー一覧](#3-ワークフロー一覧) および [4. 使用している主な GitHub Actions](#4-使用している主な-github-actions) を参照してください。

---

## 2. 処理シーケンス（連携フロー）

Pull Request の作成から AI コードレビュー、ステータスラベル同期、自動修正、定期再キックまでの流れは以下のとおりです。

```mermaid
sequenceDiagram
    autonumber
    actor Dev as 開発者
    participant PR as GitHub PR
    participant CR as CodeRabbit
    participant Labeler as ai-review-status.yml
    participant Autofix as coderabbit-autofix.yml
    participant Retry as asabon.github.io<br/>(ai-review-retry.yml)

    Dev->>PR: ブランチ push / PR 作成
    PR->>CR: PR イベント通知 (レビュー実行 or スキップ)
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

### 3.1 `.github/workflows/ai-review-status.yml`（状態更新）

- **役割**: CodeRabbit 関連イベントや PR 更新を検知し、[`asabon/ai-review-status-labeler`](https://github.com/asabon/ai-review-status-labeler)（`@v1`）を呼び出してステータスラベルを同期します（ラベル定義・判定ロジックはリンク先の Action 本体に準拠）。
- **トリガー**:
  - `issue_comment`（`created`, `edited` / `coderabbitai[bot]` のみ）
  - `pull_request_review`（`submitted` / `coderabbitai[bot]` のみ）
  - `check_run`（`completed` / `app.slug == 'coderabbitai'` のみ）
  - `pull_request`（`synchronize`）
- **権限 (`permissions`)**:
  - `pull-requests: write` / `issues: write` / `contents: read` / `checks: read`
- **Concurrency**:
  - `group: ai-review-status-${{ ... }}`（PR 単位または head SHA 単位で直列実行、`cancel-in-progress: false`）

---

### 3.2 `.github/workflows/coderabbit-autofix.yml`（自動修正）

- **役割**: CodeRabbit のレビュー提出（承認以外）を検知し、[`asabon/antigravity-coderabbit-autofix`](https://github.com/asabon/antigravity-coderabbit-autofix)（`@main`）を呼び出して自動修正を行います（修正・スレッド解決の動作仕様はリンク先の Action 本体に準拠）。
- **トリガー**:
  - `pull_request_review`（`submitted`）
  - **条件 (`if`)**: `github.event.review.user.login == 'coderabbitai[bot]' && github.event.review.state != 'approved'`
- **権限 (`permissions`)**:
  - `contents: write` / `pull-requests: write`
- **Concurrency**:
  - `group: coderabbit-autofix-${{ github.event.pull_request.number }}`（`cancel-in-progress: true`）
- **Sandbox 側の設定・前提**:
  - リポジトリ Secrets に `ANTIGRAVITY_API_KEY` の登録が必要です（ただし Fork からの PR では `pull_request_review` が読み取り専用の `GITHUB_TOKEN` かつリポジトリ Secrets なしで実行されるため、キーを登録しても自動修正は動作せず手動対応が必要です）。
  - `test-command: "uv run pytest"` を実行するため、事前に `astral-sh/setup-uv@v5` と `uv sync --locked` を実行しています。
  - 入力パラメータとして `max-attempts: 3`、`ignore-nitpicks: true` を指定しています。

---

### 3.3 外部連携: [`asabon/asabon.github.io`](https://github.com/asabon/asabon.github.io)（`ai-review-retry.yml`）

- **役割**: `asabon` / `asabon-lab` 配下を定期監視（毎時 17 分）し、`ai: skipped` / `ai: not-reviewed` 等が付いた PR に対して自動で `@coderabbitai review` を再キックする外部ワークフローです（詳細な判定条件はリンク先リポジトリの定義に準拠）。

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
   `coderabbit-autofix.yml` はデフォルトの `GITHUB_TOKEN` を使用して修正コミットを push します。GitHub の仕様により、`GITHUB_TOKEN` を用いた PR 更新では承認が必要な（approval-required）`pull_request: synchronize` ワークフロー実行が作成されますが、CodeRabbit の再レビューや定期監視オーケストレーターは通常どおり機能します。
3. **無限ループ防止**
   `antigravity-coderabbit-autofix` に `max-attempts: 3` を指定していますが、Action 側はチェックアウト履歴の直近 50 コミット以内にある一致コミットのみをカウントする仕様です。ベースブランチから引き継いだコミットが含まれる場合や、3 回目の自動修正後に 50 コミット以上進んだ場合は再度実行が許可され得るため、厳密な PR 単位の上限ではありません。

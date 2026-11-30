# CodeRabbit PR レビュー＆ステータス管理ワークフロー

このドキュメントでは、CodeRabbit による AI コードレビュー、ステータスラベル同期、および外部の定期監視による再キックを組み合わせた PR レビュー＆ステータス管理ワークフローの構成と使用 Actions をまとめています。

---

## 1. 全体構成図（アーキテクチャ）

リポジトリ内のワークフロー、別リポジトリの定期監視、および外部の CodeRabbit サービスがどのように連携しているかの全体像です。

```mermaid
flowchart LR
    Dev["開発者"] -->|"push / PR"| PR["PR"]

    subgraph Sandbox["Sandbox"]
        Labeler["状態更新"]
    end

    subgraph OtherRepo["別リポジトリ"]
        Retry["定期監視"]
    end

    subgraph External["外部サービス"]
        CR["CodeRabbit"]
    end

    PR -->|"PR通知"| CR
    CR -->|"結果通知"| Labeler
    Labeler -->|"ラベル更新"| PR

    Retry -->|"状態監視"| PR
    Retry -->|"再キック"| PR
```

> ※ 時系列の処理順は [2. 処理シーケンス（連携フロー）](#2-処理シーケンス連携フロー) を、各ブロックに対応するワークフローファイル・Action 名は [3. ワークフロー一覧](#3-ワークフロー一覧) および [4. 使用している主な GitHub Actions](#4-使用している主な-github-actions) を参照してください。

---

## 2. 処理シーケンス（連携フロー）

Pull Request の作成から AI コードレビュー、ステータスラベル同期、定期再キックまでの流れは以下のとおりです。

```mermaid
sequenceDiagram
    autonumber
    actor Dev as 開発者
    participant PR as GitHub PR
    participant CR as CodeRabbit
    participant Labeler as ai-review-status.yml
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
        Dev->>PR: 修正コミットを push
        PR->>Labeler: pull_request (synchronize)
        Labeler-->>PR: ラベル更新 (ai: not-reviewed)
        Note over CR,PR: 新規コミットに対し再レビュー (または Retry 経由で再キック)
    else 指摘事項なし (clean)
        CR-->>PR: pull_request_review / サマリーコメント
        PR->>Labeler: pull_request_review / issue_comment
        Labeler-->>PR: ラベル更新 (ai: approved)
    end
```

> ※ Fork PR で通常の読み取り専用 `GITHUB_TOKEN` が使われる場合、`pull_request (synchronize)` および `pull_request_review` 時に `Labeler` はラベルを更新できず、別のイベント（`issue_comment` / `check_run`）で更新されるまで直前のラベルが残ります。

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

### 3.2 外部連携: [`asabon/asabon.github.io`](https://github.com/asabon/asabon.github.io)（`ai-review-retry.yml`）

- **役割**: `asabon` / `asabon-lab` 配下を定期監視（毎時 17 分）し、`ai: skipped` / `ai: not-reviewed` 等が付いた PR に対して自動で `@coderabbitai review` を再キックする外部ワークフローです（詳細な判定条件はリンク先リポジトリの定義に準拠）。

---

## 4. 使用している主な GitHub Actions

| Action | 指定バージョン | 用途 | 備考 |
| :--- | :--- | :--- | :--- |
| `asabon/ai-review-status-labeler` | `@v1` | CodeRabbit の結果から PR ラベルを排他同期 | デフォルト設定（`provider: coderabbit`, `auto-create-labels: true`）で動作 |

---

## 5. 運用上の注意点

1. **`< 10 stars` の Public リポジトリにおける初回レビューと定期再キックの回数制限**
   スター数が 10 未満の Public リポジトリでは CodeRabbit の自動レビューがスキップされるため、PR 作成直後は `ai: not-reviewed` が付与されます。手動で `@coderabbitai review` をコメントするか、`asabon/asabon.github.io` の定期再キックをお待ちください。
   なお、`asabon/asabon.github.io` の定期監視ワークフローは **1 回の実行につき最大 1 件** のみレビューを再キックする仕様です。対象となる PR が複数ある場合は他の PR が次回以降の定期実行へ繰り越されるため、55 分のクールダウン経過後の次の実行で必ずしも即座に再キックされるとは限りません（追加の待機時間が発生する場合があります）。
2. **Fork PR における `synchronize` / `pull_request_review` 時のラベル遷移**
   Fork からの PR で通常の読み取り専用 `GITHUB_TOKEN` が使われる場合、`pull_request (synchronize)` および `pull_request_review` イベントでは `ai-review-status-labeler` がラベルを更新できないため、別のイベント（`issue_comment` / `check_run`）によって更新されるまで直前のラベルが残ります。

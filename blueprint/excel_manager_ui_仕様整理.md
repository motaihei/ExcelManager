# ExcelManager UI 仕様整理

## 1. 現在の状況

### 1.1 プロジェクト構成

ExcelManager は、FastAPI backend と Electron + React frontend を分離した構成になっている。

```text
excel-manager/
├─ backend/   # FastAPI / Python API
├─ frontend/  # Electron + React + TypeScript UI
├─ blueprint/ # 仕様・設計メモ
├─ temp_sample_ui/ # UI見た目参考用HTMLモック
├─ .gitignore
├─ AGENTS.md
└─ README.md
```

### 1.2 Backend の現状

Backend は FastAPI によりローカル API サーバーとして実装されている。

現在実装済みの主な機能は以下。

- Excel COM による現在開いている Excel ブック一覧の定期収集
- 収集結果のメモリ保持
- 保存済みブック情報の SQLite への upsert
- 現在ブック一覧 API
- 実行時設定取得 API
- 実行時設定更新 API
- ログ出力
- DB 初期化

現在実装済みの API は以下。

| メソッド | パス | 用途 |
|---|---|---|
| GET | `/` | ヘルスチェック |
| GET | `/workbooks/current` | 現在開いている Excel ブック一覧の取得 |
| GET | `/settings` | 現在の実行時設定取得 |
| PUT | `/settings` | 実行時設定の部分更新 |

### 1.3 Frontend の現状

Frontend は Electron + React + TypeScript + TSX 構成で作成済み。

現在実装済みの主な内容は以下。

- Electron Main process
- Preload script
- React Renderer
- Excel ブック一覧ページ
- Excel ブック一覧テーブル
- モックデータ表示
- API 呼び出し層の雛形
- 型定義の雛形
- グローバル CSS
- `.env.example` に API 接続先定義

現在の UI は、FastAPI 実データではなくモックデータを表示している。

### 1.4 UI 開発方針

UI は Electron 上で表示する React アプリとして設計する。

Codex の browser use で Electron の Web 表示を操作・確認しながら、画面の微調整を進める前提とする。

UI の目的は、モダンな LP 風 UI ではなく、Tkinter の Treeview / Listbox に近い、業務ツール向けの実用的で情報密度の高い表示を実現することである。

そのため、UI 仕様は以下を重視する。

- 画面上で確認しやすい状態表示
- 操作対象が明確な高密度テーブル設計
- エラー・未収集・Excel 未起動などの状態を UI 上で判別できること
- FastAPI の現在仕様に合わせた型・レスポンス変換
- 将来の保存・閉じる・フォルダ探索機能を拡張しやすい構成
- 一覧テーブルで可能な限り多くの行を表示できること

---

## 2. UI の目的

ExcelManager UI の目的は、ローカル PC 上で開いている Excel ブックの状態を一覧表示し、将来的には保存・クローズ・フォルダ探索・履歴確認などの操作を行えるようにすることである。

初期 UI では、現在開いている Excel ブックの一覧表示と状態確認を主目的とする。

---

## 3. 初期 UI の対象範囲

### 3.1 対象にする機能

初期 UI で対象にする機能は以下。

| 機能 | 対象 |
|---|---|
| 現在ブック一覧表示 | 対象 |
| API 接続状態表示 | 対象 |
| 最終収集日時表示 | 対象 |
| 収集間隔表示 | 対象 |
| 直近収集エラー表示 | 対象 |
| 手動再読み込み | 対象 |
| 保存済み / 未保存表示 | 対象 |
| 読み取り専用表示 | 対象 |
| 未保存ブック表示 | 対象 |
| 設定表示 | 対象 |
| 設定更新 | 対象（設定ウインドウ＋保存ボタン） |
| 自動更新 | 対象 |
| メインメッセージ表示 | 対象 |
| ログ表示ウインドウ | 対象 |
| UIログファイル出力 | 対象 |
| UI標準出力ログ | 対象 |
| チェックボックス列 | 対象 |
| 行選択表示 | 対象 |

### 3.2 初期 UI では対象外にする機能

以下は初期 UI の対象外とし、将来機能として扱う。

- ブック保存
- ブックを閉じる
- 保存して閉じる
- Excel ブックを開く
- フォルダ配下の Excel ブック探索
- 探索ジョブ状態確認
- 探索エラー詳細表示
- 履歴管理
- exe 化
- FastAPI プロセスの自動起動
- 認証・権限制御

ただし、将来の操作列や複数選択操作を追加できるように、テーブル設計上の余地は残す。

---

## 4. API 仕様との対応

### 4.1 GET `/workbooks/current`

現在開いている Excel ブック一覧を取得する。

レスポンス形式は以下。

```json
{
  "success": true,
  "data": {
    "collected_at": "2026-05-01T10:30:00+09:00",
    "collection_interval_seconds": 60,
    "last_error": null,
    "workbooks": [
      {
        "name": "sample.xlsx",
        "full_path": "C:\\path\\sample.xlsx",
        "saved": true,
        "read_only": false,
        "temporary_id": null
      }
    ]
  },
  "error": null
}
```

### 4.2 UI 側で扱うブック型

Backend API のフィールド名は snake_case、React 側は camelCase とする。

```ts
export type ExcelBook = {
  id: string
  name: string
  fullPath: string | null
  saved: boolean
  readOnly: boolean
  temporaryId: string | null
}
```

### 4.3 UI 側の一覧取得結果型

```ts
export type CurrentWorkbooksView = {
  collectedAt: string | null
  collectionIntervalSeconds: number
  lastError: ApiError | null
  workbooks: ExcelBook[]
}
```

### 4.4 ID の扱い

保存済みブックは `full_path` を ID として扱う。

未保存ブックは `temporary_id` を ID として扱う。

```ts
const id = workbook.full_path ?? workbook.temporary_id
```

`full_path` と `temporary_id` の両方がない場合は通常発生しない想定だが、UI 側では防御的に `name` と index を組み合わせた暫定 ID を使用する。

---

## 5. 画面構成

### 5.0 設定ウインドウ

設定ウインドウはモーダルとして表示する。

仕様は以下。

- メイン画面から開く
- 小サイズのモーダルウインドウ
- 設定変更は即時反映しない
- 「保存」ボタン押下時に設定を反映する

初期設定項目は以下。

- UI更新間隔（秒）
- 自動更新ON/OFF
- Backend収集間隔（表示＋変更）

設定項目はUI用とBackend用を明確に分離する

### 5.1 メイン画面

初期 UI は単一画面とする。

画面名：Excel ブック一覧画面

主な構成は以下。

```text
┌────────────────────────────────────────────┐
│ ヘッダー（上部固定）                         │
│ ExcelManager / API接続状態                   │
│ 定期更新チェックボックス / 一覧更新ボタン     │
├────────────────────────────────────────────┤
│ ステータス領域                              │
│ 最終収集日時 / 収集間隔 / 件数 / last_error │
├────────────────────────────────────────────┤
│ メッセージ領域（編集不可テキストエリア）     │
│ 状態メッセージ表示（API未接続/未収集/空等）  │
├────────────────────────────────────────────┤
│ 操作ボタン領域                              
│ 一覧更新 などを横並びで配置              │
├────────────────────────────────────────────┤
│ Excelブック一覧テーブル                     │
│ 選択 / ブック名 / フルパス / 保存状態 / 読専 │
├────────────────────────────────────────────┤
│ ログウインドウ見出し（常時表示）             │
│ クリックで展開・折り畳み                    │
└────────────────────────────────────────────┘
```

### 5.2 ヘッダー

- 設定ボタンを配置し、クリックで設定ウインドウを開く

ヘッダーは画面上部に固定表示する。

表示項目は以下。

- アプリ名：ExcelManager
- 画面タイトル：Excel ブック一覧
- API 接続状態
- 定期更新チェックボックス
- 一覧更新ボタン

ボタン配置は以下とする。

- 「定期更新」チェックボックスを左上に配置する
- 「一覧更新」ボタンを「定期更新」チェックボックスの右隣に配置する
- 手動再読み込みボタンの名称は「一覧更新」とする
- ボタンは大きすぎず、業務アプリらしい控えめな見た目にする
- 「列幅調整」ボタンは設置しない

API 接続状態は色付き表示とし、以下の表示を想定する。

| 状態 | 表示 |
|---|---|
| 未確認 | 接続確認中 |
| 接続成功 | API接続中 |
| 接続失敗 | API未接続 |

### 5.3 ステータス領域

表示項目は以下。

| 項目 | 内容 |
|---|---|
| 最終収集日時 | `collected_at` |
| 収集間隔 | `collection_interval_seconds` 秒 |
| ブック数 | `workbooks.length` |
| 直近収集エラー | `last_error` |

`collected_at` が `null` の場合は「未収集」と表示する。

`last_error` が `null` の場合は「エラーなし」と表示する。

ステータス領域はカードUIではなく、業務アプリ風の横並びステータスバーとして表示する。

### 5.3.1 メッセージ領域

メッセージ領域は常時表示する。

仕様は以下とする。

- メインウインドウ内に表示する
- 編集不能のテキストエリアとして表示する
- API未接続、未収集、ブックなし、取得失敗などの状態メッセージを表示する
- アラートやポップアップは使用しない
- 複数行表示とし、状態変化をログ風に確認できるようにする
- 高さは低めに抑え、一覧テーブル領域を広く確保する

### 5.3.2 ログウインドウ

ログウインドウは、メッセージ領域とは別コンポーネントとして扱う。

仕様は以下とする。

- ログウインドウのキャプションは常に表示する
- キャプションをクリックして展開・折り畳みできるようにする
- 初期状態は折り畳み状態とする
- 展開時のみログ本文を表示する
- ログ本文は編集不能の複数行テキスト表示とする
- 展開時も一覧領域を過度に圧迫しない高さにする

### 5.4 ブック一覧テーブル

初期表示列は以下。

| 列 | 表示内容 |
|---|---|
| 選択 | チェックボックス |
| ブック名 | `name` |
| フルパス | `fullPath`。未保存の場合は「未保存ブック」と表示 |
| 保存状態 | 「保存済み / 未保存」 |
| 読み取り専用 | 「読専 / 通常」 |

テーブル表示仕様は以下。

- Tkinter の Treeview / Listbox のような高密度な業務ツール UI を目指す
- モダンなカードUIや余白の多いLP風デザインにはしない
- テーブルは罫線あり
- 行の高さは低め
- フォントサイズは小さめ〜標準
- ヘッダー行を明確に表示する
- セル内テキストは左寄せ
- 数値や状態は必要に応じて中央寄せ
- 行ホバー時に薄く強調する
- 選択行は背景色で明確に表示する
- チェックボックス列を左端に配置する
- テーブルヘッダーは固定表示する
- ページングは行わず、全件表示する
- スクロールはテーブル領域のみで行う
- 縦スクロール領域を固定する
- 横幅はウインドウからのはみ出しを許容し、横スクロールで対応する
- 初回一覧取得時に列幅の自動調整を行う
- 自動更新時は列幅の再調整は行わない
- 設定により「毎回自動調整」を有効にできる
- フルパス列は、文字列幅がセル幅を超える場合のみ省略表示する
- フルパス全文はホバー時のツールチップで確認できるようにする
- 保存状態と読み取り専用は色付きバッジで表示する
- 保存状態は「保存済み」を緑系、「未保存」を赤系で表示する
- 読み取り専用は強調しすぎないグレー系で表示する
- 読み取り専用列は固定幅とし、「読専」に合わせた幅とする
- 列ヘッダ境界のダブルクリックで左側列の幅を自動調整する

行選択仕様は以下。

- 行クリックで選択状態としてハイライトする
- 行クリック時にチェックボックスも連動してON/OFFされる
- チェックボックスクリック時は行選択状態も変更する
- 初期実装では単一選択とする（チェックは複数可能）
- ヘッダチェックボックスで全選択 / 全解除を行える
- 将来的には複数選択による保存・閉じる操作を実装する前提とする

将来操作のために、操作列を追加できる余地は残す。

初期段階では、保存・閉じるボタンは実処理がないため、非表示または disabled 扱いにする。

---

## 6. 状態別 UI 表示

### 6.1 API 接続成功・ブックあり

- ステータス領域に最終収集日時、収集間隔、件数を表示する
- テーブルにブック一覧を表示する

### 6.2 API 接続成功・ブックなし

Excel 未起動または開いているブックがない状態として扱う。

表示例：

```text
現在開いている Excel ブックはありません。
```

### 6.3 未収集状態

`collected_at` が `null` の場合は、サーバー起動直後などでまだ収集が完了していない状態として扱う。

表示例：

```text
まだ収集が完了していません。
```

エラー扱いにはしない。

### 6.4 API 接続失敗

FastAPI が起動していない、URL が間違っている、CORS 等で取得できない場合は API 未接続として表示する。

表示例：

```text
API に接続できません。FastAPI が起動しているか確認してください。
```

初期接続先は以下。

```text
http://localhost:8000
```

### 6.5 `success=false`

API レスポンスの `success` が `false` の場合は、`error.message` を表示する。

HTTP ステータスは原則 200 のため、UI 側では HTTP 成否だけではなくレスポンスボディの `success` を必ず確認する。

### 6.6 `last_error` あり

API 自体は成功していても、バックグラウンド収集に直近エラーがある場合は `last_error` を表示する。

これは画面全体の致命的エラーではなく、収集状態の注意表示として扱う。

---

## 7. データ取得仕様

### 7.1 初期表示時

画面表示時に `GET /workbooks/current` を1回実行する。

### 7.2 手動再読み込み

「一覧更新」ボタン押下時に `GET /workbooks/current` を再実行する。

### 7.3 自動更新

初期 UI では自動更新を実装する。

自動更新仕様は以下とする。

- デフォルトで自動更新 ON とする
- ヘッダーの「定期更新」チェックボックスで ON/OFF を切り替えられるようにする
- 更新間隔は初期値 30 秒とする
- UI更新間隔はBackend収集間隔とは独立して扱う
- 手動再読み込み中または自動更新中に、次の取得を重複実行しない
- 自動更新による取得失敗時もアプリは落とさず、メッセージ領域とログに記録する
- アラート・ポップアップは使用しない

初期実装では単純なポーリングとし、バックオフ制御や高度な制御は行わない。

---

## 8. UI 実装方針

### 8.1 コンポーネント構成

現状の構成をベースにしつつ、メッセージ領域とログウインドウを追加する。

```text
frontend/src/renderer/src/
├─ App.tsx
├─ main.tsx
├─ pages/
│  └─ ExcelBooksPage.tsx
├─ components/
│  ├─ ExcelBookTable.tsx
│  ├─ MessagePanel.tsx
│  └─ LogPanel.tsx
├─ services/
│  └─ excelBookService.ts
├─ types/
│  └─ excelBook.ts
└─ styles/
   └─ global.css
```

### 8.2 責務分離

| ファイル | 責務 |
|---|---|
| `ExcelBooksPage.tsx` | 画面状態管理、API呼び出し、イベント処理 |
| `ExcelBookTable.tsx` | ブック一覧表示、行選択、表示用バッジ |
| `MessagePanel.tsx` | メインメッセージ領域の表示 |
| `LogPanel.tsx` | ログウインドウの表示、展開・折り畳み |
| `excelBookService.ts` | API通信、レスポンス変換 |
| `excelBook.ts` | 型定義 |
| `global.css` | Tailwind CSS / DaisyUI の読み込みと最小限の全体調整 |

### 8.3 API 呼び出し方針

React コンポーネントに `fetch` を直書きしない。

`excelBookService.ts` に API 通信とレスポンス変換を集約する。

### 8.4 設定ファイル管理方針

UIの設定はJSONファイルで管理する。

- schemaVersion を持たせる
- 設定ファイル破損時はデフォルト値で起動する
- 破損した設定ファイルは settings.invalid.<timestamp>.json としてバックアップする
- 保存時は一時ファイル経由で atomic replace を行う

保存先は以下とする。

```text
config/settings.json
```

仕様は以下とする。

- アプリ起動時に設定ファイルを読み込む
- 設定ファイルが存在しない場合はデフォルト値で生成する
- 設定はRendererから直接書き込まず、必要に応じてIPC経由でMain processから保存する
- 設定変更は即時反映せず、「保存」ボタン押下時に反映する

設定例：

```json
{
  "schemaVersion": 1,
  "uiRefreshIntervalSeconds": 30,
  "autoRefreshEnabled": true
}
```

### 8.4.1 環境変数

API ベース URL は以下を使用する。

```text
VITE_API_BASE_URL=http://localhost:8000
```

取得できない場合のデフォルト値も `http://localhost:8000` とする。

### 8.4.2 型設計方針

API レスポンス型と UI 表示型は分離する。

理由は、Backend API が snake_case、React UI 側が camelCase で扱うためである。

共通 API レスポンス型として `ApiResponse<T>` を定義する。

```ts
export type ApiResponse<T> = {
  success: boolean
  data: T | null
  error: ApiError | null
}
```

エラー情報は `ApiError` として定義する。`error` と `last_error` の両方で使用する。

```ts
export type ApiError = {
  code: string
  message: string
  occurredAt: string | null
}
```

Backend API のブック情報型は `WorkbookApi` として定義する。

```ts
export type WorkbookApi = {
  name: string
  full_path: string | null
  saved: boolean
  read_only: boolean
  temporary_id: string | null
}
```

UI 表示用のブック情報型は `ExcelBook` として定義する。

```ts
export type ExcelBook = {
  id: string
  name: string
  fullPath: string | null
  saved: boolean
  readOnly: boolean
  temporaryId: string | null
}
```

Backend API の一覧データ型は `CurrentWorkbooksApiData` として定義する。

```ts
export type CurrentWorkbooksApiData = {
  collected_at: string | null
  collection_interval_seconds: number
  last_error: ApiErrorApi | null
  workbooks: WorkbookApi[]
}
```

UI 表示用の一覧データ型は `CurrentWorkbooksView` として定義する。

```ts
export type CurrentWorkbooksView = {
  collectedAt: string | null
  collectionIntervalSeconds: number
  lastError: ApiError | null
  workbooks: ExcelBook[]
}
```

API 側のエラー型と UI 側のエラー型も snake_case / camelCase の違いを吸収する。

```ts
export type ApiErrorApi = {
  code: string
  message: string
  occurred_at: string | null
}
```

状態管理用の union 型を定義する。

```ts
export type FetchStatus = 'idle' | 'loading' | 'success' | 'error'
export type ApiStatus = 'checking' | 'connected' | 'disconnected'
export type UiLogLevel = 'info' | 'warning' | 'error'
export type UiLogEventType = 'API' | 'USER' | 'SYSTEM'
```

ログ 1 件の型は `UiLogEntry` として定義する。

```ts
export type UiLogEntry = {
  id: string
  occurredAt: string
  level: UiLogLevel
  eventType: UiLogEventType
  message: string
}
```

### 8.4.3 props 設計方針

`MessagePanel` は最新数件のログを表示する。

props は以下とする。

```ts
export type MessagePanelProps = {
  logs: UiLogEntry[]
}
```

表示件数は初期実装ではコンポーネント内部で固定する。

`LogPanel` はログ一覧と展開状態を受け取る。

props は以下とする。

```ts
export type LogPanelProps = {
  logs: UiLogEntry[]
  expanded: boolean
  onToggle: () => void
}
```

展開・折り畳み状態は親コンポーネントである `ExcelBooksPage` が管理する。

`ExcelBookTable` はブック一覧と選択状態を受け取る。

props は以下とする。

```ts
export type ExcelBookTableProps = {
  books: ExcelBook[]
  selectedId: string | null
  onSelect: (id: string) => void
}
```

初期 UI では表示と単一行選択のみを扱う。保存・閉じる等の操作 props は初期実装では定義しない。

保存状態・読み取り専用の表示文字列は `ExcelBookTable` 内で変換する。

### 8.4.4 service 層設計方針

API 取得関数名は `fetchCurrentWorkbooks()` とする。

```ts
export async function fetchCurrentWorkbooks(): Promise<CurrentWorkbooksView>
```

service 層の責務は以下とする。

- `GET /workbooks/current` の呼び出し
- `ApiResponse<CurrentWorkbooksApiData>` の受け取り
- `success=false` の検出
- snake_case から camelCase への変換
- `WorkbookApi` から `ExcelBook` への変換
- 保存済みブックは `full_path`、未保存ブックは `temporary_id` を使った `id` の生成

service 層は失敗時に例外を throw する。

HTTP 失敗、通信失敗、`success=false` はいずれも Page 側では取得失敗として扱う。

日時表示の整形は service 層では行わず、UI 側で行う。

### 8.5 状態管理方針

初期 UI では `ExcelBooksPage` に状態を集約する。

保持する主な状態は以下。

- `books`
- `fetchStatus`（loading / success / error）
- `apiStatus`（checking / connected / disconnected）
- `collectedAt`
- `collectionIntervalSeconds`
- `lastError`
- `selectedId`
- `checkedIds`
- `autoRefreshEnabled`
- `isFetching`
- `hasAdjustedColumnWidth`
- `logs`
- `isLogExpanded`

状態管理方針は以下とする。

- API取得状態は明示的に state で持つ
- 自動更新タイマーは `useEffect + setInterval` で実装する
- 多重取得防止は `isFetching` フラグで制御する
- 状態更新は取得結果による全置き換えを基本とする
- ただし、自動更新時にデータ内容が変わらない場合は、表示データの state 更新を抑制して再描画を減らす
- データ比較は配列全体の shallow 比較を基本とする
- API取得失敗時は前回データを保持する
- 自動更新OFF時はタイマーを完全に停止する
- 初期実装では単一のフォーカス行を `selectedId` で管理する
- チェック状態は将来の複数操作を見据えて `checkedIds` で管理する
- 更新後も `selectedId` と `checkedIds` は可能な限り維持する
- 更新後に対象IDが存在しない場合は、その選択・チェック状態を解除する

### 8.6 ログ管理方針

ログは UI 表示用ログと、UI プロジェクトのファイルログ・標準出力ログに分けて扱う。

### 8.6.1 UI 表示用ログ

UI 表示用ログは専用 state の配列として保持する。

仕様は以下とする。

- メッセージ領域とログウインドウは同じログデータを参照する
- ログは最大 100 件まで保持する
- 100 件を超えた場合は古いログから削除する
- ログ件数上限到達時に、削除ログは記録しない
- API取得成功、取得失敗、自動更新、手動更新、未収集、ブックなしなどをログに記録する
- 初期ロード成功はログに記録する
- `last_error` は UI 表示用ログにも記録する
- 同じエラーが連続しても、初期実装では重複抑制しない

ログレベルは以下の 3 種類とする。

```ts
export type UiLogLevel = 'info' | 'warning' | 'error'
```

ログ 1 件の型は以下とする。

```ts
export type UiLogEventType = 'API' | 'USER' | 'SYSTEM'

export type UiLogEntry = {
  id: string
  occurredAt: string
  level: UiLogLevel
  eventType: UiLogEventType
  message: string
}
```

表示方針は以下とする。

- ログレベルごとに表示を分ける
- `error` は強調色で表示する
- `warning` も `info` と区別できる色で表示する
- ログにはタイムスタンプを必ず付与する
- ログにはイベント種別（API / USER / SYSTEM）を付与する
- メッセージ領域には主に `info` と `warning` を表示する
- 致命的エラーは専用メッセージとして強調表示する

### 8.6.2 エラー分類

API エラーは以下に分けて扱う。

| 種別 | 内容 | 表示方針 |
|---|---|---|
| 通信エラー | FastAPI 未起動、接続失敗、ネットワーク失敗など | 固定メッセージを表示する |
| API業務エラー | `success=false` のレスポンス | API の `error.message` を表示する |
| 収集エラー | `last_error` が存在する状態 | 注意表示として表示し、ログにも記録する |
| 致命的エラー | JSON 不正、想定外レスポンス、型不整合など | 専用メッセージとして強調表示する |

通信エラー時の固定メッセージ例は以下。

```text
API に接続できません。FastAPI が起動しているか確認してください。
```

致命的エラーでも Electron アプリは落とさず、画面内メッセージとログに記録する。

ログ出力の制御は service 層ではなく、主に Page 側で行う。service 層は API 呼び出しとレスポンス変換、例外送出を担当する。

成功ログ（info）はノイズを避けるため間引き対象とする。ただし、初期ロード成功、手動更新成功、状態変化を伴う成功は記録する。

### 8.6.3 UIプロジェクトのファイルログ・標準出力ログ

UI プロジェクトでも logs フォルダを作成し、ログファイルへの出力を行う。

- アプリ起動時に既存ログは破棄し、新規作成する
- アプリ起動中はログローテーションは行わない
- 実行中は追記のみ行う

想定する配置は以下。

```text
logs/excel_manager_ui.log
```

ファイルログの対象は以下。

- Electron アプリ起動
- Renderer 起動
- preload 疎通
- 一覧更新ボタン押下
- 定期更新 ON/OFF 切り替え
- API リクエスト開始
- API リクエスト成功
- API リクエスト失敗
- `success=false` の API 業務エラー
- `last_error` の検出
- 行選択
- チェックボックス操作
- ソート操作
- ログウインドウ展開・折り畳み
- 想定外エラー

標準出力にもログを出力する。

- 開発中は標準出力で確認できるようにする
- ファイルログと標準出力は同じイベントを基本とする
- 将来的にはログレベル設定で出力対象を調整できるようにする

実装上、Renderer から直接ファイルへ書き込まず、必要に応じて preload / IPC を経由して Main process 側でファイルログを出力する。

初期実装で IPC ログ出力が重くなる場合は、まず UI 表示用ログと標準出力を優先し、ファイルログは Main process 側の起動・終了・重大イベントから段階的に実装してもよい。

### 8.7 テーブル実装方針

列幅自動調整は初回取得時のみ実行する。

仕様は以下とする。

- 初回取得時のみ `hasAdjustedColumnWidth` 等のフラグで自動調整済み状態を管理する
- 自動更新では列幅を再調整しない
- 列幅自動調整は DOM 計測ベースで行う
- 列幅は各列の最大文字列幅を基準に決める
- 列ヘッダ境界のダブルクリックで対象列の幅を内容に合わせて自動調整する
- フルパス省略は CSS の `text-overflow: ellipsis` を使用する
- フルパス全文表示は HTML の `title` 属性を使用する
- テーブル行の React key には `id` を使用する
- 初期実装では行コンポーネントの `memo` 化は行わない
- 最大表示件数の上限は設けない
- 自動更新時もスクロール位置を保持する
- 更新中もテーブルは操作可能なままとする
- 自動更新中にユーザー操作があっても次回更新の遅延制御は行わない

テーブル高さは固定 px ではなく、画面サイズに応じた可変領域とする。

- テーブル領域は `calc(100vh - ヘッダー・ステータス・メッセージ・ログ見出し等の高さ)` のような考え方で確保する
- 画面内で一覧テーブル領域を最大化する
- 縦スクロールはテーブル領域内で行う

### 8.8 スタイル方針

UI スタイルには DaisyUI を採用する。

方針は以下とする。

- Tailwind CSS + DaisyUI を導入する
- 基本的なボタン、バッジ、チェックボックス、パネル、テーブルの見た目は DaisyUI を利用する
- `global.css` は Tailwind CSS の読み込みと最小限の全体調整に限定する
- 独自 CSS は、固定ヘッダー、テーブルスクロール、列幅、省略表示、低い行高、罫線、選択行表示など DaisyUI だけでは扱いづらい部分に限定する
- DaisyUI を採用しても、見た目は LP 風・カード UI 風にせず、デスクトップ業務アプリ風に調整する

---

## 9. UI インタラクション仕様

### 9.1 行選択・チェック

- 行クリックでチェック状態も連動する
- チェックボックス操作時は行選択も同期する
- ヘッダチェックボックスで全選択 / 全解除可能

### 9.2 操作フィードバック

- 一覧更新中はボタンを disabled にする
- 手動更新時のみローディングインジケータを表示する
- 自動更新時はインジケータは表示しない
- 自動更新OFF時は「停止中」などの明示表示を行う
- APIエラー時も前回成功データは保持し、グレーアウトは行わない

### 9.3 ダブルクリック動作

- 行ダブルクリックでブック操作（将来）を想定
- 初期はログ出力のみ行う

### 9.4 ログ表示

- ログは末尾に追加する
- 最新のログは常に下部に追加する
- 展開時のみ自動スクロールで最新に追従する
- メッセージ領域は最新ログ1件だけではなく、複数行の履歴を表示する

### 9.5 キーボード操作

- ESC キーで選択解除可能

### 9.6 ソート

- 列ヘッダクリックでソートを行う
- 「昇順 → 降順 → ニュートラル」を循環する
- ニュートラル時はソートなし
- ソート状態は矢印で表示（ニュートラル時は非表示）
- ソートは初期実装に含める

### 9.7 更新時の表示保持

- 自動更新時に差分更新は行わない
- 取得結果は全置き換えを基本とする
- ただし、shallow 比較で内容が変わらない場合は state 更新を抑制する
- スクロール位置は自動更新後も保持する
- 選択行とチェック状態は更新後も可能な限り維持する
- 対象IDが消えた場合は選択・チェックを解除する
- API失敗が連続してもバックオフ制御は行わず、初期実装では単純ポーリングを維持する

---

## 10. UI 調整時の観点

Codex の browser use で Electron の Web アプリを操作させながら調整する場合、以下を確認観点にする。

### 10.1 視認性

- ブック名がすぐ見えるか
- フルパスが長い場合でも崩れないか
- 未保存ブックが区別できるか
- 保存済み / 未保存が区別しやすいか
- 読み取り専用が見落とされないか
- 一覧テーブルで十分な行数を表示できているか

### 10.2 状態表示

- API 未接続時に原因が推測できる表示になっているか
- 未収集状態とエラー状態が混同されないか
- Excel 未起動と API 未接続が混同されないか
- `last_error` が画面全体の失敗に見えすぎないか

### 10.3 操作性

- 一覧更新ボタンの位置が自然か
- 定期更新チェックボックスが分かりやすいか
- テーブルの横スクロールが扱いやすいか
- 縦スクロール領域が固定され、ヘッダーや状態表示を見失わないか
- 将来の保存・閉じる操作列を追加しても破綻しないか

### 10.4 実装安全性

- API レスポンスの `success` を見ているか
- `data` が `null` の場合に落ちないか
- `workbooks` が空でも落ちないか
- `full_path` が `null` の未保存ブックを扱えるか
- `temporary_id` がある場合に ID として使えるか

---

## 11. 現状コードから見た修正候補

### 11.1 `ExcelBook` 型の更新

現状は以下の型になっている。

```ts
export type ExcelBook = {
  id: string
  name: string
  fullPath: string
  saved: boolean
}
```

API 仕様に合わせて、以下へ変更する。

```ts
export type ExcelBook = {
  id: string
  name: string
  fullPath: string | null
  saved: boolean
  readOnly: boolean
  temporaryId: string | null
}
```

### 11.2 `excelBookService.ts` のモック解除

現状はモックデータを返している。

初期 UI 仕様では、実 API から `GET /workbooks/current` を取得するように変更する。

### 11.3 テーブル列の更新

現状は以下の列。

- ブック名
- フルパス
- 保存済み
- 操作

API 仕様に合わせて、以下にする。

- 選択
- ブック名
- フルパス
- 保存状態
- 読み取り専用

操作列は、将来機能が実装されるまで非表示または disabled とする。

### 11.4 ステータス領域の追加

`ExcelBooksPage.tsx` に以下の状態を追加する。

- loading
- apiStatus
- collectedAt
- collectionIntervalSeconds
- lastError
- errorMessage

### 11.5 空状態表示の追加

ブック一覧が空の場合、空のテーブルだけを表示するのではなく、状態メッセージを表示する。

---

## 12. temp_sample_ui の扱い

`temp_sample_ui/` は、Codex に UI の見た目・情報密度・レイアウト感を共有するための参考資料置き場とする。

推奨構成は以下。

```text
excel-manager/
└─ temp_sample_ui/
   ├─ dense_business_ui_mock.html
   └─ README.md
```

`dense_business_ui_mock.html` は実装対象そのものではなく、Electron + React + TSX に落とし込む際のデザイン参考とする。

Codex への指示では、以下を明記する。

```text
temp_sample_ui/dense_business_ui_mock.html は、UIの見た目・情報密度・レイアウトの参考です。
そのままHTMLを移植するのではなく、frontend/src/renderer/src 配下の React + TSX コンポーネントとして実装してください。
仕様は blueprint/excel_manager_UI_仕様整理.md を正とし、見た目の方向性は temp_sample_ui を参考にしてください。
```

重要な方針は以下。

- Tkinter Treeview / Listbox のような高密度な業務ツール UI を目指す
- LP風、カード多用、余白の大きいモダンUIにはしない
- 一覧テーブルの表示行数を重視する
- 罫線あり、低い行高、小さめフォント、固定スクロール領域を重視する
- DaisyUI は使ってよいが、見た目は業務アプリ寄りに調整する

---

## 13. テスト・検証・品質保証

### 13.1 基本方針

初期 UI では単体テストは導入せず、手動テストと Codex の browser use による操作確認を主軸とする。

方針は以下。

- 単体テストは初期実装では対象外
- 手動テストを主軸とする
- browser use を擬似 E2E テストとして活用する
- UIテスト用の操作シナリオを作成する
- テスト観点一覧をドキュメント化する
- 不具合発見時は再現手順を必ず記録する
- テスト結果のログ保存は初期実装では不要
- 最終確認として実運用想定テストを行う

### 13.2 必須確認観点

以下の状態を必ず確認する。

- API未接続状態
- 未収集状態（`collected_at = null`）
- 空データ（0件）
- 大量データ（例：100件）
- 長いフルパス
- 未保存ブック（`fullPath = null`）
- 読み取り専用ブック
- API `success=false`
- 通信エラー（fetch失敗）

### 13.3 自動更新・操作確認

以下を確認する。

- 自動更新 ON/OFF の動作
- 自動更新中のクリックなどのユーザー操作
- 更新中に一覧更新ボタンが disabled になること
- 自動更新後もスクロール位置が保持されること
- 更新後も選択状態が保持されること
- 更新後もチェック状態が保持されること
- 選択対象が消えた場合に選択・チェックが解除されること

### 13.4 テーブル操作確認

以下を確認する。

- テーブル列幅自動調整
- 列ヘッダ境界ダブルクリックによる列幅調整
- ソート機能（昇順 → 降順 → ニュートラル）
- ESCキーによる選択解除
- 横スクロール
- 縦スクロール領域の固定
- 高密度表示で十分な行数を表示できること

### 13.5 ログ確認

以下を確認する。

- UI表示ログが記録されること
- ログ件数上限（100件）が機能すること
- ログ展開時に自動スクロールで最新へ追従すること
- ファイルログが `logs/excel_manager_ui.log` に出力されること
- アプリ起動時に既存ログが破棄され、新規ログとして開始されること
- 標準出力ログが確認できること

### 13.6 設定確認

以下を確認する。

- `config/settings.json` が読み込まれること
- 設定ファイルがない場合にデフォルト生成されること
- 設定ファイル読み込み失敗時にデフォルト値で復旧すること
- 設定保存が「保存」ボタン押下時に反映されること
- UI更新間隔と Backend収集間隔が別項目として扱われること

### 13.7 実行環境確認

以下を確認する。

- Vite 開発サーバー上で動作すること
- Electron 環境で動作すること
- console エラーが出ないこと
- `npm run typecheck` が通ること
- `npm run build` が通ること

---

## 14. 初期 UI 完了条件

初期 UI の完了条件は以下。

1. Electron アプリが起動する
2. FastAPI 起動中に `GET /workbooks/current` の結果を表示できる
3. FastAPI 未起動時に API 未接続として表示できる
4. `collected_at` が `null` の未収集状態を表示できる
5. ブック一覧が空の場合に空状態を表示できる
6. 保存済み / 未保存を表示できる
7. 読み取り専用を表示できる
8. `last_error` がある場合に注意表示できる
9. 一覧更新ボタンで一覧を再取得できる
10. 定期更新チェックボックスで自動更新 ON/OFF を切り替えられる
11. メッセージ領域に状態メッセージが表示される
12. ログウインドウを展開・折り畳みできる
13. テーブルが高密度な業務アプリ風の表示になっている
14. 左端にチェックボックス列が表示される
15. UI 表示用ログが記録される
16. UI プロジェクト側で標準出力ログが確認できる
17. UI プロジェクト側のファイルログ出力方針が実装または段階実装方針として整理されている
18. 設定ウインドウで UI更新間隔、自動更新ON/OFF、Backend収集間隔を扱える
19. `config/settings.json` が読み書きできる
20. テスト・検証観点に沿って主要状態を確認できる
21. `npm run typecheck` が通る
22. `npm run build` が通る

---

## 15. 今後の拡張候補

### Phase 2

- フォルダ探索 UI
- 探索ジョブ状態表示
- 探索エラー一覧表示

### Phase 3

- ブック保存
- ブッククローズ
- 保存して閉じる
- ブックを開く
- 複数選択による保存・閉じる操作
- 履歴管理

### Phase 4

- FastAPI プロセスの Electron 側からの起動
- exe 化
- インストーラー作成
- 自動更新


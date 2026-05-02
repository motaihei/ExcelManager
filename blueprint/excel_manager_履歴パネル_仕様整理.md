# ExcelManager 履歴パネル 仕様整理

## 1. 目的

履歴パネルは、ExcelManager がこれまでに検知・登録した Excel ブックを一覧形式で確認するための画面である。

対象は以下の2種類とする。

- 現在開いている Excel ブックの定期収集によりDB登録された保存済みブック
- フォルダスキャンにより検知・DB登録されたブック

履歴パネルでは、DB全体を対象に検索・絞り込み・ページング表示を行う。大量データを扱う可能性があるため、検索・ページング・ソートはサーバー側で実行する。

---

## 2. 前提

### 2.1 既存構成

ExcelManager は以下の構成で実装されている。

```text
excel-manager/
├─ backend/   # FastAPI / Python API
├─ frontend/  # Electron + React + TypeScript UI
├─ blueprint/ # 仕様・設計メモ
└─ ...
```

### 2.2 既存DB

既存の `excel_workbooks` テーブルを履歴一覧の基本データとして使用する。

既存の主なカラムは以下。

```text
id
name
full_path
normalized_full_path
extension
file_size
last_modified_at
created_at
updated_at
```

履歴パネルでは、これらに加えて検知元や最終検知日時を扱う必要がある。

---

## 3. 対象範囲

### 3.1 今回対象

今回の履歴パネル実装では以下を対象とする。

- 履歴パネル画面の追加
- サイドバーへの履歴パネル追加
- DB全体を対象にした履歴一覧APIの追加
- サーバー側検索
- サーバー側ページング
- サーバー側ソート
- 正規表現検索
- 大文字小文字区別検索
- 検索デバウンス
- ページサイズ選択
- ページ番号ボタン表示
- First / Last / ＜ / ＞ によるページ移動
- 検索クリア
- 検知元フィルタ
- 拡張子フィルタ
- 日付範囲フィルタ
- 一覧テーブルの列幅自動調整
- 一覧テーブルの手動列幅調整
- 一覧テーブルのソート操作
- 行選択
- 複数選択
- APIエラー表示
- 検索結果0件表示

### 3.2 今回対象外

以下は今回の初期実装では対象外とする。

- 履歴行のダブルクリックによる Excel ファイルオープン
- ブック保存
- ブッククローズ
- 保存して閉じる
- 履歴イベントの時系列詳細表示
- 列の表示 / 非表示切替
- イベント履歴テーブルによる詳細な開閉履歴管理

---

## 5. Backend API 仕様

### 5.1 履歴一覧取得API

履歴一覧取得APIを新設する。

```text
GET /workbooks/history
```

### 5.2 クエリパラメータ

| パラメータ | 型 | 必須 | デフォルト | 内容 |
|---|---:|---:|---:|---|
| page | number | 任意 | 1 | 表示ページ番号。1始まり。不正値はVALIDATION_ERROR |
| page_size | number | 任意 | 50 | 1ページあたりの表示件数。20 / 50 / 100。不正値はVALIDATION_ERROR |
| query | string | 任意 | 空文字 | 検索文字列。前後空白はtrimする |
| search_target | string | 任意 | both | name / full_path / both |
| regex | boolean | 任意 | false | 正規表現検索を行うか |
| case_sensitive | boolean | 任意 | false | 大文字小文字を区別するか |
| source_filter | string | 任意 | all | all / opened / scanned |
| extensions | string | 任意 | all | カンマ区切り。不正値はVALIDATION_ERROR |
| date_from | string | 任意 | null | 日付範囲開始（00:00:00扱い） |
| date_to | string | 任意 | null | 日付範囲終了（23:59:59扱い） |
| date_field | string | 任意 | updated_at | 不正値はVALIDATION_ERROR |
| sort_key | string | 任意 | updated_at | 不正値はVALIDATION_ERROR |
| sort_direction | string | 任意 | desc | 不正値はVALIDATION_ERROR |

### 5.3 ページサイズ

許可するページサイズは以下とする。

```text
20
50
100
```

最大ページサイズは100件とする。

### 5.4 ソートキー

許可するソートキーは以下とする。

```text
name
full_path
extension
file_size
last_modified_at
created_at
updated_at
last_opened_at
last_scanned_at
```

未対応または不正なソートキーが渡された場合は、`updated_at desc` にフォールバックするか、VALIDATION_ERROR とする。

初期実装では、安全性を優先して VALIDATION_ERROR とする。

### 5.5 レスポンス形式

既存APIと同じ共通レスポンス形式を使用する。

```json
{
  "success": true,
  "data": {
    "items": [],
    "page": 1,
    "page_size": 50,
    "total_count": 0,
    "total_pages": 0,
    "has_previous": false,
    "has_next": false
  },
  "error": null
}
```

### 5.6 item形式

```json
{
  "id": 1,
  "name": "sample.xlsx",
  "full_path": "C:\\work\\sample.xlsx",
  "extension": ".xlsx",
  "file_size": 123456,
  "last_modified_at": "2026-05-02 10:00:00",
  "created_at": "2026-05-02 09:00:00",
  "updated_at": "2026-05-02 10:30:00",
  "last_opened_at": "2026-05-02 10:30:00",
  "last_scanned_at": null,
  "detected_source": "opened"
}
```

### 5.7 正規表現検索

正規表現検索はサーバー側で行う。

SQLite標準ではREGEXP演算子が組み込み実装されていないため、Python側で正規表現判定する。

初期実装では、厳密なタイムアウト機構ではなく、以下の簡易安全制限で対応する。

- 検索クエリの最大文字数は256文字とする
- 正規表現コンパイル時に不正なパターンを検出する
- 明らかに危険なパターンは `VALIDATION_ERROR` として拒否する
- 正規表現が不正な場合は、APIの `success=false` とし、`error.code = VALIDATION_ERROR` を返す

### 5.8 通常検索

通常検索では、`LIKE` を使用した部分一致検索とする。

- query が空の場合は全件対象とする
- query の前後空白はtrimする
- 複数キーワード検索は初期実装では対応しない

`case_sensitive=false` の場合は、比較対象と検索文字列を小文字化して比較する。

`case_sensitive=true` の場合は、大文字小文字を区別して比較する。

正規表現検索時は、query をそのまま正規表現として扱う。

---

## 6. DB設計

### 6.1 方針

初期実装では、イベント履歴テーブルは作成しない。

`excel_workbooks` テーブルに履歴パネルで必要な補助カラムを追加する。

### 6.2 追加カラム案

`excel_workbooks` に以下を追加する。

```text
last_opened_at TEXT NULL
last_scanned_at TEXT NULL
```

※ detected_source はDBには保持せず、APIレスポンス生成時に計算する。

### 6.3 detected_source

`detected_source` は、そのブックが最後にどの経路で検知・更新されたかを表す。

| 値 | 意味 |
|---|---|
| opened | Excel定期収集で検知された |
| scanned | フォルダスキャンで検知された |
| both | 開いたブックとしてもスキャン結果としても検知された |
| unknown | 既存データまたは未分類 |

ただし、単一カラムだけでは「過去に両方で検知されたか」を扱いづらいため、実装上は以下の2つの日時を主情報として扱う。

- `last_opened_at` が null でなければ opened 経由あり
- `last_scanned_at` が null でなければ scanned 経由あり

`detected_source` はUI表示補助として計算してもよい。

### 6.4 既存データの扱い

既存DBに追加カラムが存在しない場合は、起動時に `ALTER TABLE` で追加する。

既存データの `detected_source` は `unknown` とする。

### 6.5 更新ルール

#### Excel定期収集からDB登録された場合

- `updated_at` を更新する
- `last_opened_at` を毎回更新する
- `last_scanned_at` は変更しない

#### フォルダスキャンからDB登録された場合

- `updated_at` を更新する
- `last_scanned_at` を毎回更新する
- `last_opened_at` は変更しない

---

## 7. Frontend UI 仕様

### 7.1 パネル名

サイドバー上の表示名は以下とする。

```text
履歴
```

内部コンポーネント名の候補は以下。

```text
WorkbookHistoryPanel.tsx
WorkbookHistoryTable.tsx
```

### 7.2 サイドバー

サイドバーに履歴パネルを追加する。

既存のパネル候補に以下を追加する。

```text
現在のExcel
フォルダスキャン
履歴
設定
```

### 7.3 画面構成

履歴パネルは以下の構成とする。

```text
┌────────────────────────────────────────────┐
│ ヘッダー                                     │
│ 履歴 / API状態 / 更新ボタン                  │
├────────────────────────────────────────────┤
│ 検索パネル                                   │
│ 検索ボックス / クリア / 正規表現 / 大小区別   │
│ 拡張検索オプション（折り畳み）               │
├────────────────────────────────────────────┤
│ ページング上部                               │
│ 表示件数 / 総件数 / ページ移動               │
├────────────────────────────────────────────┤
│ 履歴一覧テーブル                             │
├────────────────────────────────────────────┤
│ ページング下部                               │
│ First / ＜ / ページ番号 / ＞ / Last           │
└────────────────────────────────────────────┘
```

### 7.4 検索パネル

検索パネルには以下を配置する。

| 項目 | UI | デフォルト |
|---|---|---|
| 検索文字列 | テキストボックス | 空 |
| クリア | ボタン | - |
| 正規表現 | チェックボックス | OFF |
| 大文字小文字区別 | チェックボックス | OFF |
| 検索対象 | プルダウン | ブック名 + フルパス |

検索入力にはデバウンスを適用する。

デバウンス時間はUI設定ファイルから読み込む。初期値は300msとする。

### 7.5 拡張検索オプション

拡張検索オプションは標準では折り畳み非表示とする。

展開時に以下を表示する。

- 検知元フィルタ
- 拡張子フィルタ
- 日付範囲フィルタ

### 7.6 検知元フィルタ

| 値 | 表示 |
|---|---|
| all | すべて |
| opened | 開いたブック |
| scanned | フォルダスキャン |

初期値は `all` とする。

### 7.7 拡張子フィルタ

チェックボックスで以下を表示する。

```text
.xlsx
.xlsm
.xls
.xlsb
```

拡張検索オプションを展開した際、すべてON状態で表示する。

すべてONの場合は、APIには拡張子条件を送らないか、all相当として扱う。

### 7.8 日付範囲フィルタ

日付範囲フィルタは以下を持つ。

- 対象日付項目
- 開始日
- 終了日

対象日付項目は以下。

```text
更新日時
初回登録日時
最終オープン日時
最終スキャン日時
ファイル最終更新日時
```

初期値は `updated_at` とする。

### 7.9 一覧テーブル列

初期表示列は以下とする。

| 列 | 内容 |
|---|---|
| 選択 | チェックボックス |
| ブック名 | name |
| フルパス | full_path |
| 拡張子 | extension |
| サイズ | file_size |
| ファイル最終更新 | last_modified_at |
| 初回登録 | created_at |
| 最終検知 | updated_at |
| 最終オープン | last_opened_at |
| 最終スキャン | last_scanned_at |
| 検知元 | detected_source |

### 7.10 テーブル表示仕様

履歴一覧テーブルは、既存の一覧テーブルと同様に高密度な業務アプリ風の表示とする。

- 罫線あり
- 低い行高
- 小さめ〜標準フォント
- ヘッダー固定
- 横スクロールあり
- 縦スクロールはテーブル領域内
- 行ホバーあり
- 選択行ハイライトあり
- チェックボックス列を左端に配置
- 列幅自動調整あり
- 手動列幅調整あり
- ヘッダー境界ダブルクリックで列幅自動調整
- セル幅超過時は省略表示
- フルパス全文はツールチップで確認可能

### 7.11 ソート

列ヘッダークリックでソートを行う。

ソート状態は以下を循環する。

```text
昇順 → 降順 → 初期ソート
```

初期ソートは `updated_at desc` とする。

ソート状態はヘッダーに矢印で表示する。

### 7.12 ページングUI

ページングUIには以下を配置する。

- First
- ＜
- ページ番号ボタン
- ＞
- Last

ページ番号ボタンは現在ページの前後2ページまで表示する。

例：現在ページが10の場合

```text
First ＜ 8 9 10 11 12 ＞ Last
```

先頭ページまたは最終ページでは、移動できないボタンを disabled にする。

### 7.13 表示件数選択

表示件数はプルダウンリストで選択する。

選択肢は以下。

```text
20
50
100
```

表示件数を変更した場合、ページ番号は1に戻す。

### 7.14 総件数表示

以下の形式で表示する。

```text
全 1,234 件中 51 - 100 件を表示
```

検索結果0件の場合は以下を表示する。

```text
検索条件に一致するブックはありません。
```

---

## 8. Frontend 型設計

### 8.1 API型

```ts
export type WorkbookHistoryApi = {
  id: number
  name: string
  full_path: string
  extension: string
  file_size: number | null
  last_modified_at: string | null
  created_at: string
  updated_at: string
  last_opened_at: string | null
  last_scanned_at: string | null
  detected_source: 'opened' | 'scanned' | 'both' | 'unknown'
}
```

```ts
export type WorkbookHistoryListApiData = {
  items: WorkbookHistoryApi[]
  page: number
  page_size: number
  total_count: number
  total_pages: number
  has_previous: boolean
  has_next: boolean
}
```

### 8.2 UI型

```ts
export type WorkbookHistoryItem = {
  id: number
  name: string
  fullPath: string
  extension: string
  fileSize: number | null
  lastModifiedAt: string | null
  createdAt: string
  updatedAt: string
  lastOpenedAt: string | null
  lastScannedAt: string | null
  detectedSource: 'opened' | 'scanned' | 'both' | 'unknown'
}
```

```ts
export type WorkbookHistoryListView = {
  items: WorkbookHistoryItem[]
  page: number
  pageSize: number
  totalCount: number
  totalPages: number
  hasPrevious: boolean
  hasNext: boolean
}
```

### 8.3 検索条件型

```ts
export type WorkbookHistorySearchCondition = {
  page: number
  pageSize: 20 | 50 | 100
  query: string
  searchTarget: 'name' | 'fullPath' | 'both'
  regex: boolean
  caseSensitive: boolean
  sourceFilter: 'all' | 'opened' | 'scanned'
  extensions: string[]
  dateField: 'updatedAt' | 'createdAt' | 'lastOpenedAt' | 'lastScannedAt' | 'lastModifiedAt'
  dateFrom: string | null
  dateTo: string | null
  sortKey: string
  sortDirection: 'asc' | 'desc'
}
```

---

## 9. Frontend ファイル構成

履歴パネル用に以下を追加する。

```text
frontend/src/renderer/src/pages/WorkbookHistoryPanel.tsx
frontend/src/renderer/src/components/WorkbookHistoryTable.tsx
frontend/src/renderer/src/services/workbookHistoryService.ts
frontend/src/renderer/src/types/workbookHistory.ts
```

既存ファイルでは以下を修正する。

```text
frontend/src/renderer/src/components/Sidebar.tsx
frontend/src/renderer/src/App.tsx
frontend/src/renderer/src/styles/global.css
frontend/config/settings.json
frontend/src/preload/types.d.ts
frontend/src/main/index.ts
frontend/src/preload/index.ts
```

---

## 10. UI設定ファイル

既存の `frontend/config/settings.json` に履歴パネル向け設定を追加する。

```json
{
  "schemaVersion": 1,
  "uiRefreshIntervalSeconds": 30,
  "autoRefreshEnabled": true,
  "backendCollectionIntervalSeconds": 10,
  "historySearchDebounceMs": 300,
  "historyDefaultPageSize": 50
}
```

### 10.1 historySearchDebounceMs

検索入力のデバウンス時間をミリ秒で保持する。

デフォルトは300msとする。

### 10.2 historyDefaultPageSize

履歴パネルの初期ページサイズを保持する。

デフォルトは50とする。

許可値は以下。

```text
20
50
100
```

---

## 11. 状態管理方針

履歴パネルでは以下の状態を保持する。

```text
items
fetchStatus
apiStatus
selectedId
checkedIds
query
debouncedQuery
regex
caseSensitive
searchTarget
sourceFilter
extensions
dateField
dateFrom
dateTo
page
pageSize
totalCount
totalPages
sortKey
sortDirection
errorMessage
isAdvancedSearchOpen
isFetching
```

### 11.1 多重取得防止

- `AbortController` を使用して古いリクエストをキャンセルする
- 応答到着時にリクエストIDで新旧を判定し、古いレスポンスは破棄する
- 同時リクエストは1つに制限する

### 11.2 検索条件変更時

以下の条件が変更された場合は、ページ番号を1に戻す。

- query
- regex
- caseSensitive
- searchTarget
- sourceFilter
- extensions
- dateField
- dateFrom
- dateTo
- pageSize

### 11.3 ソート変更時

ソート変更時はページ番号を1に戻す。

### 11.4 UI状態の保持

- パネル切替後も検索条件は保持する
- アプリ再起動時の状態復元は行わない

### 11.5 ローディング制御

- 検索中はローディング表示を出す
- ローディング中はテーブル操作を無効化する

---

## 12. エラー表示

### 12.1 APIエラー

APIエラー時は、履歴パネル内のメッセージ領域に表示する（トーストは使用しない）。

表示例：

```text
履歴一覧を取得できませんでした。FastAPI が起動しているか確認してください。
```

### 12.2 正規表現エラー

正規表現が不正な場合は、APIから `VALIDATION_ERROR` を返し、UI上に以下のように表示する。

```text
正規表現が不正です。検索条件を修正してください。
```

この場合、検索実行は停止し、通常検索へのフォールバックは行わない。

### 12.3 検索結果0件

検索結果が0件の場合は、テーブル内またはメッセージ領域に以下を表示する。

```text
検索条件に一致するブックはありません。
```

### 12.4 エラーメッセージ方針

- エラーは原因別にメッセージを分ける（統一しない）

---

## 13. 実装順序

### 13.1 Backend

1. `excel_workbooks` 追加カラム対応
2. 起動時スキーマ初期化で不足カラムを追加
3. `WorkbookRepository` に履歴検索メソッドを追加
4. `GET /workbooks/history` APIを追加
5. 通常検索を実装
6. ページングを実装
7. ソートを実装
8. 正規表現検索を実装
9. 大文字小文字区別を実装
10. 検知元・拡張子・日付範囲フィルタを実装

### 13.2 Frontend

1. `workbookHistory.ts` を追加
2. `workbookHistoryService.ts` を追加
3. `WorkbookHistoryTable.tsx` を追加
4. `WorkbookHistoryPanel.tsx` を追加
5. サイドバーに履歴を追加
6. App側で履歴パネル切替を追加
7. 検索UIを実装
8. 拡張検索オプションを実装
9. ページングUIを実装
10. 列幅調整・ソートを実装
11. エラー表示を実装
12. 設定ファイルにデバウンス設定を追加

---

## 14. テスト観点

### 14.1 Backend

- `/workbooks/history` が正常レスポンスを返す
- ページングが正しく動作する
- page_size 20 / 50 / 100 が動作する
- 最大100件を超えるpage_sizeが拒否される
- 通常検索で name が検索できる
- 通常検索で full_path が検索できる
- search_target が name / full_path / both で動作する
- regex=false で通常検索になる
- regex=true で正規表現検索になる
- 不正な正規表現で VALIDATION_ERROR になる
- case_sensitive=false で大文字小文字を区別しない
- case_sensitive=true で大文字小文字を区別する
- 拡張子フィルタが動作する
- 検知元フィルタが動作する
- 日付範囲フィルタが動作する
- sort_key / sort_direction が動作する
- 不正なsort_keyで VALIDATION_ERROR になる

### 14.2 Frontend

- 履歴パネルに切り替えられる
- 初期表示で履歴一覧を取得できる
- API未接続時にエラー表示される
- 検索入力でデバウンス後に検索される
- 検索中にローディング表示が出る
- ローディング中にテーブル操作が無効化される
- 検索条件変更時に1ページ目へ戻る
- 検索クリアで全件表示に戻る
- 正規表現チェックON/OFFが動作する
- 大文字小文字区別ON/OFFが動作する
- 拡張検索オプションを開閉できる
- 拡張子チェックボックスが動作する
- ページサイズ変更が動作する
- First / Last / ＜ / ＞ が動作する
- 現在ページ前後2ページのボタンが表示される
- ページ移動時にスクロールが先頭に戻る
- 総件数表示が正しい
- 検索結果0件表示が出る
- 行クリックで選択・チェックが切り替わる
- 列幅手動調整ができる
- ヘッダークリックでソートできる
- 横スクロールしても表示が崩れない

### 14.3 テスト方針

- Frontendの自動テストは初期実装では導入しない（手動確認）
- Backendは履歴APIの単体テストを追加する
- 1万件以上のデータで性能確認を行う

---

## 15. 追加仕様（パフォーマンス・安全性・拡張性）

### 15.1 パフォーマンス

- 検索クエリの最大文字数は256文字とする
- 正規表現検索は、初期実装では厳密なタイムアウトではなく簡易安全制限で対応する
- total_count は毎回 COUNT クエリで取得する

### 15.2 セキュリティ

- sort_key / date_field はホワイトリストで制御する
- 正規表現は安全な実行方式で処理する

### 15.3 UX補助

- フルパスはコピー可能とする
- ツールチップは300ms遅延で表示する

### 15.4 将来拡張前提

- 履歴からファイルを開く機能を後続で実装可能な設計とする
- 一括操作（削除・再スキャン等）を将来拡張として想定する
- 列表示カスタマイズ機能を将来追加可能とする

### 15.5 運用方針

- 履歴削除機能は初期実装に含めない
- 自動削除ポリシーは設けない

### 15.6 完成度方針

- 初期リリースは業務利用可能レベルとする
- UIの細かい調整は後回しとする

---

## 16. 完了条件

今回の履歴パネル実装は、以下を満たした時点で完了とする。

1. サイドバーから履歴パネルを開ける
2. DBに登録済みのブック一覧を表示できる
3. サーバー側ページングが動作する
4. 20 / 50 / 100件の表示件数を切り替えられる
5. First / Last / ＜ / ＞ / ページ番号でページ移動できる
6. 現在ページ前後2ページのページ番号ボタンが表示される
7. ブック名・フルパスを対象にライブ検索できる
8. 検索デバウンスがUI設定ファイルの値で動作する
9. 正規表現検索をON/OFFできる
10. 正規表現エラーを画面に表示できる
11. 大文字小文字区別をON/OFFできる
12. 検知元フィルタが動作する
13. 拡張子フィルタが動作する
14. 日付範囲フィルタが動作する
15. 初期ソートが `updated_at desc` になる
16. 列ヘッダークリックでソートできる
17. 一覧テーブルで列幅自動調整・手動調整ができる
18. 検索結果0件時に適切な表示が出る
19. APIエラー時に画面内で状態を確認できる
20. `npm run typecheck` が通る
21. `npm run build` が通る
22. Backend側の既存テストが通る


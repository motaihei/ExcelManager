# ExcelManager 仕様整理（整理版）

---

## 1. 現在の状況

### 環境
- Python環境：uvで構築済み  
- 仮想環境：.venv 作成済み  
- 依存パッケージ：  
  - fastapi  
  - uvicorn  
  - pywin32  

### プロジェクト構成
```
excel-manager/
├─ pyproject.toml
├─ src/
│  └─ excel_manager/
│     ├─ __init__.py
│     └─ main.py
```

### 動作確認
- FastAPI起動：確認済み（uvicorn）  
- エンドポイント：未確認  
  - `/` のレスポンス確認は未実施  
  - `/docs`（Swagger UI）の表示確認は未実施  

### 整理状況
- ルート直下の main.py は削除済み（src構成に統一）

---

## 2. システム概要

### 目的
ローカルPC上で動作するAPIとして、現在開いているExcel情報、指定フォルダ配下のExcelブック情報、および履歴を取得・管理する

### 構成
```
Windowsローカル環境
├─ Excel（ユーザー操作）
├─ FastAPIサーバー
│  ├─ Excel情報取得（COM）
│  ├─ 最新Excel一覧のメモリ保持
│  ├─ 指定フォルダ配下のExcelブック探索
│  ├─ API提供
│  ├─ 履歴管理
│  └─ 定期収集
└─ SQLite（ローカルDB）
```

---

## 3. 技術要件

### 実行環境
- OS：Windows（必須）  
  - 理由：pywin32によるCOM操作を使用  

### 使用技術
- FastAPI：APIサーバー  
- uvicorn：ASGIサーバー  
- pywin32：Excel操作（COM）  
- SQLite：ローカルDB  
- uv：依存・実行管理  

---

## 4. 機能要件

### 4.1 Excel情報取得（最優先）

#### 概要
現在開いているExcel情報は、APIリクエストごとに取得するのではなく、定期収集タスクによって取得する。  
取得結果はFastAPIプロセス内のメモリに最新スナップショットとして保持し、同時にDBへ保存する。

#### 取得項目
- ブック名  
- フルパス（未保存の場合は `null`）  
- 保存状態（Saved）  
- 読み取り専用（ReadOnly）  
- 一時ID（temporary_id：未保存ブックの場合のみ）  
- 最終収集日時（collected_at）  

#### 挙動
- Excel未起動：メモリ上の最新スナップショットを空配列に更新する
- temporary_id はメモリ内で一意なIDとする（形式：unsaved-{連番}、再起動でリセット）  
- 未保存ブック：メモリ上の最新スナップショットには含めるが、DB保存対象外とする  
- 未保存ブックの `full_path` は `null` とする  
- 未保存ブックにはAPIレスポンス上の識別用として `temporary_id` を付与する  
- 未保存ブックが保存され、`full_path` を持った場合はDB保存対象にする  
- 一部取得失敗：取得可能なブックのみメモリおよびDBへ反映する  
- サーバー起動直後など、まだ収集が完了していない場合は未収集状態として扱う  

---

### 4.2 API

#### エンドポイント
GET /workbooks/current

#### 取得元
- DBではなく、メモリ上に保持している最新スナップショットを返却する
- APIリクエスト時にExcel COM操作は行わない
- APIリクエスト時にDB SELECTは行わない

#### 共通レスポンス形式（全API共通）
```
{
  "success": true,
  "data": {},
  "error": null
}
```

#### レスポンス例（ISO8601で返却）
```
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
      },
      {
        "name": "Book1",
        "full_path": null,
        "saved": false,
        "read_only": false,
        "temporary_id": "unsaved-001"
      }
    ]
  },
  "error": null
}
```

#### 未収集状態
未収集状態はエラー扱いにしない。

```
{
  "success": true,
  "data": {
    "collected_at": null,
    "collection_interval_seconds": 60,
    "last_error": null,
    "workbooks": []
  },
  "error": null
}
```

#### last_error 形式
直近の収集エラーやDB保存エラーは、必要に応じて `last_error` に保持する。エラーがない場合は `null` とする。

```
{
  "code": "COM_ERROR",
  "message": "Excel COM operation failed.",
  "occurred_at": "2026-05-01T10:30:00+09:00"
}
```

---

### 4.3 フォルダ配下のExcelブック探索・登録（Phase2）

#### 概要
指定されたフォルダパスを受け取り、そのフォルダ配下を再帰探索してExcelブックの情報を取得し、データベースへ登録する。  
重いフォルダを探索することを想定し、フォルダ探索は非同期処理として実行する。

#### 対象ファイル
- `.xlsx`
- `.xlsm`
- `.xls`
- `.xlsb`

※将来の開発で対象拡張子を拡張する可能性あり

#### 取得・登録項目
- ブック名
- フルパス
- 拡張子
- ファイルサイズ
- 最終更新日時

#### 挙動
- 指定フォルダが存在しない場合：エラーを返却
- Excelブックが存在しない場合：登録件数0件として扱う
- `~$` で始まるExcel一時ファイルは探索・登録対象外とする
- 隠しファイル・隠しフォルダを探索対象に含めるかは、UIから送信される設定オプションで制御する
- アクセス権限エラーが発生した場合：対象ファイルまたはフォルダをスキップし、エラー情報を記録する
- 一部ファイルの読み取りに失敗した場合：取得可能なファイルのみ登録し、失敗情報を記録する
- 同一正規化フルパスのファイルは重複登録せず、既存レコードを更新する

#### 探索受付API
POST /folders/scan

リクエスト例：
```
{
  "target_path": "C:\\Users\\user\\Documents",
  "include_hidden": false
}
```

レスポンス例：
```
{
  "success": true,
  "data": {
    "scan_run_id": 1,
    "status": "queued",
    "target_path": "C:\\Users\\user\\Documents",
    "message": "Folder scan has been accepted."
  },
  "error": null
}
```

#### 探索状態確認API
GET /folders/scan-runs/{scan_run_id}

レスポンス例：
```
{
  "success": true,
  "data": {
    "scan_run_id": 1,
    "status": "running",
    "target_path": "C:\\Users\\user\\Documents",
    "found_count": 120,
    "registered_count": 80,
    "error_count": 2,
    "queued_at": "2026-05-01T19:29:58+09:00",
    "started_at": "2026-05-01T19:30:00+09:00",
    "finished_at": null
  },
  "error": null
}
```

#### 探索エラー詳細API
GET /folders/scan-runs/{scan_run_id}/errors

レスポンス例：
```
{
  "success": true,
  "data": {
    "scan_run_id": 1,
    "errors": [
      {
        "target_path": "C:\\Users\\user\\Documents\\restricted",
        "error_type": "permission_denied",
        "error_message": "Permission denied",
        "occurred_at": "2026-05-01T19:30:05+09:00"
      }
    ]
  },
  "error": null
}
```

#### ステータス
- queued：探索受付済み
- running：探索中
- success：正常終了
- partial_success：一部失敗ありで終了
- failed：処理開始前または処理継続不能なエラーで終了

#### ステータス遷移
```
queued → running → success
                 → partial_success
                 → failed
```

#### エラー方針
- すべてのAPIはHTTPステータス200で返却する
- エラーはレスポンスボディの `error` に格納する
- `target_path` が空：`error.code = VALIDATION_ERROR`
- 指定フォルダが存在しない：`error.code = INVALID_PATH`
- アクセス権限エラー：スキップして記録
- 一部失敗あり：`partial_success`
- 全件成功：`success`
- 処理開始前または処理継続不能な失敗：`failed`

#### エラー記録粒度
- フォルダ探索エラーは、ファイル単位・フォルダ単位のどちらも記録対象とする
- `target_path` に対象ファイルまたは対象フォルダのパスを保持する

---

### 4.4 履歴管理（将来 / Phase3以降）

#### 方針
履歴管理は将来機能とする。  
初期実装では、現在開いているExcel一覧はメモリで管理し、DBには保存済みブックの基本情報のみ保存する。

#### 将来検討する内容
- ブック識別情報
- 初回検知時刻
- 最終確認時刻
- 現在オープン状態
- オープン状態の履歴管理

---

### 4.5 定期収集（予定）

#### 処理内容
- 一定間隔でExcel状態を取得する  
- 取得したExcel一覧をメモリ上の最新スナップショットとして更新する  
- メモリ更新と同じタイミングでDBへ保存する  
- DB保存は取得に成功した保存済みブックのみを対象とする  
- 一部取得失敗時も、取得できたブックはメモリおよびDBへ反映する  
- DB保存に失敗した場合でもメモリ更新は維持し、DB保存エラーを `last_error` に保持する  
- DBは履歴管理・永続化用途とし、現在一覧APIの直接参照元にはしない  
- デフォルト収集間隔は60秒とする  
- 収集間隔はAPIから変更可能とする  
- 変更された収集間隔はサーバー起動中のみ保持する  
- サーバー再起動時はデフォルトの60秒に戻る  
- UIアプリ起動時に設定をAPIへ送信し、状態を復元する  
- Excel未起動時はメモリ上の最新スナップショットを空配列に更新する  
- 例外発生時もAPIは継続

#### 設定API
- GET /settings
- PUT /settings

#### GET /settings レスポンス例
```
{
  "success": true,
  "data": {
    "collection_interval_seconds": 60,
    "debug_logging": false,
    "retry_count": 3,
    "retry_interval_seconds": 1
  },
  "error": null
}
```

#### PUT /settings リクエスト例
変更したい項目のみ送信可能とする。

```
{
  "collection_interval_seconds": 60,
  "debug_logging": false,
  "retry_count": 3,
  "retry_interval_seconds": 1
}
```

#### PUT /settings レスポンス例
```
{
  "success": true,
  "data": {
    "collection_interval_seconds": 60,
    "debug_logging": false,
    "retry_count": 3,
    "retry_interval_seconds": 1
  },
  "error": null
}
```

#### 設定値
- collection_interval_seconds（デフォルト：60秒）
- debug_logging（デフォルト：false）
- retry_count（デフォルト：3）
- retry_interval_seconds（デフォルト：1秒）

#### 設定優先順位
- 実行中にAPI経由で変更された設定を最優先とする
- API経由の変更がない場合は `config/config.yaml` の値を使用する
- UIアプリ起動時に設定をAPIへ送信した場合、その値を実行中設定として反映する
- API経由で変更された設定はメモリ上にのみ保持し、`config/config.yaml` には書き戻さない
- 設定の永続化はUI側の設定ファイルで行う

---

### 4.6 操作機能（将来 / Phase3以降）

- ブック保存  
- ブッククローズ  
- 保存して閉じる  

---

## 5. 非機能要件

- ローカル限定動作（外部公開なし）  
- 常駐APIとして動作  
- Excel操作への非干渉（安全性）  
- 例外耐性（未起動・操作不可状態）  

---

## 6. 制約・注意点

- COMはスレッド制約あり（並列処理注意）  
- Excelダイアログ表示中は取得失敗の可能性あり  
- OneDrive / SharePointパスの扱いに注意  
- 保存済みブックの識別は内部処理用の正規化フルパスに依存する  
- 未保存ブックはフルパスが存在しないため、DB保存対象外とする  
- フォルダ探索ではアクセス権限エラーをスキップし、エラー情報として記録する  
- `~$` で始まるExcel一時ファイルは探索対象外とする  
- 隠しファイル・隠しフォルダを探索対象に含めるかはUIから送信される設定オプションで制御する  

---

## 7. データモデル設計

### 7.1 excel_workbooks
Excelブックの基本情報を管理するテーブル

- id：内部ID
- name：ブック名
- full_path：表示用フルパス
- normalized_full_path：内部識別用フルパス（ユニーク）
- extension：拡張子
- file_size：ファイルサイズ
- last_modified_at：最終更新日時
- created_at：登録日時（初回登録時のみ設定）
- updated_at：更新日時（更新ごとに更新）

#### 保存ルール
- `normalized_full_path` をキーとしてUPSERTする
- `full_path` はUI表示用として、Excelまたはファイル探索で取得した表記をできるだけそのまま保持する
- `normalized_full_path` は内部識別・重複判定・UPSERTに使用する
- `normalized_full_path` にはUNIQUE制約を付与する
- `full_path` にはUNIQUE制約を付与しない
- `normalized_full_path` は、11章のパス正規化ルールに従って生成する
- 既存レコードが存在する場合は更新する
- `created_at` は初回登録時のみ設定し、更新時は変更しない
- `updated_at` は更新ごとに更新する
- 日時はSQLiteのDATETIME文字列（例：`YYYY-MM-DD HH:MM:SS`）で保存する
- タイムゾーンは持たないローカル時刻とする

---

### 7.2 workbook_open_states（将来）
Excelのオープン状態を管理するテーブル

- id：内部ID
- workbook_id：excel_workbooks.id
- name：ブック名
- full_path：表示用フルパス
- normalized_full_path：内部識別用フルパス
- saved：保存状態
- read_only：読み取り専用
- detected_at：検知日時
- is_open：開いているか

※本テーブルは将来機能用として初期DBスキーマには作成するが、初期実装では読み書きしない

#### 保存方針
- 初期実装では「最新状態のみ保持」とする
- 履歴として積み上げる方式は将来拡張とする

---

### 7.3 folder_scan_runs
フォルダ探索の実行単位を管理

- id：内部ID
- target_path：対象フォルダ
- include_hidden：隠しファイル・隠しフォルダを探索対象に含めるか（そのスキャンがどの探索条件で実行されたかを後から確認するために保存する）
- queued_at：受付日時
- started_at：開始日時
- finished_at：終了日時
- status：queued / running / success / partial_success / failed
- found_count：検出件数
- registered_count：登録件数
- error_count：エラー件数

---

### 7.4 folder_scan_errors
フォルダ探索時のエラー情報を管理

- id：内部ID
- scan_run_id：folder_scan_runs.id
- target_path：対象パス
- error_type：エラー種別（permission_denied / read_error / unknown）
- error_message：エラー内容
- occurred_at：発生日時

---

### 設計方針
- 保存済みブックの識別は normalized_full_path を基準とする
- full_path はUI表示用、normalized_full_path は内部処理用として分離する
- 未保存ブックはメモリ上の最新スナップショットにのみ保持し、DBには保存しない
- 未保存ブックにはAPIレスポンス用の temporary_id を付与する
- フォルダ探索結果とExcel現在状態は分離する
- フォルダ探索結果と定期収集結果は同一テーブル（excel_workbooks）に統合する
- 現在開いているExcel一覧はメモリ上の最新スナップショットをAPIの参照元とする
- オープン状態の履歴管理はPhase3以降で検討する
- DBは履歴管理・永続化用途とし、現在一覧APIの直接参照元にはしない
- 状態変化（open/close）は履歴テーブルで管理する前提

---

## 8. ログ設計

### 基本方針
- ログは標準出力とファイルの両方に出力する
- ログファイル形式はプレーンテキストの1行ログとする
- 通常運用時のログレベルはINFO以上とする
- DEBUGログは設定でON/OFFを切り替え可能とする

### ログファイル
- アプリ起動時に古いログファイルは破棄し、新規ログファイルを作成する
- 起動中は日付でローテーションする
- 日付ローテーションは0:00で実施する
- ログ保持期間は設定しない

### ログ出力内容
- APIリクエストごとのアクセスログを出力する
- 定期収集時のExcel取得エラーをログ出力する
- フォルダ探索時は通常ログではフォルダ単位で出力する
- DEBUGログ有効時はフォルダ探索対象をファイル単位で出力する

### エラー出力
- エラー情報はDBとログの両方に記録する
- フォルダ探索時のエラーは `folder_scan_errors` に記録し、同時にログにも出力する

---

## 9. エラー時のリトライ方針

### 基本方針
- リトライ回数・間隔は設定ファイルで変更可能とする（起動時に読み込み）
- デフォルト値：
  - リトライ回数：3回
  - リトライ間隔：1秒
- 設定によりリトライしない（0回）も可能とする

### Excel COM取得
- 取得失敗時は同一収集サイクル内で最大3回リトライする
- 取得に失敗した場合はエラー状態として保持し、一覧は前回成功時の値を維持する
- Excel未起動はエラー扱いとせず、空配列として扱う

### DB保存
- 取得に成功した場合は、DB保存が失敗してもメモリの最新スナップショットは更新する
- DB保存失敗時は最大3回リトライする

### フォルダ探索
- アクセス権限エラー：最大3回リトライ後、スキップしてエラー記録
- 一時的な読み取りエラー：最大3回リトライ後、スキップしてエラー記録
- ジョブ全体の継続不能エラー時は自動再実行しない

### APIエラー応答
- 想定外エラー時もHTTPステータスは200を返す
- レスポンスボディにエラー情報を含め、クライアント側で処理判断可能とする

---

## 10. DBスキーマ定義（確定）

### テーブル作成方針
- アプリ起動時に `CREATE TABLE IF NOT EXISTS` により自動生成する
- 主キーは `INTEGER PRIMARY KEY AUTOINCREMENT` を使用する

### excel_workbooks 制約
- `normalized_full_path` は `NOT NULL UNIQUE`
- `full_path` は `NOT NULL`
- `name` は `NOT NULL`
- `extension` は `NOT NULL`
- `file_size` は NULL許容
- `last_modified_at` は NULL許容
- `created_at`, `updated_at` は `NOT NULL`

### workbook_open_states 制約
- 初期実装ではテーブルのみ作成
- `workbook_id` は NULL許容
- `normalized_full_path` に UNIQUE制約を付与
- 真偽値は INTEGER（0/1）で保持
- `detected_at` は `NOT NULL`

### folder_scan_runs 制約
- `target_path` は `NOT NULL`
- `include_hidden` は `NOT NULL`
- `status` は CHECK制約で以下に限定
  - queued / running / success / partial_success / failed
- `found_count`, `registered_count`, `error_count` は `NOT NULL DEFAULT 0`
- 時刻カラムは以下とする
  - `queued_at`
  - `started_at`
  - `finished_at`

### folder_scan_errors 制約
- `scan_run_id` は `NOT NULL`
- `target_path` は `NOT NULL`
- `error_message` は `NOT NULL`
- `error_type` カラムを追加する
- `occurred_at` は `NOT NULL`
- 外部キー制約：
  - `scan_run_id` → folder_scan_runs.id
  - ON DELETE CASCADE

### インデックス
- idx_excel_workbooks_normalized_full_path
- idx_folder_scan_runs_target_path
- idx_folder_scan_runs_status
- idx_folder_scan_runs_started_at
- idx_folder_scan_errors_scan_run_id

### インデックス方針
- 初期実装では最小限のみ作成
- 必要に応じて後から追加する

### トランザクション
- フォルダ探索結果はバッチコミット方式とする
- デフォルト100件ごとにコミット
- 設定ファイルで変更可能

### DBファイル配置
- `data/excel_manager.db`

### 設定ファイル配置
- `config/config.yaml`

---

## 11. 実装設計（確定）

### 全体方針
- コードはレイヤー別に分割する
- DBアクセスは標準ライブラリ `sqlite3` を使用する
- DB操作はRepository層に分離する
- APIリクエスト・レスポンスにはPydanticモデルを使用する

### 推奨フォルダ構成
```
src/excel_manager/
├─ main.py
├─ api/
│  ├─ routes_workbooks.py
│  ├─ routes_folders.py
│  └─ routes_settings.py
├─ core/
│  ├─ config.py
│  ├─ logging.py
│  └─ state.py
├─ db/
│  ├─ connection.py
│  ├─ schema.py
│  └─ repositories.py
├─ services/
│  ├─ excel_collector.py
│  ├─ folder_scanner.py
│  └─ settings_service.py
├─ jobs/
│  ├─ periodic_collector.py
│  └─ scan_job_manager.py
└─ models/
   └─ schemas.py
```

### 設定管理
- 設定ファイル形式はYAMLとする
- 設定ファイルは `config/config.yaml` に配置する
- 設定ファイルはアプリ起動時に読み込む
- 設定更新API実行時にも、必要な実行時設定を更新可能とする
- API経由で変更された設定は `config/config.yaml` には書き戻さない
- 永続化が必要なUI由来設定はUI側で保持する
- `config/config.yaml` には以下のFastAPI側実行設定を持たせる
  - リトライ回数
  - リトライ間隔
  - DBパス
  - ログ設定
  - バッチコミット件数
  - フォルダ探索ジョブ同時実行数

### メモリキャッシュ
- `current_workbooks` は `core/state.py` の状態管理クラスで保持する
- メモリキャッシュには以下を保持する
  - 最新Excel一覧
  - 最終収集日時
  - 収集エラー状態
  - 現在の収集間隔
- メモリ更新・参照時には排他制御を行う
- 書き込み時はロックを取得する
- API応答時は内部リストを直接返さず、コピーしたスナップショットを返却する
- FastAPI再起動時にメモリキャッシュは初期化される
- 起動時にDBから現在一覧を復元せず、初回収集結果でメモリを更新する

### 定期収集
- FastAPI起動時に `asyncio` タスクとして定期収集を開始する
- FastAPI起動直後にExcel一覧を1回収集する
- 以降は設定された収集間隔で定期収集する
- アプリ終了時にはバックグラウンドタスクを停止する

### Excel COM処理
- Excel COM操作は専用スレッドまたは `asyncio.to_thread` で実行する
- APIイベントループ上でExcel COM処理を直接実行しない
- COM処理時は `pythoncom.CoInitialize()` / `pythoncom.CoUninitialize()` を明示的に実行する
- 複数のExcelインスタンスが起動している場合は、取得可能なすべてのExcelインスタンスを対象とする
- Excelダイアログ表示中などで一部インスタンスの取得に失敗した場合は、取得可能なインスタンスのみ処理する

### フォルダ探索ジョブ
- フォルダ探索は `asyncio` タスクとジョブ管理クラスで実行する
- 状態確認APIはジョブID単位で状態を取得する
- フォルダ探索ジョブの同時実行数は設定ファイルで変更可能とする
- デフォルト同時実行数は1件とする
- 同じ `target_path` かつ同じ `include_hidden` のスキャンが実行中に再要求された場合は、新規ジョブを作らず既存ジョブIDを返す
- `target_path` が同じでも `include_hidden` が異なる場合は別ジョブとして扱う
- フォルダ探索機能はPhase2機能とし、初期実装後の次段階で実装する

### APIレスポンス共通形式
- APIレスポンスは共通形式に統一する
- すべてのAPIはHTTPステータス200を返す
- 成功・失敗はレスポンスボディの `success` と `error` で判断する
- APIで返す日時はISO8601形式とし、JST（+09:00）を付与する
- JSON内のWindowsパスは `C:\\path\\sample.xlsx` のようにバックスラッシュをエスケープして表現する

成功時レスポンス例：
```
{
  "success": true,
  "data": {},
  "error": null
}
```

エラー時レスポンス例：
```
{
  "success": false,
  "data": null,
  "error": {
    "code": "UNEXPECTED_ERROR",
    "message": "Unexpected error occurred."
  }
}
```

- `success=false` の場合、原則として `data` は `null` とする

共通エラー形式：
```
{
  "code": "ERROR_CODE",
  "message": "User readable error message.",
  "occurred_at": "2026-05-01T10:30:00+09:00"
}
```

主なエラーコード：
- VALIDATION_ERROR
- INVALID_PATH
- COM_ERROR
- DB_ERROR
- SCAN_ERROR
- UNEXPECTED_ERROR

`error` と `last_error` の違い：
- `error` は現在のAPIリクエストの成否を表す
- `last_error` はバックグラウンド収集処理における直近エラーを表す

### パス正規化
- パス正規化は専用関数に切り出す
- フォルダ探索・Excel取得・DB保存で同一の正規化処理を使用する
- 正規化では以下を行う
  - 絶対パス化
  - `.` / `..` の解決
  - バックスラッシュへの統一
  - 末尾スラッシュ除去
  - ドライブレターの表記統一
  - 大文字小文字の統一
- UNCパスも扱えるよう、Windowsパスとして正規化する

### 起動時処理
- アプリ起動時にログ初期化を1回だけ行う
- アプリ起動時にDBディレクトリ作成・DBファイル作成・スキーマ作成を行う
- 既存のDBファイル・テーブル・データは削除しない
- `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS` により、不足しているDB構造のみ作成する

### 設定API
- `PUT /settings` では一部の実行時設定を変更可能とする
- 変更対象には以下を含める
  - `collection_interval_seconds`
  - DEBUGログON/OFF
  - リトライ回数
  - リトライ間隔

### 初期実装範囲
- 初期実装は以下を対象とする
  - DB初期化
  - 設定読み込み
  - ログ初期化
  - 現在Excel一覧API
  - 定期収集
  - メモリキャッシュ更新
  - DB保存
- フォルダ非同期探索はPhase2機能とし、初期実装後の次段階で実装する

---

## 12. 未確定事項

- 履歴保持期間


# ExcelManager

ExcelManager は、Windows ローカル環境で起動している Excel のブック情報を定期収集し、FastAPI 経由で現在の状態を参照するためのローカル API サーバーです。

## 概要

このアプリケーションは、Excel の COM オブジェクトを使って現在開いているブックを収集します。収集結果はアプリケーション内のメモリに最新スナップショットとして保持され、保存済みブックは SQLite に登録されます。

主な機能は次の通りです。

- 起動中の Excel から開いているブック一覧を定期収集
- ブック名、フルパス、保存状態、読み取り専用状態を取得
- 未保存ブックには一時 ID を付与して API レスポンスに含める
- 保存済みブックの情報を SQLite に upsert
- 現在の収集状態と実行時設定を REST API で提供
- 収集間隔などの一部設定を API から実行時に変更

現時点で提供されている API は次の通りです。

| メソッド | パス | 説明 |
| --- | --- | --- |
| `GET` | `/` | ヘルスチェック用の簡易レスポンス |
| `GET` | `/workbooks/current` | 最新の Excel ブックスナップショットを取得 |
| `GET` | `/settings` | 現在の実行時設定を取得 |
| `PUT` | `/settings` | 実行時設定を部分更新 |

## 初回セットアップ

### 前提条件

- Windows
- Microsoft Excel デスクトップアプリ
- Python 3.12 以上
- uv

Excel の情報取得には `pywin32` による COM 操作を使用するため、Windows 以外の OS では実運用できません。

### セットアップ手順

1. リポジトリのルートへ移動します。

```powershell
cd <project-root>
```

2. 依存パッケージを同期します。

```powershell
uv sync
```

3. 設定ファイルを確認します。

```powershell
Get-Content .\config\config.yaml
```

4. アプリケーションを起動します。

```powershell
uv run uvicorn excel_manager.main:app --host 127.0.0.1 --port 8000 --reload
```

5. ブラウザまたは API クライアントで動作確認します。

```powershell
Invoke-RestMethod http://127.0.0.1:8000/
Invoke-RestMethod http://127.0.0.1:8000/workbooks/current
```

Swagger UI は次の URL で確認できます。

```text
http://127.0.0.1:8000/docs
```

## 使用方法

### アプリケーションの起動

開発時は次のコマンドで起動します。

```powershell
uv run uvicorn excel_manager.main:app --host 127.0.0.1 --port 8000 --reload
```

起動時に次の処理が実行されます。

- `config/config.yaml` の読み込み
- ログ出力設定の初期化
- SQLite データベースの作成または接続
- テーブル定義の初期化
- Excel 定期収集ジョブの開始

### 現在開いている Excel ブックを取得する

```powershell
Invoke-RestMethod http://127.0.0.1:8000/workbooks/current
```

レスポンス例:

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
        "full_path": "C:\\Users\\user\\Documents\\sample.xlsx",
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

Excel が起動していない場合、または収集対象のブックがない場合、`workbooks` は空配列になります。サーバー起動直後でまだ収集が完了していない場合、`collected_at` は `null` になります。

### 現在の設定を取得する

```powershell
Invoke-RestMethod http://127.0.0.1:8000/settings
```

レスポンス例:

```json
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

### 実行時設定を変更する

`PUT /settings` では、送信した項目だけを部分更新できます。

```powershell
$body = @{
  collection_interval_seconds = 30
  debug_logging = $true
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Put `
  -Uri http://127.0.0.1:8000/settings `
  -ContentType 'application/json' `
  -Body $body
```

実行時設定の変更はプロセス内のメモリに反映されます。現在の実装では `config/config.yaml` へは保存されないため、アプリケーションを再起動すると設定ファイルの値に戻ります。

### データベースとログ

デフォルトでは次の場所に出力されます。

| 種別 | パス |
| --- | --- |
| SQLite DB | `data/excel_manager.db` |
| ログ | `logs/excel_manager.log` |

保存済みブックは `excel_workbooks` テーブルへ登録されます。未保存ブックはフルパスがないため、メモリ上のスナップショットには含まれますが DB 保存対象外です。

## 設定項目

設定ファイルは `config/config.yaml` です。現在の実装では、単純な `key: value` 形式の YAML 風ファイルとして読み込まれます。

```yaml
collection_interval_seconds: 60
debug_logging: false
retry_count: 3
retry_interval_seconds: 1
db_path: data/excel_manager.db
log_dir: logs
batch_commit_size: 100
```

| 項目 | 既定値 | 説明 |
| --- | --- | --- |
| `collection_interval_seconds` | `60` | Excel ブック情報を収集する間隔です。1 秒以上を指定します。 |
| `debug_logging` | `false` | `true` の場合、ログレベルを DEBUG にします。 |
| `retry_count` | `3` | 収集処理が失敗した場合のリトライ回数です。0 以上を指定します。 |
| `retry_interval_seconds` | `1` | リトライ間隔です。0 秒以上を指定します。 |
| `db_path` | `data/excel_manager.db` | SQLite データベースファイルのパスです。 |
| `log_dir` | `logs` | ログファイルを出力するディレクトリです。 |
| `batch_commit_size` | `100` | バッチコミット用の設定値です。現在の実装では読み込まれますが、保存処理にはまだ使用されていません。 |

`GET /settings` と `PUT /settings` で扱える実行時設定は、次の 4 項目です。

- `collection_interval_seconds`
- `debug_logging`
- `retry_count`
- `retry_interval_seconds`

## CORS 設定（環境変数）

フロントエンド（例: `http://localhost:5173`）から API を呼び出す場合、許可する Origin を `ALLOWED_ORIGINS` で指定できます。

```powershell
$env:ALLOWED_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
uv run uvicorn excel_manager.main:app --host localhost --port 8000 --reload
```

`ALLOWED_ORIGINS` を省略した場合は、次の既定値が使われます。

- `http://localhost:5173`
- `http://127.0.0.1:5173`

## 注意事項

- Excel COM を利用するため、Excel と API サーバーは同じ Windows ユーザーセッション上で実行してください。
- API リクエスト時に Excel COM へ直接アクセスするのではなく、バックグラウンド収集ジョブが保持している最新スナップショットを返します。
- 未保存ブックの `temporary_id` はプロセス内の連番で、アプリケーション再起動時にリセットされます。
- 収集中に一部ブックの取得に失敗した場合、取得できたブックはレスポンスに含まれ、`last_error` にエラー情報が設定されます。

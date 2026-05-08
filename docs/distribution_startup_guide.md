# ExcelManager 配布用成果物 起動ガイド

## 対象

この資料は、配布用に作成した ExcelManager の Windows installer / packaged app を起動確認するための手順です。

配布版では Electron UI が FastAPI backend を自動起動します。利用者側で Python、uv、Node.js を事前に起動する必要はありません。

## 成果物の作成

プロジェクトルートで次を実行します。

```powershell
.\scripts\build_release.ps1
```

成功すると主な成果物は次に出力されます。

```text
frontend\release\ExcelManager Setup 0.1.0.exe
frontend\release\win-unpacked\ExcelManager.exe
frontend\release\win-unpacked\resources\backend\excel-manager-api.exe
```

通常の配布確認では `ExcelManager Setup 0.1.0.exe` を使用します。インストールせずに動作確認したい場合は、`win-unpacked\ExcelManager.exe` を直接起動できます。

## インストールして起動する

1. `frontend\release\ExcelManager Setup 0.1.0.exe` を実行します。
2. installer の案内に従って ExcelManager をインストールします。
3. インストール後、`ExcelManager.exe` を起動します。
4. UI が表示されれば起動成功です。

起動時に backend は自動でバックグラウンド起動します。別ターミナルで `uvicorn` や `excel-manager-api.exe` を手動起動する必要はありません。

## 起動確認ポイント

起動後、次を確認します。

- ExcelManager の画面が表示される
- ブック一覧画面で API 到達不可エラーが出ない
- Excel を開いた状態で一覧取得できる
- フォルダスキャンや履歴画面が通常通り操作できる
- アプリ終了後に backend process が残らない

backend の health endpoint は次です。

```text
http://127.0.0.1:8000/health
```

正常時は次の JSON を返します。

```json
{"status":"ok"}
```

## 保存先

配布版では、実行時データはアプリケーションのインストール先ではなくユーザーデータ領域に保存されます。

主な保存対象は次です。

- UI 設定
- backend の SQLite データ
- UI / backend のログ

Windows では Electron の `userData` 配下が使われます。通常は `%APPDATA%` 配下の ExcelManager 用ディレクトリになります。

## トラブルシュート

### 起動時に backend 起動失敗ダイアログが出る

`127.0.0.1:8000` が別プロセスで使用されている可能性があります。開発用 backend を起動している場合は終了してから、ExcelManager を再起動してください。

確認例:

```powershell
netstat -ano | Select-String ":8000"
```

### UI に API 到達不可エラーが出る

まず health endpoint を確認します。

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

応答がない場合は、ExcelManager を一度終了して再起動してください。改善しない場合は、保存先のログを確認します。

### アプリ終了後も backend が残る

通常は Electron 終了時に backend も終了します。残っているか確認する場合は次を実行します。

```powershell
Get-Process | Where-Object { $_.ProcessName -like "*excel-manager-api*" -or $_.ProcessName -like "*python*" }
```

開発用 backend と配布版 backend が同時に動いていないか確認してください。

## 注意事項

- 配布版の backend port は `127.0.0.1:8000` 固定です。
- 開発用の `npm run dev` では backend は自動起動しません。
- UI や API の操作仕様は開発版と同じです。
- code signing、auto update、dynamic port は現時点では未対応です。

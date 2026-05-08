# excel_test_environment

## 目的
ExcelManager の検証に必要な Excel 状態を再現する。

## 含まれるスクリプト
- create_saved_books.ps1
- create_unsaved_books.ps1
- create_multi_instance.ps1
- cleanup_excel_process.ps1

## 実行順序（推奨）
1. cleanup_excel_process.ps1 -KillExcel
2. create_saved_books.ps1 -OpenAfterCreate
3. create_multi_instance.ps1
4. compare_enum_results.py
5. dump_enumeration_snapshot.py

## 推奨 validation flow
- cleanup で Excel プロセスを止めて初期化する。
- saved books を生成して開く。
- multi-instance を再現し、列挙比較スクリプトで COM / ROT 差異を確認する。
- snapshot dump を保存し、後続比較に使う。

## dump 保存場所
- skills/workbook_enumeration/dumps/

## multi-instance 検証方法
- create_multi_instance.ps1 は cleanup retry と COM release を含む。
- 安定性確認は同一条件で3回連続実行し、cleanup失敗なしを確認する。

## 実行例
### 保存済みブックを10件作成して開く
```powershell
powershell -ExecutionPolicy Bypass -File .\skills\excel_test_environment\scripts\create_saved_books.ps1 -OpenAfterCreate
```

### 未保存ブックを3件開く
```powershell
powershell -ExecutionPolicy Bypass -File .\skills\excel_test_environment\scripts\create_unsaved_books.ps1 -Count 3
```

### 複数インスタンスを再現する
```powershell
powershell -ExecutionPolicy Bypass -File .\skills\excel_test_environment\scripts\create_multi_instance.ps1 -InstanceCount 2 -BooksPerInstance 5
```

### 生成物とExcelを掃除する
```powershell
powershell -ExecutionPolicy Bypass -File .\skills\excel_test_environment\scripts\cleanup_excel_process.ps1 -KillExcel
```

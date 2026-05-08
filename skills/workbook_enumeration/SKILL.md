# workbook_enumeration

## 目的
Excel ブック列挙ロジックを検証する。

## 含まれるスクリプト
- enum_com_basic.py
- enum_rot.py
- compare_enum_results.py
- dump_enumeration_snapshot.py

## 推奨実行順序
1. cleanup_excel_process.ps1 -KillExcel
2. create_saved_books.ps1 -OpenAfterCreate
3. create_multi_instance.ps1
4. compare_enum_results.py
5. dump_enumeration_snapshot.py

## 推奨 validation flow
- まず COM / ROT 差異を compare_enum_results.py で可視化する。
- 次に dump_enumeration_snapshot.py で同時点の列挙結果を dumps に保存する。
- 複数回実行して差分傾向を比較する。

## dump 保存場所
- skills/workbook_enumeration/dumps/

## multi-instance 検証方法
- create_multi_instance.ps1 実行後に compare_enum_results.py を実行し、
  com_count / rot_count / intersection_count / com_only / rot_only を確認する。

## 実行例
```powershell
Push-Location .\backend
uv run python ..\skills\workbook_enumeration\scripts\enum_com_basic.py
uv run python ..\skills\workbook_enumeration\scripts\enum_rot.py
uv run python ..\skills\workbook_enumeration\scripts\compare_enum_results.py
uv run python ..\skills\workbook_enumeration\scripts\dump_enumeration_snapshot.py
Pop-Location
```

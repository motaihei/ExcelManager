# COM と ROT 列挙差異の分析メモ

## COM 列挙の特徴
- `GetActiveObject("Excel.Application")` を通じて、アクティブな Excel Application の `Workbooks` を取得する。
- 基本的に単一 Application コンテキストの列挙になりやすく、複数インスタンス時に見えるブックが限定される場合がある。
- 取得結果には `name`, `full_path`, `saved`, `read_only` が含まれ、ワークブック単位の属性確認に向く。

## ROT 列挙の特徴
- Running Object Table (ROT) 上の moniker を走査し、`Excel` を含む display_name を抽出する。
- 複数インスタンスをまたいだ可視性を持つため、COM列挙より件数が多くなるケースがある。
- display_name ベースのため、ワークブック属性の直接取得は難しく、識別子の正規化が必要になる。

## 複数インスタンス時の差異
- 複数 Excel インスタンスを起動した場合、COM列挙は一部インスタンス配下のブックのみを返すことがある。
- ROT列挙はインスタンス横断で Excel 関連オブジェクトを拾うため、件数が増加しやすい。
- そのため `com_count < rot_count` は異常ではなく、列挙方式差に起因する可能性が高い。

## ExcelManager 設計への想定影響
- 単一方式依存では見落としまたは過検出のリスクがあるため、用途に応じた併用方針が必要。
- UI表示向けには安定したブック属性を持つ COM 系情報を優先し、補助情報として ROT を使う設計が現実的。
- 検証基盤では `intersection`, `com_only`, `rot_only` を継続観測し、列挙仕様変更時の回帰監視指標とする。

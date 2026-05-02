export function SettingsPanel(): JSX.Element {
  return (
    <main className="panelShell">
      <header className="panelHeader">
        <div>
          <div className="appTitle">ExcelManager</div>
          <div className="screenTitle">設定</div>
        </div>
      </header>
      <section className="settingsPlaceholder">
        <div className="scanSectionTitle">設定</div>
        <table className="detailGrid">
          <tbody>
            <tr>
              <th>現在Excel一覧設定</th>
              <td>現在のExcel画面の設定ボタンから従来どおり変更できます。</td>
            </tr>
            <tr>
              <th>フォルダスキャン設定</th>
              <td>初期版ではスキャン画面内の入力項目で指定します。</td>
            </tr>
          </tbody>
        </table>
      </section>
    </main>
  )
}

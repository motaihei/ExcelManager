export type ActivePanel = 'currentWorkbooks' | 'folderScan' | 'workbookHistory' | 'settings'

type SidebarItem = {
  id: ActivePanel
  icon: string
  label: string
}

type SidebarProps = {
  activePanel: ActivePanel
  onChange: (panel: ActivePanel) => void
}

const sidebarItems: SidebarItem[] = [
  { id: 'currentWorkbooks', icon: '📄', label: '現在のExcel' },
  { id: 'folderScan', icon: '📁', label: 'フォルダスキャン' },
  { id: 'workbookHistory', icon: '🕘', label: '履歴' },
  { id: 'settings', icon: '⚙', label: '設定' }
]

export function Sidebar({ activePanel, onChange }: SidebarProps): JSX.Element {
  return (
    <aside className="sidebar" aria-label="機能ナビゲーション">
      <div className="sidebarBrand" aria-hidden="true">
        <span className="sidebarBrandShort">EM</span>
        <span className="sidebarBrandFull">ExcelManager</span>
      </div>
      <nav className="sidebarNav">
        {sidebarItems.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`sidebarItem ${activePanel === item.id ? 'active' : ''}`}
            onClick={() => onChange(item.id)}
            aria-current={activePanel === item.id ? 'page' : undefined}
            title={item.label}
          >
            <span className="sidebarIcon" aria-hidden="true">
              {item.icon}
            </span>
            <span className="sidebarLabel">{item.label}</span>
          </button>
        ))}
      </nav>
    </aside>
  )
}

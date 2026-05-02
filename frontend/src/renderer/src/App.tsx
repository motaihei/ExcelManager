import { useState } from 'react'
import { Sidebar } from './components/Sidebar'
import type { ActivePanel } from './components/Sidebar'
import { CurrentWorkbooksPanel } from './pages/CurrentWorkbooksPanel'
import { FolderScanPanel } from './pages/FolderScanPanel'
import { SettingsPanel } from './pages/SettingsPanel'
import { WorkbookHistoryPanel } from './pages/WorkbookHistoryPanel'

export default function App(): JSX.Element {
  const [activePanel, setActivePanel] = useState<ActivePanel>('currentWorkbooks')

  return (
    <div className="appLayout">
      <Sidebar activePanel={activePanel} onChange={setActivePanel} />
      <div className="appMain">
        {activePanel === 'currentWorkbooks' ? <CurrentWorkbooksPanel /> : null}
        {activePanel === 'folderScan' ? <FolderScanPanel /> : null}
        {activePanel === 'workbookHistory' ? <WorkbookHistoryPanel /> : null}
        {activePanel === 'settings' ? <SettingsPanel /> : null}
      </div>
    </div>
  )
}

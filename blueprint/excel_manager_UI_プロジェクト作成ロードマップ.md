# Electronプロジェクト作成ロードマップ

## 目的

ExcelManagerプロジェクトに、Electron + React + TypeScript + TSX によるUI開発用プロジェクトを作成する。

ElectronはUIの器として扱い、業務ロジックは既存のFastAPI側に寄せる。React側は画面表示とユーザー操作を担当し、FastAPIとはHTTPで接続する前提とする。

## 採用方針

| 項目 | 方針 |
|---|---|
| 配置場所 | `excel-manager/` を全体ルートとし、`backend/` と `frontend/` を同列に配置する |
| 技術構成 | Electron + React + TypeScript + TSX |
| テンプレート | `electron-vite` を使用する |
| パッケージマネージャ | npm |
| Electronの役割 | 初期はUI表示のみ。将来的にFastAPIプロセス起動を追加可能にする |
| FastAPIとの接続 | 初期はHTTP接続 |
| Main / Preload / Renderer | 明確に分離する |
| セキュリティ | `nodeIntegration: false`, `contextIsolation: true` を前提にする |
| 初期画面 | Excelブック一覧の仮画面 |
| API呼び出し | `services/` に分離する |
| 型定義 | `types/` に分離する |
| exe化 | 今回は対象外。開発起動までを対象にする |

---

## Electronプロジェクト作成ロードマップ

### 1. 作成場所を決める

`excel-manager/` をアプリ全体のルートとし、その配下に `backend/` と `frontend/` を同列に配置する。

```text
excel-manager/
├─ backend/      # FastAPI / Python API側
├─ frontend/     # Electron + React + TSX UI側
├─ blueprint/    # 仕様・設計メモ
├─ .gitignore
├─ AGENTS.md
└─ README.md     # プロジェクト全体README。新規作成する
```

既存のAPI用READMEは `backend/README.md` として扱う。

### 2. electron-viteプロジェクトを作成する

Electron + React + TypeScript構成で `frontend/` を作成する。

想定する作成コマンドは以下。

```powershell
cd <project-root>
npm create electron-vite@latest frontend
```

テンプレート選択では、React + TypeScript を選ぶ。

### 3. 依存関係をインストールする

```powershell
cd frontend
npm install
```

### 4. 初期起動を確認する

```powershell
npm run dev
```

Electronウィンドウが起動し、React画面が表示されることを確認する。

### 5. ディレクトリ構成を整理する

`main` / `preload` / `renderer` を明確に分離する。

React側では、画面・部品・API呼び出し・型定義を分ける。

### 6. セキュリティ設定を確認する

Electronの `BrowserWindow` 設定で以下を前提にする。

```ts
webPreferences: {
  preload: path.join(__dirname, '../preload/index.js'),
  nodeIntegration: false,
  contextIsolation: true,
}
```

RendererからNode.js APIを直接呼ばない構成にする。

### 7. preload APIを最小構成で用意する

将来的にElectron固有処理を安全に呼び出せるよう、`window.appAPI` のような橋渡しを用意する。

初期段階では、疎通確認用の最小APIだけでよい。

例:

```ts
window.appAPI = {
  ping: () => 'pong'
}
```

### 8. React初期画面を作成する

初期画面は、Excelブック一覧を想定した仮画面にする。

表示項目の例:

| 項目 | 内容 |
|---|---|
| ブック名 | Excelブック名 |
| フルパス | Excelファイルのパス |
| 保存済み | 保存状態 |
| 操作 | 開く、保存、閉じるなどの将来操作 |

初期段階ではモックデータを表示し、FastAPIとの接続は後続で行う。

### 9. API呼び出し層を作る

Reactコンポーネントに `fetch` を直書きしない。

`services/` にFastAPI呼び出し用の関数を置く。

例:

```text
src/renderer/src/services/excelBookService.ts
```

想定する関数:

```ts
getExcelBooks()
saveExcelBook(id)
closeExcelBook(id)
```

### 10. 型定義を作る

APIレスポンスや画面表示用の型を `types/` に分離する。

例:

```text
src/renderer/src/types/excelBook.ts
```

想定する型:

```ts
export type ExcelBook = {
  id: string
  name: string
  fullPath: string
  saved: boolean
}
```

### 11. FastAPI接続の前提を用意する

初期は以下のようなURLを固定または設定ファイル化する。

```text
http://localhost:8000
```

将来的には `.env` で切り替えられるようにする。

例:

```text
VITE_API_BASE_URL=http://localhost:8000
```

### 12. 開発起動コマンドを整理する

初期は `frontend/` 側で以下を使う。

```powershell
npm run dev
```

将来的には、FastAPIとElectronを同時起動するルート側スクリプトを検討する。

例:

```powershell
# 将来案
npm run dev:all
```

---

## 作成するディレクトリ・ファイル一覧

### 全体構成

```text
excel-manager/
├─ backend/
│  ├─ src/
│  │  └─ ...                       # FastAPI側
│  ├─ config/
│  ├─ data/
│  ├─ logs/
│  ├─ pyproject.toml
│  ├─ uv.lock
│  └─ README.md                    # backend用README
├─ frontend/
│  ├─ src/
│  │  ├─ main/
│  │  │  └─ index.ts
│  │  ├─ preload/
│  │  │  ├─ index.ts
│  │  │  └─ types.d.ts
│  │  └─ renderer/
│  │     ├─ index.html
│  │     └─ src/
│  │        ├─ App.tsx
│  │        ├─ main.tsx
│  │        ├─ components/
│  │        │  └─ ExcelBookTable.tsx
│  │        ├─ pages/
│  │        │  └─ ExcelBooksPage.tsx
│  │        ├─ services/
│  │        │  └─ excelBookService.ts
│  │        ├─ types/
│  │        │  └─ excelBook.ts
│  │        └─ styles/
│  │           └─ global.css
│  ├─ package.json
│  ├─ tsconfig.json
│  ├─ tsconfig.node.json
│  ├─ electron.vite.config.ts
│  └─ .env.example
└─ README.md
```

---

## 各ディレクトリ・ファイルの役割

### `frontend/`

Electron UIプロジェクトのルートディレクトリ。

### `frontend/src/main/index.ts`

Electron Main process。

担当する内容:

- Electronウィンドウ作成
- アプリ起動制御
- 将来的なFastAPIプロセス起動
- 将来的なIPC処理
- アプリ終了時の後片付け

### `frontend/src/preload/index.ts`

Rendererに安全なAPIを公開するためのPreloadスクリプト。

担当する内容:

- `contextBridge` によるAPI公開
- RendererからMainへの安全な橋渡し
- Node.js APIをRendererへ直接渡さない制御

### `frontend/src/preload/types.d.ts`

`window.appAPI` など、Preloadで公開するAPIの型定義。

担当する内容:

- TypeScript上で `window.appAPI` を認識させる
- Renderer側の型安全性を確保する

### `frontend/src/renderer/index.html`

Reactアプリを読み込むHTMLエントリポイント。

### `frontend/src/renderer/src/main.tsx`

Reactアプリのエントリポイント。

担当する内容:

- Reactの初期化
- `App.tsx` のマウント

### `frontend/src/renderer/src/App.tsx`

Reactアプリ全体のルートコンポーネント。

担当する内容:

- ページコンポーネントの表示
- 将来的なルーティングの入口

### `frontend/src/renderer/src/pages/ExcelBooksPage.tsx`

Excelブック一覧画面。

担当する内容:

- Excelブック一覧の取得
- 一覧テーブルへのデータ受け渡し
- 保存・閉じるなどの画面操作の入口

### `frontend/src/renderer/src/components/ExcelBookTable.tsx`

Excelブック一覧テーブルコンポーネント。

担当する内容:

- ブック名、フルパス、保存済み状態の表示
- 行選択
- 将来的な操作ボタン配置

### `frontend/src/renderer/src/services/excelBookService.ts`

FastAPIとの通信を担当するサービス層。

担当する内容:

- Excelブック一覧取得APIの呼び出し
- 保存APIの呼び出し
- 閉じるAPIの呼び出し
- API URLの集約

Reactコンポーネントに `fetch` を直書きしないための分離層。

### `frontend/src/renderer/src/types/excelBook.ts`

Excelブック情報の型定義。

想定する型:

```ts
export type ExcelBook = {
  id: string
  name: string
  fullPath: string
  saved: boolean
}
```

### `frontend/src/renderer/src/styles/global.css`

React UI全体のスタイル定義。

担当する内容:

- 全体レイアウト
- テーブル表示
- ボタン表示
- 余白・フォントなどの基本設定

### `frontend/electron.vite.config.ts`

electron-viteの設定ファイル。

担当する内容:

- Main / Preload / Renderer のビルド設定
- Vite設定
- パス設定

### `frontend/package.json`

npmスクリプトと依存関係を管理するファイル。

想定するスクリプト:

```json
{
  "scripts": {
    "dev": "electron-vite dev",
    "build": "electron-vite build",
    "preview": "electron-vite preview"
  }
}
```

### `frontend/.env.example`

FastAPI接続先などの環境変数例。

想定内容:

```text
VITE_API_BASE_URL=http://localhost:8000
```

---

## 今回の作成完了条件

今回のElectronプロジェクト作成は、以下を満たした時点で完了とする。

1. `excel-manager/frontend/` が作成されている
2. Electron + React + TypeScript + TSX 構成になっている
3. `npm install` が完了している
4. `npm run dev` でElectronウィンドウが起動する
5. React初期画面が表示される
6. `main` / `preload` / `renderer` が分離されている
7. `services/` と `types/` が作成されている
8. Excelブック一覧の仮画面が表示できる
9. FastAPI接続先を `.env.example` に記載している
10. 今回はexe化・配布設定までは行わない

---

## 今回は対象外とするもの

以下は今回のElectronプロジェクト作成フェーズでは対象外とする。

- exe化
- インストーラー作成
- 自動更新
- コード署名
- FastAPIプロセスの自動起動
- 実際のExcel操作APIとの完全接続
- 保存・閉じる処理の実装完了
- 本格的なUIデザイン調整
- 認証・権限制御

---

## 次の実作業候補

1. `frontend/` の作成
2. electron-viteテンプレートの導入
3. 初期起動確認
4. ディレクトリ整理
5. Excelブック一覧の仮画面作成
6. `services/` と `types/` の作成
7. `.env.example` の作成


---

## ディレクトリ作成からプロジェクト作成までの実行手順

### 前提

現在のプロジェクトルートは以下とする。

```text
<project-root>
```

現状のルート直下は以下の構成になっている。

```text
excel-manager/
├─ backend/      # FastAPI / Python API側
├─ blueprint/    # 仕様・設計メモ
├─ frontend/     # Electron + React + TSX UI側。既に作成済み
├─ .gitignore
└─ AGENTS.md
```

`README.md` はbackend用の内容だったため、`backend/README.md` に移動済みとする。ルート直下の `README.md` は、プロジェクト全体READMEとして後で新規作成する。

今回の手順は、`frontend/` が既に存在する前提で、既存ファイルを壊さずに状態確認、依存関係の導入、不足ディレクトリの作成、起動確認を行う。

| 項目 | 内容 |
|---|---|
| 作業ルート | `<project-root>` |
| backend | `<project-root>/backend` |
| frontend | `<project-root>/frontend` |
| UI構成 | Electron + React + TypeScript |
| パッケージマネージャ | npm |
| 初期ゴール | `frontend/` で `npm run dev` が実行でき、Electronウィンドウが起動すること |

---

### 1. プロジェクトルートへ移動する

```powershell
cd <project-root>
pwd
dir
```

以下が存在することを確認する。

```text
backend
blueprint
frontend
.gitignore
AGENTS.md
```

---

### 2. `backend/` の状態を確認する

```powershell
dir ./backend
```

最低限、以下が存在することを確認する。

```text
src
config
data
logs
pyproject.toml
uv.lock
README.md
```

backendの起動確認を行う場合は、以下を実行する。

```powershell
cd <project-root>/backend
uv run uvicorn src.main:app --reload
```

Swagger確認用URL:

```text
http://127.0.0.1:8000/docs
```

停止する場合は、PowerShell上で `Ctrl + C` を押す。

---

### 3. `frontend/` の状態を確認する

```powershell
cd <project-root>
dir ./frontend
```

`frontend/` が空でない場合は、新規作成コマンドを再実行しない。

確認コマンド:

```powershell
Test-Path ./frontend/package.json
Test-Path ./frontend/src
Test-Path ./frontend/electron.vite.config.ts
```

結果の判断:

| 状態 | 判断 |
|---|---|
| `package.json` がある | Electronプロジェクト作成済み。依存関係確認へ進む |
| `package.json` がないが `frontend/` は存在する | 未完成または空の可能性がある。中身を確認してから作成する |
| `frontend/` が存在しない | `npm create electron-vite@latest frontend` で新規作成する |

---

### 4. `frontend/` が未作成の場合のみ、electron-viteプロジェクトを作成する

`frontend/` が存在しない、または空であることを確認できた場合のみ、以下を実行する。

```powershell
cd <project-root>
npm create electron-vite@latest frontend
```

対話式の選択肢では、以下を選ぶ。

```text
Template: react-ts
```

または、選択肢が分かれて表示される場合は以下を選ぶ。

```text
Framework: React
Variant: TypeScript
```

既に `frontend/package.json` がある場合、このコマンドは実行しない。

---

### 5. `frontend/` に移動する

```powershell
cd <project-root>/frontend
```

---

### 6. Node.js / npm を確認する

```powershell
node -v
npm -v
```

両方のバージョンが表示されれば問題ない。Node.jsが入っていない場合は、Node.js LTS版をインストールする。

---

### 7. 依存関係をインストールする

`node_modules/` がない場合、または初回セットアップの場合は以下を実行する。

```powershell
npm install
```

既に `node_modules/` がある場合でも、依存関係の整合性確認として実行してよい。

---

### 8. 作成されたElectron構成を確認する

```powershell
dir
Get-ChildItem ./src -Recurse
```

最低限、以下に相当する構成が存在することを確認する。

```text
frontend/
├─ src/
│  ├─ main/
│  ├─ preload/
│  └─ renderer/
├─ package.json
└─ electron.vite.config.ts
```

---

### 9. `.env.example` を作成する

FastAPI接続先のサンプルとして、以下を作成する。

```powershell
@'
VITE_API_BASE_URL=http://localhost:8000
'@ | Set-Content -Encoding UTF8 ./.env.example
```

既に存在する場合は、内容を確認する。

```powershell
Get-Content ./.env.example
```

---

### 10. React側の追加ディレクトリを作成する

以下を実行する。

```powershell
New-Item -ItemType Directory -Force -Path ./src/renderer/src/components
New-Item -ItemType Directory -Force -Path ./src/renderer/src/pages
New-Item -ItemType Directory -Force -Path ./src/renderer/src/services
New-Item -ItemType Directory -Force -Path ./src/renderer/src/types
New-Item -ItemType Directory -Force -Path ./src/renderer/src/styles
```

`-Force` を付けているため、既に存在していても問題ない。

---

### 11. 初期起動確認を行う

```powershell
npm run dev
```

Electronウィンドウが起動し、React画面が表示されれば初期作成は成功。

停止する場合は、PowerShell上で `Ctrl + C` を押す。

---

### 12. 作業後のルート構成を確認する

```powershell
cd <project-root>
dir
```

期待する構成:

```text
excel-manager/
├─ backend/
├─ blueprint/
├─ frontend/
├─ .gitignore
├─ AGENTS.md
└─ README.md      # 後で新規作成予定
```

---

## PowerShellスクリプト案

現状では `frontend/` が既に存在するため、スクリプトは「既存frontendを壊さず、状態確認と不足ディレクトリ作成を行う」内容にする。

ファイル名:

```text
Setup-ElectronFrontend.ps1
```

作成場所:

```text
<project-root>/Setup-ElectronFrontend.ps1
```

内容:

```powershell
$ErrorActionPreference = "Stop"

$ProjectRoot = "<project-root>"
$BackendDir = Join-Path $ProjectRoot "backend"
$FrontendDir = Join-Path $ProjectRoot "frontend"

Write-Host "Electron frontend setup started."
Write-Host "Project root: $ProjectRoot"
Write-Host "Backend dir : $BackendDir"
Write-Host "Frontend dir: $FrontendDir"

if (-not (Test-Path $ProjectRoot)) {
    throw "Project root does not exist: $ProjectRoot"
}

if (-not (Test-Path $BackendDir)) {
    throw "backend directory does not exist: $BackendDir"
}

Set-Location $ProjectRoot

if (-not (Test-Path $FrontendDir)) {
    Write-Host "frontend directory does not exist. Creating electron-vite project..."
    npm create electron-vite@latest frontend
}
else {
    Write-Host "frontend directory already exists. Skip project creation."
}

if (-not (Test-Path (Join-Path $FrontendDir "package.json"))) {
    throw "frontend/package.json does not exist. Check whether electron-vite project creation completed successfully."
}

Set-Location $FrontendDir

$nodeVersion = node -v
$npmVersion = npm -v

Write-Host "Node.js: $nodeVersion"
Write-Host "npm: $npmVersion"

Write-Host "Installing dependencies..."
npm install

Write-Host "Creating or updating .env.example..."
@'
VITE_API_BASE_URL=http://localhost:8000
'@ | Set-Content -Encoding UTF8 ./.env.example

Write-Host "Creating renderer directories..."
New-Item -ItemType Directory -Force -Path ./src/renderer/src/components | Out-Null
New-Item -ItemType Directory -Force -Path ./src/renderer/src/pages | Out-Null
New-Item -ItemType Directory -Force -Path ./src/renderer/src/services | Out-Null
New-Item -ItemType Directory -Force -Path ./src/renderer/src/types | Out-Null
New-Item -ItemType Directory -Force -Path ./src/renderer/src/styles | Out-Null

Write-Host "Done."
Write-Host "Next command:"
Write-Host "cd $FrontendDir"
Write-Host "npm run dev"
```

実行コマンド:

```powershell
cd <project-root>
./Setup-ElectronFrontend.ps1
```

スクリプト実行後、起動確認する。

```powershell
cd <project-root>/frontend
npm run dev
```

---

## 注意点

`frontend/` が既に存在する場合は、`npm create electron-vite@latest frontend` を再実行しない。既存ファイルの上書きやテンプレート再生成による混乱を避けるため。

`frontend/package.json` が存在しない場合は、Electronプロジェクト作成が未完了の可能性がある。その場合は、`frontend/` の中身を確認し、不要な空フォルダであれば削除してから `npm create electron-vite@latest frontend` を実行する。

`backend/` と `frontend/` は同列のサブプロジェクトとして扱う。Python関連の設定や仮想環境は `backend/` 側に閉じ込め、Node.js / Electron関連の設定や依存関係は `frontend/` 側に閉じ込める。


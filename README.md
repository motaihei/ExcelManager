# ExcelManager

ExcelManager is split into a FastAPI backend and an Electron UI frontend.

## Project Layout

```text
excel-manager/
├─ backend/   # FastAPI / Python API
├─ frontend/  # Electron + React + TypeScript UI
└─ blueprint/ # Specs and planning notes
```

## Frontend Development

```powershell
cd frontend
npm install
npm run dev
```

The frontend reads the FastAPI base URL from `VITE_API_BASE_URL`.
See `frontend/.env.example` for the default local value.

## Verification

```powershell
cd frontend
npm run typecheck
npm run build
```

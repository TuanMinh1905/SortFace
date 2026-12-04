@echo off
title SortFace - Khoi dong ung dung
cd /d "%~dp0"
echo Dang khoi dong SortFace (Electron + AI Backend)...
if not exist "frontend\dist\index.html" (
    echo Dang build giao dien lan dau...
    call npm run build:frontend
)
call npx electron .


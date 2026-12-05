# Quy tac lam viec bat buoc cua Du an SortFace (.agent)

Sau moi task quan trong hoan thanh, AI/Developer PHAI luon tuan thu va dap ung du 4 dieu sau:

## 1. Git Auto-Push va Bao ve Comment cua nguoi dung
- **Auto Push len GitHub**: Sau khi hoan thanh moi task quan trong va da kiem tra hoat dong on dinh, tu dong commit va push len `https://github.com/TuanMinh1905/SortFace.git`.
- **Commit bang tieng Viet, KHONG dung icon bay ba**: Moi commit message phai viet bang tieng Viet ro rang, ngan gon, dung trong tam, tuyet doi khong chen emoji hay icon trang tri.
- **Khong tu tien xoa comment cua nguoi dung**: Khi lam task moi, tuyet doi khong duoc tu y xoa cac comment do nguoi dung viet trong code. Neu comment do bat buoc phai xoa vi nam trong file hoac doan code can xoa/thay the hoan toan, PHAI hoi y kien nguoi dung truoc khi xoa.

## 2. Tao va cap nhat file Summary
- File `doc/SUMMARY.md` phai luon duoc cap nhat sau moi task quan trong (thu muc `doc/` la noi chua Summary va cac tai lieu markdown, bao gom `doc/4Note/`).
- Muc dich: Khi mo mot cuoc tro chuyen (Conversation) moi, chi can doc `doc/SUMMARY.md` la hieu ro kien truc, luong du lieu, tinh nang da lam va trang thai hien tai cua he thong.

## 3. Tao va luon cap nhat Quy tac cua tung Tab va Container ngay tren giao dien
- Moi Tab va moi Container lon tren giao dien Web/Electron PHAI co mot nut nho gon ("Quy tac" / bieu tuong `?`) de khong chiem dien tich.
- Khi bam vao nut do, giao dien mo ra bang giai thich ro:
  - Tab/Container nay co muc dich gi.
  - Quy tac, quy uoc hoat dong (vi du: quy uoc `Folder 1`, `DontSure`, quy tac Move/Undo).
  - Huong dan tung buoc su dung chinh xac cho nguoi la hoac nguoi dung lau ngay quay lai.
- Moi khi them, sua hoac doi logic cua bat ky Tab/Container nao, PHAI cap nhat noi dung trong file du lieu quy tac giao dien (`frontend/src/data/rulesContent.js`) tuong ung.

## 4. Tao va cap nhat Rule code
- File `.agent/rules/code-rules.md` ghi nhan cac quy chuan kien truc, dat ten, UI/UX va an toan du lieu.
- Moi task sau phai doc va tuan thu `.agent/rules/code-rules.md` de khong lam loang hoac loan he thong; neu co chuan moi phai bo sung ngay vao file nay.


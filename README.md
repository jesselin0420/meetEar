# MeetEar 會議音量

同時開兩個線上會議時，分開調每個會議的音量。只支援 Windows。

## 編譯與執行

1. 執行 `build.bat`（用 Windows 內建的 .NET Framework 4 編譯，不用安裝任何東西）
   - 在 VS Code 裡按 `Ctrl+Shift+B` 也可以編譯
2. 雙擊 `MeetEar.exe`，右下角會出現藍色喇叭圖示（沒看到的話點工作列右下角的「^」）

## 用法

- **點一下喇叭圖示**：跳出音量面板，每個正在出聲的程式一條拉桿，直接拉
  - 灰色字的是有開聲音、但現在沒在出聲的程式
- **兩個會議都在 Chrome**：Windows 是「一個程式一組音量」，同一個 Chrome 的所有分頁共用一條。
  按面板下面的「**開第二個 Chrome**」另外開一個獨立的 Chrome，第二個會議在那裡開，
  面板就會多一條「Google Chrome 2（另開的）」。
  - 第一次要在第二個 Chrome 登入 Google 帳號；建議換一個主題顏色，比較分得出來
  - 第二個 Chrome 的資料放在 `%LOCALAPPDATA%\MeetEar\chrome2`
- **結束**（圖示右鍵 → 結束）：調過的程式會還原成 100%。
  Windows 會記住每個程式的音量，不還原的話下次開會還是很小聲。

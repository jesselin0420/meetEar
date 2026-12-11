# MeetEar

同時開兩個線上會議時，讓一個當**主會議**（正常音量），其他的當**背景會議**（小聲）。
之後再加上：在背景會議裡聽有沒有人叫到你，跳出提示。只支援 Windows。

## 安裝與執行

1. 安裝 [Python 3.10 以上](https://www.python.org/downloads/)（安裝時勾選 *Add python.exe to PATH*）
2. 執行 `setup.bat`（建立 `.venv` 並安裝套件）
3. 執行 `run.bat`，右下角會出現藍色喇叭圖示

用 VS Code 開發：開啟這個資料夾，選 `.venv` 的 Python，按 F5 執行（設定在 `.vscode/launch.json`）。

## 用法

- 圖示右鍵選單會列出**正在出聲**的會議軟體（還沒進會議、沒聲音的不會出現）
  - 每一個都可以「設為主會議」或直接選音量
  - 「背景會議音量」：其他會議要多小聲
- 快速鍵（`config.json` 可改）
  - `Ctrl+Alt+M`：換下一個當主會議
  - `Ctrl+Alt+↑ / ↓`：背景會議大聲／小聲一點
- 結束時會把會議軟體的音量都還原成 100%（Windows 會記住每個程式的音量，不還原的話下次開會還是很小聲）

## 兩個會議都在 Chrome

Windows 是**一個程式一組音量**：同一個 Chrome 的所有分頁共用一組，兩個 Meet 分頁分不開。

解法：圖示選單按「**開背景會議用的 Chrome**」，MeetEar 會另外開一個獨立的 Chrome
（自己的資料夾 `%LOCALAPPDATA%\MeetEar\browser`），Windows 會把它當成另一個程式。

- **背景會議**在這個 Chrome 開，**主會議**在平常的 Chrome 開
- 第一次要在這個 Chrome 登入 Google 帳號；建議換一個主題顏色，比較分得出來
- 兩個都在出聲時，平常的 Chrome 自動當主會議、這個當背景；`Ctrl+Alt+M` 可以對調
- 想改用 Edge：`config.json` 的 `bg_browser` 改成 `msedge.exe`

## 限制
- 會議軟體不在清單裡、或執行檔名稱不同時：開會時跑 `tools\list_sessions.py`，把看到的執行檔名稱加進 `config.json` 的 `apps`。

## 第 2 階段：監聽背景會議有沒有人叫到你（規劃中）

先跑下面三個測試，三個都可行再開始做：

| 測試 | 指令 | 要確認什麼 |
|---|---|---|
| 1. 分得開嗎 | `.venv\Scripts\python tools\list_sessions.py --watch` | 兩個會議出現在不同執行檔 |
| 2. 字幕讀得到嗎 | `.venv\Scripts\python tools\dump_uia.py Teams --watch` | 看得到字幕句子和發言人名字 |
| 3. 聽得出名字嗎 | `.venv\Scripts\python tools\whisper_test.py 錄音.wav 林家宏 家宏 Jesse` | 名字辨識得到、速度夠快 |

測試 2、3 要先裝：`.venv\Scripts\python -m pip install -r requirements-test.txt`

### 規劃的做法

- **聲音來源**：背景會議的喇叭改成虛擬音效裝置（例如 VB-Cable），MeetEar 從那裡收**完整音量**的聲音，
  一邊辨識、一邊用你設定的小音量播到真的喇叭。這樣調小聲也不影響辨識，同一個瀏覽器的兩個會議也分得開。
- **誰叫你**：有開字幕就讀字幕（測試 2），知道發言人；沒有字幕就用 whisper 在本機辨識（測試 3），只知道「有人叫你」。
- **比對名字**：`namematch.py`。中文轉拼音再比，同音字也算；zh/z、ch/c、sh/s、ing/in、eng/en 當成一樣。
  名字清單盡量放**全名**和不容易撞到一般用語的綽號：只放兩個字的名字（例如「家宏」）會誤判「大家紅了」這類句子。
- **叫到你的時候**：右上角跳出提示並響一聲，顯示會議名稱、誰叫你、那句話，按鈕：
  - **切過去**：這個會議變主會議（大聲）、原本的變小聲、視窗叫到最前面。**不會自動開麥克風**
  - **看前面說了什麼**：最近 1～2 分鐘的文字紀錄
  - **忽略**
- 同一個會議 30 秒內只提醒一次；只監聽背景會議。
- 隱私：全部在本機處理，不存錄音，只保留最近幾分鐘的文字。公司如果規定不能轉錄會議，要先確認。

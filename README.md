# Ledger Room

報稅前幫你檢查發票的程式，在自己的電腦上離線跑。

它讀發票照片，照稅務規則檢查，挑出重複的、不能扣稅的、金額或統一編號不對的。看不準的就停下來，標出是發票上的哪個位置，請你對照紙本決定。

[English](README.en.md)｜[7 分鐘影片](https://youtu.be/rr5TiGQB2IA)｜[給公司用的操作說明](docs/使用說明.md)

![Ledger Room 決定畫面](docs/img/decide_zh.png)

*畫面上的公司、統一編號和發票都是程式產生的，不是真的。*

## 先玩玩看

需要 Windows 和 [Python 3.12](https://www.python.org/downloads/release/python-31210/)。這一步不用下載模型，用的是已經讀好的示範發票。

```powershell
git clone https://github.com/StuartYo/ledger-room
cd ledger-room
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m web.server --booth
```

瀏覽器打開 http://127.0.0.1:8780，先猜三題，再看一家示範事務所整期的發票。

## 用自己的發票

照 [操作說明](docs/使用說明.md) 做，不用會寫程式。第一次要下載約 2 GB 的模型，之後不用連網路。

照片和讀出來的內容都留在你的電腦裡。它不會幫你報稅，產生的檔案要先給記帳士看過。

## 準不準

一家小公司提供了 113 張真實發票，並同意我公開統計數字。它原本的帳是用聊天 AI 登打、老闆看過一次。我讓 Ledger Room 重讀一次，比對發票號碼、日期、總額三欄：

| | 有錯 | 有錯又沒被攔下 | 交給人看 |
|---|---|---|---|
| 原本的帳 | 15 筆 | 15 筆 | 沒有這一步 |
| 大模型（9B，Intel Arc Pro B70 顯示卡） | 10 筆 | 0 筆 | 53 張 |
| 小模型（2B，一般筆電） | 36 筆 | 1 筆 | 91 張 |

筆電跑小模型，每張約 11 到 25 秒，常常讀錯，所以大部分發票還是要人看一眼。大模型每張約 3.6 秒，要人看的少很多，但需要一張 32 GB 的顯示卡。

另外用維基共享資源上 58 張公開的台灣發票、收據照片測過。讀錯又沒攔到的，大模型 0 張，小模型 1 張。

## 怎麼做到的

1. 同一張發票讀兩次，一次用文字辨識，一次用看得懂圖的 AI 模型。
2. 會進到申報資料的欄位，兩個來源一樣才採用。
3. 程式照規則檢查：統一編號檢查碼、重複申報、不能扣抵的項目、日期不在這一期、金額加不起來。每一條都附法規連結。
4. 有一項不過就交給人決定。每個決定都有紀錄，事後改過查得出來。

AI 只管讀。能不能報、能不能扣，都是 [`rules.py`](ledger_room/rules.py) 裡看得到的規則。細節在[英文版說明](README.en.md)和 [docs/how_it_works.md](docs/how_it_works.md)。

## 還做不到的

- 真實資料只來自一家公司，還沒有事務所長期用過。
- 大模型在那 113 張裡，有一張的賣方統一編號讀錯而沒有攔到。原本的帳沒有這一欄，所以沒有列進上表。
- 水電帳單的讀取錯誤比發票多，現在改用電子發票平台下載的資料。
- 免稅和零稅率的發票會停下來請人確認，不會自己判斷。

## 授權

程式碼 MIT。模型 Qwen3.5 是 Apache-2.0，由 Intel 轉成 OpenVINO 格式。測試用的公開照片依各自授權標示，見 [`data/real_tw/ATTRIBUTION.md`](data/real_tw/ATTRIBUTION.md)。

有問題或想試用，寫信到 contact@stuartyo.com。

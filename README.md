# Reels Studio 短影音小幫手

**錄音、影片、想法 → IG／Shorts 短片和 YouTube 長片**

**目前版本：第二版（v2.1.0，2026-12-26）** ｜ [版本記錄](CHANGELOG.md)

讓 Claude 幫你把錄音、影片，或一個還沒錄的想法，做成直式短影音（IG Reels／TikTok／YouTube Shorts），也可以做成橫式的 YouTube 長片：聽打逐字稿、挑出精華片段或寫剪輯計畫、剪成有字幕和插圖的影片，再寫好貼文文案或 YouTube 說明欄。

## 👉 [下載 Reels Studio（Windows）](https://github.com/innerwork-saori/ReelsStudio/releases/latest/download/ReelsStudio.zip)

點上面的連結就會下載 `ReelsStudio.zip`。不要按這個頁面上方綠色的「Code」按鈕，那是給寫程式的人用的。
想看每一版改了什麼，到 [Releases](https://github.com/innerwork-saori/ReelsStudio/releases)。

> ⚠️ **請確認工具是 Saori 本人提供的**：Reels Studio 只從這個 GitHub 頁面（[github.com/innerwork-saori/ReelsStudio](https://github.com/innerwork-saori/ReelsStudio)）或 [Saori 的作品頁](https://lab.heysaori.com/links.html) 發布。如果你是從別人那裡、其他網站或群組拿到的，裡面的檔案可能被改過，請注意來源，改到這裡重新下載。**非 Saori 本人提供的版本，Saori 不負任何責任。**

## 需要什麼

- Windows 電腦（Mac 還在試用階段：下載同一個 zip，打開裡面的 `① 先看我.html`、在上面選「Mac」，照著請 Claude 幫你安裝，控制台的「下載新版」只給 Windows 用）
- [Claude 桌面 App](https://claude.ai/download)，而且你的方案可以使用 Claude Code
- 網路連線（安裝時會下載 Python 和需要的套件）
- C 槽至少空出 **3 GB**：Python 和套件約 0.4 GB、語音辨識模型約 1.6 GB（第一次聽打時下載），其餘留給安裝暫存和前幾支影片。之後每支影片約 50–80 MB（成品＋可刪的工作檔）。

## 安裝：三步驟

1. 在下載的 `ReelsStudio.zip` 上按右鍵 → **「解壓縮全部」**。
2. 打開解壓縮出來的資料夾，先看 **`① 先看我`**，再雙擊 **`② 雙擊安裝`**，照畫面回答。
3. 把 Claude 桌面 App 完全關掉再打開。

`① 先看我` 是一份可以打勾的檢查表，從安裝、建立頻道設定，一路帶你做完第一支影片。

## 它能做什麼

| 你手上有 | 跟 Claude 說 |
|---|---|
| 一段很長的錄音或影片（Podcast、訪談、講座、直播） | 幫我把這個檔案做成 3 支 reels |
| 一支自己拍的口播或 vlog | 幫我剪這支 |
| 一篇文章或一個想法 | 幫我把這篇寫成 reels 口播稿 |
| 一個想法，但不想錄音 | 幫我把這篇做成純字卡 reels |
| 已經剪好的影片 | 幫我寫文案、幫我整理發文包 |
| 想把整支錄音或影片做成 YouTube 橫式長片（16:9，分章節、附字幕檔） | 幫我把這個檔案做成 YouTube 長片 |

## 範例影片

[![範例影片 1](https://img.youtube.com/vi/dUlQOnkEBcA/hqdefault.jpg)](https://youtube.com/shorts/dUlQOnkEBcA?feature=share)
[![範例影片 2](https://img.youtube.com/vi/I-VEkYZTpO8/hqdefault.jpg)](https://youtube.com/shorts/I-VEkYZTpO8?feature=share)

## 教學影片

想看實際操作一次？[▶️ YouTube 播放清單：ReelsStudio 影音剪輯小幫手](https://www.youtube.com/playlist?list=PLPXt7SqQmNYk)，用影片一步一步示範怎麼用。

安裝後桌面會有一個 **Reels Studio** 控制台：用點選的方式設定頻道的配色、字型、版面風格、版面規則和結尾卡，選要剪的片段，播放成品、一鍵複製文案。

### 版面風格：快速套版，或自由創作

- **快速套版**：五種現成的風格，選了就固定是那個樣子，也可以逐項調整字幕、標題卡、背景、線條、動畫和結尾卡。

  ![五種版面風格：手作便條、俐落簡約、雜誌感、筆記本、街頭活力](docs/styles.png)

- **自由創作**：不套版。用自己的話描述想要的感覺（例如「深色電影感、黑底白字、慢慢浮現的大字」），或寫下喜歡的帳號，Claude 每支都會照這個方向自己設計標題、字幕、背景和轉場，你的影片就不會跟別人的長得一樣。
- **版面規則**（兩種都適用）：可以不要結尾卡、不要上方的頻道標籤，字幕可以放下方或畫面中間、選大中小。配色也多了兩種深色背景。
- **剪法**：怎麼剪跟頻道長什麼樣子分開設定。影片類型（口播、動畫解說、Vlog）、節奏和推近（節奏、多久推近一次、字卡多寡、畫面以人或插圖為主）、效果（跳接推近、滿版插圖、子母畫面、大字逐字砸下、重點詞浮標、同字異材快切、情緒詞整面牆、破框而出⋯⋯）、字卡（問句標題卡、引言、清單、數字、章節卡、前後對比、卡片越疊越高、收據），每一項都可以選「一定用／剪輯師判斷／不用」，還能寫「講到列舉就用清單字卡」這種規則。懶人只要選影片類型和節奏；想細調可以切到「全部」。設好的組合可以存成剪法，換頻道也能用。風格和剪法都在控制台的「設定」裡；都不設定也能直接做影片，會用預設的樣子。

## 使用須知與免責聲明

- **成品請自己檢查**：逐字稿、字幕、精華片段和貼文文案都是 AI 產生的，可能有錯字、聽錯或斷句不對。發布前請完整看過影片、讀過文案。
- **哪些資料會交給 Claude**：語音辨識（聽打）在你自己的電腦上執行；但逐字稿、文案，以及剪片時用來檢查畫面的截圖，會在對話中交給 Claude（Anthropic）處理，適用 Anthropic 的使用條款與隱私政策。含有不公開內容的素材請自行斟酌。
- **素材的權利由你負責**：請確認你有權使用錄音、影片、照片與音樂，來賓或入鏡的人同意公開，並遵守 Pexels／Unsplash 素材授權（Unsplash 照片發文時必須標註攝影師）和各社群平台的規範。
- **安裝會改動這台電腦**：安裝程式會下載安裝 Python 與套件、安裝字型、寫入 `%USERPROFILE%\.claude\`，選填的 Pexels、Unsplash 金鑰會存成使用者環境變數。
- **請確認來源**：只有從這個 GitHub 頁面或 Saori 的作品頁下載的才是 Saori 本人提供的版本。從其他來源取得的檔案可能被修改過，使用前請注意來源；非 Saori 本人提供的版本，Saori 不負任何責任。
- **非官方工具**：Reels Studio 是個人作品，與 Anthropic、Meta（Instagram）、TikTok、Google（YouTube）沒有關係。
- **不提供任何保證**：本工具依「現狀」提供，作者不保證它沒有錯誤或適合特定用途；因使用本工具或其成品造成的任何損失，作者不負責任（詳見 [LICENSE](LICENSE)）。

## 授權

- Reels Studio（程式、說明文件、控制台）採用 [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.zh-hant)：可以分享、修改，但要註明出處（Saori），而且**這套工具本身不能用於商業用途**：不能拿去賣、收費散布，或包裝成付費的產品、課程、平台。全文見 [LICENSE](LICENSE)。
- **用它做出來的影片不受這個限制，可以商業使用**：例如店家宣傳、業配、幫客戶做影片收費都可以，影片、圖片和文案怎麼用由你決定。
- 人像去背用的模型 [MODNet](https://github.com/ZHKKKe/MODNet) 採用 Apache License 2.0，不隨附在安裝包裡，第一次用到時才從 Hugging Face（Xenova/modnet）下載。
- 隨附的字型 jf open 粉圓由 justfont 製作，採用 SIL Open Font License 1.1（見 `程式檔（不用打開）/font/OFL.txt`），不受上面的 CC BY-NC 限制。

## 製作

**Saori**｜軟體工程師・系統分析師・生涯諮詢師
[更多 Saori 的作品與聯絡方式 →](https://lab.heysaori.com/links.html?utm_source=reelsstudio&utm_medium=github&utm_campaign=footer&utm_content=links)

---

<details>
<summary>給開發者</summary>

- `程式檔（不用打開）/claude/`：安裝到 `%USERPROFILE%\.claude\` 的 agents、skill 與工具包（`reels-studio/`，說明見裡面的 `README.md`）。檔案裡的 `{{STUDIO}}`、`{{HOME}}` 會在安裝時換成實際路徑。
- `程式檔（不用打開）/install.ps1`：安裝程式本體；`② 雙擊安裝.bat` 只負責找到它並執行（.bat 必須維持純 ASCII、CRLF）。
- 打包 Release：`python tools/build_release.py` → `dist/ReelsStudio.zip`（檔案直接放在 zip 最上層，解壓縮後只有一層資料夾）。上傳時檔名維持 `ReelsStudio.zip`，首頁的下載連結才會一直指向最新版；版本號寫在 `程式檔（不用打開）/VERSION`；發布時這份 README「目前版本」那一行、`① 先看我.html` 的版本標籤和 `CHANGELOG.md` 最上面一筆也要一起改（`build_release.py` 會檢查這四處的版本號一致，不一致就不打包）。

</details>

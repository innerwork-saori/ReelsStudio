# AGENTS.md

## 發布新版本

每次發布新版本，都要一起更新網站上的介紹頁：`C:\Code\heysaori\reelsstudio.html`（線上是 https://lab.heysaori.com/reelsstudio.html ）。介紹頁沒更新，這次發布就還沒完成。

- **版本號**：頁首 `hero-meta` 那一行的版本，要和 `程式檔（不用打開）/VERSION` 一致。
- **功能介紹**：對照 `CHANGELOG.md` 這一版的內容，把使用者會在意的新功能寫進對應的段落，改掉已經不符的說明。這一頁是介紹，不是版本記錄，小修正不用寫。如果這一版沒有需要介紹的改動，只改版本號就好。
- **描述和截圖**：主要功能有變時，`<meta name="description">` 也要改；控制台畫面有明顯改變時，提醒 Saori 換截圖（`images/reelsstudio-*.webp`）。
- 介紹頁在另一個 repo（heysaori），改之前先讀那邊的 `AGENTS.md`，並在那邊分開 commit。

`tools/build_release.py` 不會檢查這一頁，要自己確認。

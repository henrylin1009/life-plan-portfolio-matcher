# 數字的來源（2026-12-25 更新）

| 資產 | 歷史漲跌 | 長期年報酬（扣費用前） | 費用和配息 |
|---|---|---|---|
| 加拿大大盤股 | Kenneth French，Canada.Dat，加幣報酬，含股息 | 6.3%，FP Canada 2026 | XIC：MER 0.06%，過去 12 個月配息 1.97%（10/22） |
| 全球股 | Kenneth French，美國市場 65% 和美國以外已開發市場 35%，換成加幣 | 美股 6.4%、已開發國家 6.6%，FP Canada 2026 | XAW：0.22%，1.22%（10/22） |
| 加拿大債券 | 加拿大央行 5 年和 10 年公債殖利率，換算成報酬 | 3.2%，FP Canada 2026 | ZAG：0.09%，3.37%（11/30） |
| 現金 | 加拿大央行 3 個月國庫券（TB.CDN.90D.MID） | 2.4%，FP Canada 2026 | ZMMK：0.13%，2.41%（11/30） |
| 配息股（Covered call） | 推出來的，不是真實歷史：加拿大股票每月漲超過 1.8% 的部分讓掉 | 5.3%，推算 | ZWC：0.72%，6.50%（11/30） |
| 低波動美股 | Kenneth French，beta 最低的五分之一美股，換成加幣 | 4.8%，推算 | ZLU：0.33%，1.57%（11/30） |

## 一般假設
| 項目 | 數字 | 出處 |
|---|---|---|
| 物價 | 每年 2.1% | FP Canada／IFP 2026 |
| 薪水 | 每年 3.1% | FP Canada／IFP 2026 的 YMPE 成長率 |
| 房價 | 每年 3.1% | FP Canada／IFP 2026 的 Shelter |
| 房貸利率 | 每年 4.5% | 我們自己的假設。同一份準則的借款利率是 4.4% |

## 連結
- FP Canada／IFP 2026 公告：https://institutpf.org/en/communique/linstitut-de-planification-financiere-et-fp-canada-et-publient-les-normes-dhypotheses-de-projection-2026 （12/22 讀過，物價、薪水、房價、借款利率和各資產的報酬都對得上）
- FP Canada 2026 全文：https://www.fpcanada.ca/docs/professionalsitelibraries/standards/projection-assumption-guidelines.pdf?sfvrsn=6e32eebb_4 （讀的是自動整理的內容，沒有逐頁讀完）。是扣費用前的長期複利報酬，沒有給波動。
- Kenneth French：https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html ，檔案 F-F_International_Countries、Portfolios_Formed_on_BETA。版權屬 Kenneth R. French，所以這裡只附連結，沒有原始檔。
- 加拿大央行：https://www.bankofcanada.ca/valet/
- XIC：https://www.blackrock.com/ca/investors/en/products/239837/ishares-sptsx-capped-composite-index-etf
- XAW：https://www.blackrock.com/ca/investors/en/products/272108/ （舊連結的名字看起來像另一支美股基金，已換掉）
- ZAG、ZMMK、ZWC、ZLU：BMO 的基金單張，在 https://df.bmogam.com/assets/static/etf-profiles-pdfs/

## 為什麼配息股沒有用 ZWC 的真實歷史（12/22 查）
- ZWC 從 2017 年 2 月 3 日才有。
- BMO 的使用條款（https://bmogam.com/ca-en/legal/ ）只准用網站內容來評估要不要買他們的產品，也不准拿來開發機器學習模型。
- 沒有找到其他公開、而且條款允許這樣用的每月資料。

## 我們自己做的選擇（沒有外部來源）
資產和未來
- 全球股用 65% 美股、35% 其他已開發國家，沒有新興市場。XAW 裡面有新興市場。
- 美元兌加幣：Canada.Dat 同時有美元和加幣的報酬，兩個相除就是匯率。跟加拿大央行的月底匯率比過（223 個月，相關 0.994）。
- 沒有官方報酬假設的兩個資產：現金報酬加上 beta 乘以市場多賺的部分。
- 配息股每月漲幅的上限 1.8%。配息股和低波動基金的真實波動沒有拿來核對。
- 2,000 種未來：每次從歷史抄連續 12 個月。歷史到 2025 年 12 月，因為加拿大那份檔案只更新到那裡。
- 需求線用現金扣費用後的報酬（每年約 2.27%）。

怎麼選組合
- 100 次裡 90 次做得到算綠燈，70 到 89 次算黃燈，不到 70 次算紅燈。這兩條線沒有外部標準。
- 配息股最多 30%、三種壓力的大小、學習的起始範圍。
- 成長怎麼算：3/4 看一般情況，1/4 看運氣差（2,000 種未來裡倒數第 10%）。程式裡寫成「一般 + 1/3 運氣差」，比例一樣，起伏和配息的份量不用跟著改。這是我們用編出來的客戶試出來的，沒有外部來源。每個人都一樣，不會問。
- 需求線上方留的空間，每多 0.5 代價少到約三分之一。
- 必須的錢：只留機會離最好的 2 個百分點以內的組合。

畫面上的門檻
- 「換個情況」：每塊積木最多多或少 30%，一格 5%；退休最多早 10 年、晚 5 年，提早退休時退休金不會提早領。
- 自己加的收入（例如遺產）當成一定拿得到。
- 中文頁面的金額是英文頁面的 10 倍，用台幣示意，不是匯率。市場和退休金的資料還是加拿大的。
- 停止收入最短算 1 年。
- 運氣差、普通、運氣好是第 10、50、90 個百分位。壞的一年是 10 年 1 次，更慘的是 20 次 1 次。
- 停下來問：這個選擇原本的機會低於 20%，而且已經答過 2 題；或沒看的那頁差很多。一次最多問 2 次。
- 最大的弱點：同一個地方 40% 以上算集中；機會低於 93% 算剛好夠。
- 最有用的一件：試每月少花 200 元、晚 2 年退休、必須的大事晚 2 年。差不到 1 個百分點就說差別不大。

原始檔不在這裡，下載方法在 `data/README.md`。

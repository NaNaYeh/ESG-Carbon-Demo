# ESG Carbon Demo v1.0
七頁 Streamlit 教學原型。Python 3.10–3.12 建議。

## 執行（VS Code 終端機，位於本資料夾）
```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
瀏覽器開啟 http://localhost:8501。

## 分工
各組員修改 page/ 自己的頁面與對應 data/*_factors.csv。共用 app.py、utils/、.streamlit/ 由整合負責人管理。四個計算頁共用 utils/calculation.py；若需新增輸入欄位或改變計算函式參數，先協調共用元件，或將該頁所需流程複製到自己的頁面再修改。保留 utils/data_schema.py 的欄位與 session state 鍵。係數管理頁讀取四份 CSV，修改係數請與各頁負責人協調。

## 注意
所有係數均為未驗證示範值，不可用於正式盤查。公式為簡化乘法；正式版本應核對熱值、各氣體係數、GWP、單位及適用年度。CSV 欄位來源與年度必須更新。資料只存在當前 Streamlit session，重新連線可能遺失；CSV 是下載備份，非資料庫。此版本不含 Excel 匯入或登入。零使用量目前不接受。手動修改係數會標記未驗證。

## 驗收測試
固定燃燒柴油 1000 L × 2.7 = 2700；移動燃燒汽油 500 L × 2.3 = 1150；冷媒 R-410A 2 kg × 2088 = 4176；外購電力 10000 kWh × 0.5 = 5000。逐筆確認後 Dashboard 應為 13.026 tCO2e，Scope 1 為 8.026，Scope 2 為 5。未確認不得納入，刪除後應更新，空表不顯示下載與圖表。測試年度與廠區篩選。

## 時程建議
12/1 發放、12/2 公式與資料、12/4 個別功能、12/7 整合、12/8 驗收、12/9 簡報、12/10 演練、12/11 發表。

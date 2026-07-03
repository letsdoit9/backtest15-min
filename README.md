# Opening Range Breakout Screener

Rule-based screener jo Upstox API se live data lekar, pehli 3 candles (9:15-9:30) ka
range nikalta hai aur 4th candle (9:30-9:35) pe breakout detect karta hai — bullish/bearish
signal aur confidence score ke saath.

**Ye abhi ML model NAHI hai.** Ye rule-based hai (volume, candle body, VWAP, EMA, RSI ke
combination se score banata hai) aur har din ka data CSV me save karta hai. 2-3 mahine
data collect hone ke baad (ya `backtest.py` se purana data lekar turant) us CSV se hum
ML model train karenge — tab tak ye khud usable screener ki tarah kaam karega.

Tumhare paas already Upstox **access token** hai, isliye is setup me API key/secret
generate karne ya daily OAuth login script chalane ki zarurat NAHI hai — bas token
seedha `.env` file me paste karo.

---

## Step 1: Python Install Karo

1. https://www.python.org/downloads/ se Python 3.10+ install karo
2. Install karte waqt "Add Python to PATH" checkbox zaroor tick karo (Windows par)
3. Confirm karne ke liye terminal/command prompt me: `python --version`

## Step 2: Ye Folder Kahi Save Karo

Is poore `orb_screener` folder ko apne computer me kisi easy location pe rakho
(jaise `Desktop/orb_screener`)

## Step 3: Required Packages Install Karo

Terminal/Command Prompt kholo, is folder me jaao:

```
cd path/to/orb_screener
pip install -r requirements.txt
```

## Step 4: Access Token Set Karo

1. `.env.example` file ko copy karo, naam badal ke `.env` rakho (bina .example ke)
2. Usme apna access token bharo:

   ```
   UPSTOX_ACCESS_TOKEN=your_access_token_here
   ```

⚠️ Ye token Upstox ka rule hai ki **sirf 1 din valid rehta hai**, isliye roz naya
token generate karke `.env` file me update karna padega (jaise tum abhi already
kar rahe ho).

## Step 5: Apna Watchlist Set Karo

**Nifty50 (50 stocks) ke liye:**

```
python fetch_nifty50_instruments.py
```

Ye script Upstox ki official instrument list se khud accurate keys nikaal ke
`config_watchlist_nifty50.txt` banayegi. Uska content copy karke `config.py` ke
`WATCHLIST` dictionary me paste kar do (poori dictionary replace kar dena).

⚠️ Script terminal me batayegi agar koi symbol nahi mila (kabhi kabhi NSE pe
ticker/company badalta rehta hai) — un 1-2 stocks ko manually Upstox instrument
file me dhoondh lena ya skip kar dena.

**Custom/apni watchlist ke liye:**

`config.py` file kholo, `WATCHLIST` me apne stocks daalo. Har stock ke liye
"instrument_key" chahiye — ye Upstox ki instrument master file se milta hai:

https://assets.upstox.com/market-quote/instruments/exchange/complete.json.gz

## Step 6: Screener Chalao

9:35 AM ke baad (jab 4th candle complete ho chuki ho):

```
python main.py
```

Output terminal me dikhega, aur `output/screener_log.csv` me bhi save hoga.

---

## Roz Ka Workflow

1. Subah market khulne se pehle: apna naya access token `.env` file me update karo
2. 9:35 AM ke baad: `python main.py`
3. (Optional) Ise repeat kar sakte ho din me multiple baar bhi — jaise 9:35, 10:15,
   11:00 etc. par different opening range windows check karne ke liye
   (iske liye config me thoda change karna hoga — bata dena)

---

## Backtesting (Purana Data Se Screener Test Karna)

`backtest.py` file purane trading days ka historical data leke, wahi screener logic
(evaluate_stock — jo screener.py me hai) chalata hai, aur pata karta hai ki agar us
din breakout signal aata, to actual me price ka kya hua:

- **Successful Bull/Bear Breakout** — price breakout ke baad 1%+ (config ho sakta
  hai) us direction me aur chala gaya
- **Fake Breakout** — price breakout ke baad wapas opening range ke andar aa gaya
- **Range** — na target hit hua na wapas aaya

### Kaise Chalaye

1. `backtest.py` file kholo, upar "SETTINGS" section me `FROM_DATE` aur `TO_DATE`
   apni marzi se set karo (format: `"YYYY-MM-DD"`)
2. `.env` me access token set hona chahiye (Step 4 wala)
3. Terminal me:

   ```
   python backtest.py
   ```

4. Result `output/backtest_results.csv` me save hoga — isme har din/stock ka poora
   evaluate_stock() ka output (saare scores/features) + naya `actual_result` column
   hoga. Yehi file future me XGBoost model training ke liye seedha use hogi.

### Important Baatein

- **Upstox ki historical minute-data limit**: Upstox ki docs ke hisaab se minute/hour
  level candle data **January 2022 se** available hai (aage kabhi ye limit badle to
  bas `FROM_DATE` update kar dena, code me kuch change nahi karna). Isse pehle ki
  date daalne pe wo din khali data ki wajah se automatically skip ho jaayega.
- Ye kaafi saari API calls lagayega (days × stocks), isliye time lagega — terminal
  me progress dikhta rahega.
- Beech me rok bhi sakte ho (`Ctrl+C`) — jo results ban chuke hain wo already CSV
  me save hain (script row-by-row likhta hai, sab khatam hone ka wait nahi karta).
- Kisi din/stock ka data na mile (holiday, delisting, etc.) to wo automatically
  skip ho jaata hai, script crash nahi hota.

---

## Agla Step: ML Model

Jab `output/screener_log.csv` (roz ke live runs se) ya `output/backtest_results.csv`
(backtest se) me 1500-2000+ rows ho jaayein (matlab kaafi breakout events record ho
chuke hon), tab hum us labeled data (`actual_result` column already hai backtest
wali file me) pe XGBoost model train karenge aur rule-based confidence score ko
ML probability se replace karenge.

Jab ready ho, bata dena — main agla phase bana dunga.

---

## Important Disclaimer

- Ye tool sirf analysis/screening ke liye hai, koi trading recommendation nahi deta
- Rule-based confidence score guaranteed accuracy nahi hai — ise ek filter ki tarah use karo,
  apni risk management (stop-loss, position sizing) khud decide karo
- Live trading se pehle kam se kam 1 mahina paper-trading (bina real paisa lagaye) karke
  dekho ki signals kaisa perform karte hain

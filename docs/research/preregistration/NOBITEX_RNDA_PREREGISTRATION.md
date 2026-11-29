# پیش‌ثبت قفل‌شده NOBITEX-RNDA-L2-MAKER-01

**تاریخ ثبت:** 2026-11-29  
**وضعیت:** `PREREGISTERED_LOCKED_NOT_EXECUTED`  
**خانواده:** `RND-A-L2-PASSIVE-MARKET-MAKING`  
**مخزن/شاخه:** `angry0tiger-sudo/AliX` / `research/nobitex-hf-strategy`

## 1. فرضیه و فرض صفر

**H1:** سیاست Limit-only، long-only و inventory-aware روی `Nobitex Spot BTCUSDT` می‌تواند پس از fee و friction stress، چرخه‌های flat-to-flat با expectancy مثبت و افت سرمایه کنترل‌شده بسازد.

**H0:** expectancy خالص مثبت نیست، یا fillها با مدل صف محافظه‌کارانه اعتبار ندارند، یا نمونه/تعداد چرخه و پایداری fold برای ارزیابی کافی نیست.

## 2. دامنه

- Venue یگانه: `NOBITEX_SPOT`.
- Symbol یگانه: `BTCUSDT`.
- داده یگانه: REST عمومی و WebSocket عمومی Nobitex برای orderbook و public trades.
- هیچ quote، candle، trade، price feed یا خبر بازار از exchange دیگر ورودی نیست.
- Cross-exchange arbitrage ممنوع است؛ external price comparison ممنوع است.
- بدون API Key، Token، private endpoint، user channel یا credential.
- بدون margin، leverage، short، paper order یا real order.

## 3. کف داده

- حداقل 7 روز تقویمی prospective.
- حداقل 72 ساعت active observations پذیرفته‌شده؛ شامل روز/شب.
- طراحی capture: 84 segment × 110 دقیقه، فاصله اسمی 10 دقیقه بین segmentها.
- هر event باید capture time، exchange time، source و publisher offset داشته باشد.
- gap، reconnect و offset discontinuity حفظ می‌شود؛ interpolation/forward-fill ممنوع.
- اگر معنای aggressor-side در `public:trades` از سند/fixture رسمی روشن نباشد، fill simulator fail-closed و نتیجه `DATA_BLOCKED` است.
- M1.6 BTCIRT artifact برای BTCUSDT غیرمجاز است.

## 4. سیاست ثابت

1. سرمایه آغازین شبیه‌سازی: **1,000.0 USDT**؛ این یک فرض ثابت برای replay آفلاین است که مالک در 2026-11-30 تأیید کرده و موجودی واقعی یا NAV حساب Nobitex نیست؛ BTC اولیه صفر.
2. تنها یک سفارش شبیه‌سازی‌شده فعال در هر لحظه.
3. در وضعیت flat، Limit Buy غیرفعال روی best bid؛ شرط spread برای Cost-50 برابر حداقل 60bps و برای Cost-90 حداقل 100bps.
4. حداکثر quote size برابر 0.5% NAV و 1% عمق قابل مشاهده در همان سطح؛ max inventory برابر 5% NAV؛ flat tolerance حداکثر یک گام amount براساس market options عمومی، و dust باقی‌مانده چرخه کامل محسوب نمی‌شود.
5. پس از partial/full fill، باقیمانده quote خرید لغو و inventory موجود با Limit Sell غیرفعال روی best ask برای flat شدن عرضه می‌شود. تا flat شدن، خرید تازه ممنوع.
6. TTL سفارش 5s، حداکثر سن book برابر 1s، ورود/cancel latency برابر 250ms.
7. سفارش marketable در لحظه فعال‌شدن fill نمی‌شود و reject محسوب می‌شود؛ هیچ market fallback نداریم.
8. در انتهای نمونه، موجودی باقی‌مانده با best bid و هزینه خروج محافظه‌کارانه mark می‌شود؛ چرخه ناقص به‌عنوان completed cycle شمرده نمی‌شود.

## 5. مدل صف و fill

- queue ahead در لحظه فعال‌شدن = تمام حجم مشاهده‌شده همان سطح × 1.25.
- cancel در L2 باعث کاهش queue ahead نمی‌شود.
- فقط معامله aggressor-side معتبر در همان قیمت یا بهتر می‌تواند queue ahead را مصرف کند.
- partial fills پشتیبانی می‌شود.
- اگر side semantics نامعلوم باشد، هیچ fill ساخته نمی‌شود.
- markoutهای 1s/5s/30s فقط metric گزارش‌اند و پس از مشاهده outcome به فیلتر ورود تبدیل نمی‌شوند.

## 6. هزینه

- فرض پایه منتشرشده maker: 10bps هر سمت، مشروط به تأیید جدول رسمی کارمزد در زمان ارزیابی.
- Cost-50 و Cost-90، کل friction رفت‌وبرگشت هستند و fee baseline را شامل می‌شوند؛ fee دوبار کسر نمی‌شود. هزینه مؤثر برابر `max(cost_scenario, buy_maker_fee + sell_maker_fee)` و reserve stress برابر `max(0, effective_friction - measured_maker_fees)` است.
- اگر نرخ maker واقعی بیش از 10bps در هر سمت باشد، هزینه بالاتر اعمال می‌شود.
- حداقل spread برابر cost scenario + 10bps است؛ این پارامتر sweep نمی‌شود.

## 7. Split و معیار پذیرش

- 20% اول داده معتبر: فقط data/execution calibration؛ هیچ معامله‌ای انجام نمی‌شود.
- 80% باقیمانده: چهار fold زمانی متوالی و بدون shuffle.
- واحد معامله: چرخه کامل flat-to-flat، نه quote update یا partial fill.
- در هر دو cost scenario:
  - NetPF ≥ 1.10
  - Completed OOS cycles ≥ 100
  - MaxDD ≤ 15%
  - حداقل 3/4 fold پایدار
  - stable fold: ≥20 چرخه، net PnL مثبت، fold PF > 1.0
- عدم کفایت داده/چرخه = `INSUFFICIENT_SAMPLE / NO-GO`؛ بدون sweep یا تغییر آستانه.
- `GLOBAL_DSR=NOT_COMPUTABLE` تا reconciliation کامل تاریخچه آزمایش‌ها؛ بنابراین هیچ Champion promotion مجاز نیست حتی در صورت PASS اقتصادی موقت.

## 8. توقف و safety

- gap/offset integrity نامعتبر یا trade-side نامشخص: `DATA_BLOCKED`.
- کمتر از 72h active data یا کمتر از 100 چرخه OOS: `INSUFFICIENT_SAMPLE / NO-GO`.
- شکست هر economic gate در هر سناریو: `ECONOMIC_NO_GO`.
- داده پولی، private API، سایر venueها، cross-exchange comparison یا سفارش: stop فوری.

مقادیر اجباری:

```text
Champion=null
order_permission=false
trading_authorization=NO-GO
holdout_access=false
posthack_access=false
paper_orders=false
real_orders=false
private_api_calls=0
```

## 9. اصلاحیه پیش‌ثبت در 2026-11-30

به دستور صریح مالک، مقدار ثابت evaluation.initial_nav_usdt=1000.0 برای اندازه‌گذاری شبیه‌سازی ثبت شد. این مقدار فقط فرض سرمایه آزمایشی است و به معنی موجودی حساب، وجه قابل معامله یا NAV واقعی در Nobitex نیست.

- مقدار اولیه NAV: **1,000.0 USDT**
- سقف quote بر مبنای 0.5% NAV: **5.0 USDT**
- سقف inventory بر مبنای 5% NAV: **50.0 USDT**
- این تغییر فقط مانع نبود NAV را رفع می‌کند؛ هیچ مجوز سفارش، paper trading، دسترسی خصوصی یا تغییر معیار اقتصادی ایجاد نمی‌کند.
- هرگونه override در زمان اجرا که با مقدار پیش‌ثبت‌شده متفاوت باشد همچنان رد می‌شود.

## 10. وضعیت ثبت

این سند و فایل JSON متناظر به‌عنوان پیش‌ثبت ثبت می‌شوند. تا لحظه ثبت این سند، هیچ capture تازه، fill simulation، paper order یا real order اجرا نشده است. هر مرحله داده/ارزیابی بعدی باید workflow مجزا در GitHub Actions داشته باشد و فقط از artifactهای Nobitex BTCUSDT با SHA-256 قفل‌شده بخواند.

# گزارش جامع تحقیق و توسعه AliX برای یافتن مسیر اقتصادی در Nobitex Spot

**تاریخ:** 2026-11-29  
**مخزن:** `angry0tiger-sudo/AliX`  
**شاخه:** `research/nobitex-hf-strategy`  
**وضعیت:** تحقیق مستند تکمیل شد؛ یک نامزد تازه پیش‌ثبت شد؛ هنوز هیچ استراتژی سودده تأیید نشده است.

## 1. خلاصه مدیریتی

### 1.1 تصمیم

**هیچ‌یک از پروژه‌ها و نتایج عمومی بررسی‌شده، مدرک کافی برای معرفی یک استراتژی سودده و قابل انتقال به AliX روی نوبیتکس Spot ارائه نمی‌کند.** در اغلب مخازن، اتصال API، اندیکاتور، یا ربات قابل اجرا وجود دارد، اما گزارش مستقل و قابل بازتولید شامل داده خام، فهرست کامل معاملات، کارمزد واقعی، لغزش، صف سفارش و ارزیابی خارج از نمونه وجود ندارد.

در میان خانواده‌های جدید، **RND-A: بازارسازی غیرفعال L2 با کنترل موجودی و adverse selection** انتخاب شد؛ نه به این دلیل که سوددهی آن ثابت شده، بلکه چون از نظر سازوکار اقتصادی با مدل‌های جهت‌دار OHLCV که قبلاً در AliX شکست خورده‌اند متفاوت است و از داده عمومی خود نوبیتکس قابل مطالعه است. ارزیابی آن باید از یک دروازه امکان‌سنجی اسپرد/کارمزد و اعتبار شبیه‌ساز صف عبور کند. اگر داده و تعداد چرخه‌های کافی تولید نشود، نتیجه باید `INSUFFICIENT_SAMPLE / NO-GO` باشد، نه یک sweep پارامتری تازه.

### 1.2 نتیجه‌های قطعی از شواهد قبلی AliX

- مسیرهای جهت‌دار قبلی، از جمله چند نسخه Donchian، M6، M7 و M8.3، برای دروازه‌های اقتصادی پروژه نتیجه قابل قبول تولید نکرده‌اند. برای مثال، M8.3 روی 16 ترکیب OBI/Microprice در BTCUSDT هیچ ترکیبی را به‌طور هم‌زمان به `NetPF >= 1.10`، حداقل 100 معامله و `MaxDD <= 15%` نرساند. این نتیجه فقط درباره همان قواعد ورود/خروج جهت‌دار و همان داده و هزینه‌های مدل‌شده است؛ بازارسازی غیرفعال را آزمایش نکرده است.
- «Maker fee proxy» در یک آزمایش قدیمی V4-AM به‌هیچ‌وجه شبیه‌سازی صف سفارش Limit نبود؛ بنابراین آن نتیجه را نمی‌توان شاهد شکست یا موفقیت Passive Market Making دانست.
- در ADR-069 خانواده‌های RND-A، RND-B و RND-C صرفاً پیشنهاد بودند و هویت آزمایش قفل‌شده نداشتند. این دستور مالک، اختیار انتخاب را به مجری داده است؛ در نتیجه RND-A اکنون به‌عنوان تنها نامزد جدید ثبت می‌شود. هیچ مسیر دیگری موازی sweep نمی‌شود.
- `GLOBAL_N=UNKNOWN` و `GLOBAL_DSR=NOT_COMPUTABLE` باقی می‌ماند. موفقیت CI یا یک نتیجه مثبت در یک نامزد، مجوز اعلام Champion نیست.

### 1.3 محدودیت‌های غیرقابل مذاکره

- بازار و محل هرگونه ارزیابی/اجرای مفروض: فقط **Nobitex Spot**.
- نماد نامزد اول: `BTCUSDT`.
- داده بازار از صرافی دیگر، قیاس قیمت بین صرافی‌ها و Cross-Exchange Arbitrage ممنوع است.
- استفاده از منابع عمومی GitHub، TradingView، مقالات و مستندات فقط برای پژوهش روش‌شناسی است؛ داده قیمت/دفتر سفارش/معامله آن‌ها ورودی AliX نمی‌شود.
- فقط REST/WS عمومی نوبیتکس؛ بدون API خصوصی، کلید، حساب، خرید API، دیتافید یا runner پولی.
- بدون Holdout، Post-Hack، سفارش Paper یا سفارش واقعی.
- `Champion=null`، `order_permission=false`، `trading_authorization=NO-GO` ثابت می‌ماند.

---

## 2. بررسی پروژه‌های متن‌باز مرتبط با Nobitex

بررسی مخازن با جستجوی GitHub و بازبینی ساختار فایل‌ها/README/کد انجام شد. تعداد ستاره‌ها به‌عنوان معیار کیفیت یا سوددهی استفاده نشده است.

| پروژه | نوع و قابلیت‌های قابل مشاهده | ارزش استفاده برای AliX | نتیجه ممیزی و محدودیت |
|---|---|---|---|
| [nobitex/docs-api](https://github.com/nobitex/docs-api) | مخزن رسمی مستندات API نوبیتکس؛ Apache-2.0؛ مرجع endpointها و پیام‌های بازار | منبع مرجع قرارداد REST/WS و رفع ابهام API | استراتژی معاملاتی یا مدرک سوددهی نیست. اولویت اول برای قرارداد اتصال |
| [heppycat/nobitex](https://github.com/heppycat/nobitex) / `nobitex-peach` | کتابخانه Python برای API v2؛ داده عمومی orderbook/trades/OHLC، WebSocket و متدهای حساب/سفارش | الگوی نام‌گذاری endpointها، مدل پاسخ، تست و سازگاری API؛ می‌تواند برای مقایسه طراحی آداپتور استفاده شود | کتابخانه اتصال است نه آلفا. شامل قابلیت‌های خصوصی/معامله/برداشت نیز هست؛ هیچ‌کدام برای این R&D لازم نیست. نباید بدون audit امنیتی/مجوز و تست قرارداد به وابستگی AliX تبدیل شود |
| [milad-azami/Nobitex](https://github.com/milad-azami/Nobitex) | کتابخانه قدیمی Python با `requests`؛ login، market data و افزودن/لغو سفارش | مرجع تاریخی ساده برای فهم payloadهای قدیمی | 58 commit و 39 ستاره در صفحه بررسی‌شده؛ کد نمونه قدیمی و مخلوط‌کننده دسترسی حساب و سفارش است. برای production یا آداپتور جدید توصیه نمی‌شود |
| [avangardistic/Nobitex-Quant-System](https://github.com/avangardistic/Nobitex-Quant-System) | سیستم Python شامل بک‌تستر، موتور هزینه، داده‌گیر، walk-forward، correctness checks، استراتژی‌های MA/RSI و لایه paper/live | بهترین مرجع معماریِ دیده‌شده برای جداسازی `strategy / data / execution / costs / backtest / reports` و ایده تست‌های correctness | مخزن همچنین کد live trading و اتصال سفارش دارد. README خودش می‌گوید عملکرد تاریخی تضمین سود نیست؛ نمونه‌های README عمدتاً BTCIRT هستند. صرف وجود موتور هزینه یا walk-forward هیچ نتیجه سوددهی را ثابت نمی‌کند. کپی مستقیم کد live ممنوع/غیرضروری است |
| [hrft/nobitex_trading](https://github.com/hrft/nobitex_trading) | اسکنر Fibonacci/SR و سیگنال؛ OHLCV یک‌ساعته، EMA/RSI/MACD/Bollinger و گزارش‌های سیگنال | می‌توان منطق اسکن/اندیکاتور را به‌عنوان فرضیه برای مقایسه مفهومی خواند | شواهد مستقل PF/MaxDD و trade log قابل بازتولید پیدا نشد. فایل `Nobitex_API_Token.txt` در درخت عمومی مخزن دیده می‌شود؛ محتوای آن عمداً خوانده نشد. این یک هشدار جدی بهداشت اسرار است؛ هیچ کد یا credential از آن کپی نشود |
| [mahdi7985-glitch/Nobitex-signal-bot](https://github.com/mahdi7985-glitch/Nobitex-signal-bot) | ربات سیگنال/اعلان با RSI، MACD، EMA، SMA، ADX، ATR، Bollinger، حجم و paper simulation | ایده برای ثبت ویژگی‌ها، امتیازدهی سیگنال و اعلان؛ نه برای کپی مدل | README پروژه را در حال توسعه توصیف می‌کند. فهرست معامله و معیارهای مستقل/قابل بازتولید PF، MaxDD و هزینه واقعی ارائه نمی‌کند؛ مدرک سوددهی محسوب نمی‌شود |
| [hadiazt/nobitex.js](https://github.com/hadiazt/nobitex.js) | SDK جاوااسکریپت برای Nobitex؛ API و روش امضای Ed25519 | مرجع تکمیلی برای شناخت قراردادهای API و تغییرات احراز هویت | زبان/کاربرد متفاوت؛ استراتژی معاملاتی یا نتیجه اقتصادی ندارد |
| [1AlirezaTaheri/nobitex-bale-trader](https://github.com/1AlirezaTaheri/nobitex-bale-trader) | پروژه Python نسبتاً جدید با ساختارهای backtest، execution، indicators، risk و paper/shadow | ایده ساختار پوشه‌ها و تفکیک لایه‌ها | README صریحاً استراتژی‌ها را `NOT VALIDATED` می‌داند؛ مخزن کوچک/جدید است و داده سوددهی مستقلی ندارد |

### 2.1 پروژه‌هایی که نباید به‌عنوان مسیر آماده انتخاب شوند

- [Freqtrade](https://www.freqtrade.io/) روی CCXT تکیه دارد. فهرست فعلی صرافی‌های CCXT که بررسی شد، Nobitex را به‌عنوان exchange id پشتیبانی‌شده نشان نمی‌دهد. بنابراین Freqtrade به‌صورت out-of-the-box برای Nobitex قابل اتکا نیست؛ استفاده از آن مستلزم آداپتور سفارشی CCXT یا اتصال اختصاصی است. این کار صرفاً هزینه نگهداری/قرارداد API ایجاد می‌کند و مزیت معاملاتی نمی‌سازد.
- [arh1018/trading-bot](https://github.com/arh1018/trading-bot) / `nbtrend` از قیمت جهانی/TradingView برای تشخیص روند استفاده می‌کند. چنین مرجعی با محدودیت این دستور برای داده و تصمیم بازار داخل نوبیتکس سازگار نیست؛ از طراحی آن استفاده نمی‌شود.
- برخی مخازن دیگر یا README بسیار کم‌حجم دارند یا نسخه‌های `backtest_profitable_only` ارائه می‌کنند، بدون اینکه پروتکل انتخاب مدل، trade log کامل و معیار ضد بیش‌برازش مشخص داشته باشند. نتایج آن‌ها قابل استفاده به‌عنوان شاهد سوددهی نیست.
- پروژه‌های دارای متد order، wallet، withdrawal یا API token نباید صرفاً به‌دلیل باز بودن GitHub اجرا شوند. اجرای کد شخص ثالث با دسترسی حساب، ریسک عملیاتی و امنیتی غیرضروری است.

### 2.2 حکم درباره استفاده از کد

هیچ استراتژی معاملاتی یا ماژول live از پروژه‌های بالا به AliX کپی نمی‌شود. استفاده مجاز در این مرحله محدود است به:

1. قرارداد API و مدل‌سازی payload از مستندات رسمی؛
2. ایده‌های معماری بک‌تستر/هزینه/گزارش از Quant System؛
3. ایده‌های اندیکاتوری صرفاً برای ثبت فرضیه، نه برای پذیرش ادعای عملکرد.

مجوز هر فایل، وابستگی، زنجیره supply-chain و security posture باید پیش از هر reuse واقعی جداگانه بررسی شود.

---

## 3. TradingView، DEV و شواهد استراتژی‌های کلاسیک

**اصل ارزیابی:** اعداد تبلیغاتی نویسنده، شواهد خام بک‌تست، و نتیجه مستقل خارج از نمونه سه چیز متفاوت‌اند. PF بالا یا Win Rate بالا بدون تعداد معاملات، drawdown بر حسب درصد، هزینه، روش fill و فایل معاملات قابل بازتولید، شاهد کافی نیست.

| استراتژی/نمونه | بازار مناسب نظری | شواهد منتشرشده قابل مشاهده | کیفیت شاهد و محدودیت | پیاده‌سازی احتمالی در AliX |
|---|---|---|---|---|
| Trend Filter + MACD Cross | بازار رونددار؛ فیلتر EMA/ADX و کراس MACD | ادعای `PF 2.04 / MaxDD 5.2%` مطرح‌شده در دستور مالک در جستجوی مستقل این بررسی با گزارش خام/نماد/بازه/تعداد معاملات منطبق تأیید نشد | **تأییدنشده**؛ این اعداد نباید در مدل‌کارت AliX درج شوند | فقط به‌عنوان baseline ساده بعد از قفل قرارداد: فیلتر روند، کراس MACD و ورود در کندل بعدی؛ داده صرفاً Nobitex و هزینه واقعی/استرس |
| 4H Breakout + Trailing Stop | رونددار و بریک‌اوت؛ نامزد طبیعی برای بازارهای پرشتاب | ادعای `PF 1.32 / MaxDD 3.59%` از مثال دستور مالک در جستجوی حاضر به گزارش خام قابل ردیابی و قابل بازتولید منتسب نشد | **تأییدنشده**؛ venue، تعداد معاملات، هزینه، روش fill و بازه مشخص/تطبیق‌پذیر نیست | هیچ پیاده‌سازی تازه‌ای بر اساس عدد ادعایی ساخته نمی‌شود؛ Donchian/Breakout در سابقه AliX سابقه شکست اقتصادی دارد |
| Gaussian Channel | روندهای ممتد و breakout از کانال؛ عملکرد ضعیف در rangeهای پرنویز محتمل است | اسکریپت عمومی TradingView با فیلتر Gaussian چندقطبی و باندهای فیلترشده True Range موجود است | کد/منطق قابل مشاهده‌تر از اسکریپت‌های محافظت‌شده است، اما خود صفحه تنظیمات commission/slippage را به‌صورت معتبر برای همه بازارها تثبیت نمی‌کند و مدرک مستقلِ CAGR 50%/DD 36.5% برای انتقال به Nobitex وجود ندارد | قابل تبدیل به rule-based feature، اما به دلیل هم‌پوشانی با خانواده‌های trend-following قبلی در صف اول نیست |
| Donchian / Turtle breakout + ATR trailing | روندهای میان‌مدت؛ در بازار range مستعد whipsaw | مقاله DEV گزارش می‌کند BTCUSD H4 با `PF≈1.08` و D1 با `PF≈1.43` و 148 معامله؛ drawdown درصدی و venue/Spot به‌شکل کافی روشن نیست | بک‌تست نویسنده، بدون اثبات بیرونی و با ابهام venue/cost؛ در AliX خانواده Donchian قبلاً نتیجه منفی داشته است | **عدم تکرار** در این R&D؛ فقط benchmark تاریخی ثبت شود |
| MACD ReLoaded | روندهای H4؛ ترکیب سیگنال و فیلتر/خروج MACD | مقاله DEV گزارش `PF≈1.45` و 111 معامله برای حالت long-only H4، با drawdown حدود 19,537 دلار به ازای 1 BTC؛ نمونه مربوط به Exness BTCUSD و swap است. نویسنده همچنین می‌گوید پس از اصلاح چندآزمونی از 36 ترکیب، هیچ‌یک از نتایج از اصلاح عبور نکردند، پس عدد PF خام به‌تنهایی تأیید آماری نیست | از نظر محصول Spot معادل نیست؛ هزینه و ریسک مشتقه با Nobitex Spot قابل مقایسه مستقیم نیست | تنها منطق سیگنال را می‌توان به‌عنوان baseline تحقیقاتی بررسی کرد؛ این نتیجه را به Spot نسبت ندهیم |
| CPIPS23 Sniper v3 | ادعای چندتایم‌فریمی Trend Continuation؛ BTC 4H و ETH 30m | صفحه TradingView ادعا می‌کند BTC: `PF 1.48`، `WR 45%`، `MaxDD 2.31%` و 86 معامله؛ ETH: `PF 1.31`، `MaxDD 1.21%` و 123 معامله | اسکریپت **Protected/Closed-source** است؛ trade list، CSV، کد و بازتولید مستقل وجود ندارد. تعداد BTC نیز کمتر از حد 100 معامله پروژه است. این‌ها ادعای نویسنده‌اند، نه نتیجه تأییدشده | کپی/بازتولید مستقیم ممکن نیست؛ تنها سه‌گانه EMA و فیلتر روند به‌عنوان فرضیه عمومی می‌تواند مستقل طراحی شود |
| RSI + Bollinger mean reversion | بازار Range و نوسان بازگشتی؛ در روند قوی احتمال catching a falling knife | در پروژه‌های Nobitex و نمونه‌های عمومی به‌عنوان استراتژی پایه دیده می‌شود؛ شواهد سوددهی مستقل معتبر برای همین نماد/هزینه نوبیتکس در بررسی حاضر پیدا نشد | فرضیه ساده و قابل آزمون است، اما آستانه‌های RSI/Bollinger به‌شدت مستعد sweep/overfit هستند | در اولویت دوم؛ فقط با یک آستانه از پیش‌ثبت‌شده، regime gate و ارزیابی OOS ثابت |
| FVG / Imbalance fill | ادعا می‌شود بعد از displacement قیمت به FVG برمی‌گردد؛ regime وابسته | بررسی ثانویه Tickfloor برای خانواده FVG و قواعد مرتبط، در یک grid بزرگ‌تر 270 آزمایش، صفر بازمانده پس از تصحیح Benjamini–Hochberg گزارش می‌کند؛ در کنار آن نتیجه TJR/ICT جداگانه منفی است | منبع ثانویه و روش قابل ممیزی کامل نیست؛ با این وجود شاهدی علیه پذیرش پیش‌فرض ادعای edge است | فقط به‌صورت تعریف الگوریتمی و بدون تفسیر چشمی؛ در اولویت پایین |
| ICT Liquidity Sweep + FVG | بازار نوسانی حول سطوح نقدشوندگی؛ fake breakout / sweep | بررسی‌های ثانویه گزارش می‌کنند نمونه TJR/ICT در 23 جفت طی یک‌سال فقط 24 معامله و میانگین حدود `-0.878R` به ازای معامله داشته؛ یک آزمون دیگر 0/5 برتری پایدار برای sweep گزارش می‌کند | تعداد معاملات ناچیز، منبع ثانویه و بدون اعتبارسنجی مستقل؛ زبان مفهومی این استراتژی به‌سادگی subjective می‌شود | فعلاً انتخاب نشود. فقط با تعریف دقیق swing، سطح، trigger و fill قابل کدنویسی می‌تواند نامزد آینده شود |

### 3.1 چرا اعداد نمونه‌های معروف را به AliX منتقل نمی‌کنیم؟

- تفاوت Venue: BTCUSD در صرافی/مشتقه‌ای دیگر مساوی BTCUSDT Spot نوبیتکس نیست.
- تفاوت ساختار محصول: swap/perpetual امکان short، funding و اهرم دارد؛ Spot long-only ندارد.
- تفاوت fill: کندل close به معنای امکان اجرا در close نیست؛ برای سفارش Limit باید صف، latency، partial fill و cancel در نظر گرفته شود.
- تفاوت هزینه: کارمزد، حداقل اندازه، tick/step، عمق و spread نوبیتکس تعیین‌کننده است.
- تفاوت بازه: انتخاب بهترین بازه پس از دیدن نتایج، گزارش PF/MaxDD را به یک نمونه in-sample آلوده تبدیل می‌کند.
- تفاوت تعداد معاملات: 86 معامله یا تعداد بسیار کم، برای ادعای robustness و عبور از gate حداقل 100 معامله کافی نیست.

---

## 4. روش‌های جدید و ارزیابی شواهد

### 4.1 بازارسازی غیرفعال (Passive Market Making)

**مزیت:** به‌جای پیش‌بینی جهت قیمت، تلاش می‌کند اسپرد را با سفارش Limit کسب کند. برای یک سیستم Spot می‌تواند خرید در bid و فروش موجودی در ask را به چرخه‌های flat-to-flat تبدیل کند.

**موانع:** کارمزد هر سمت، صف در قیمت، سفارشات پنهان/تجمیع‌شده، partial fill، cancel latency، adverse selection، inventory drift و هزینه خروج اضطراری. دفتر سفارش L2 نوبیتکس در سطح قیمت تجمیع‌شده است و شناسه سفارش‌های صف را نشان نمی‌دهد؛ پس جایگاه دقیق سفارش ما معلوم نیست.

**شاهد روش‌شناسی:** یک مخزن آزمایشی بازارسازی با شبیه‌سازی event-driven و صف سفارش نشان می‌دهد که نتیجه به جایگاه جلو/عقب صف بسیار حساس است؛ سناریوی realistic back-of-queue در نمونه‌های بررسی‌شده منفی بوده و حتی برخی سناریوهای مثبت به فرض front-of-queue و هزینه‌نداشتن/هزینه ناکامل وابسته‌اند. این پروژه داده Binance USD-M را به‌کار برده و **داده یا استراتژی آن برای AliX قابل استفاده نیست**؛ فقط درس روش‌شناختی آن، یعنی مدل صف و latency، قابل اقتباس است.

**ریسک:** بالا از نظر مهندسی و متوسط تا بالا از نظر زیان inventory. فرصت سوددهی در این نقطه **کم/تأییدنشده** است.

### 4.2 Liquidity Sweep / Stop-run reversal

**مزایا:** فرضیه رفتار قابل توضیح پیرامون سقف/کف‌های محلی؛ می‌تواند fake breakoutها را شناسایی کند.

**معایب:** تعریف swing و sweep معمولاً پس از دیدن چارت دست‌کاری‌پذیر است؛ به volume/tick sequence و اجرای پس از تأیید نیاز دارد؛ stop clustering واقعی از L2 تجمیعی قابل مشاهده نیست. شواهد مستقلِ بررسی‌شده برای نسخه‌های ICT کیفیت کافی نداشت و بعضاً منفی بود.

**داده:** معاملات عمومی نوبیتکس، OHLCV همان بازار، book event، timestamp دقیق و gaps. از اطلاعات بازارهای دیگر استفاده نشود.

**ریسک:** بالا؛ به‌ویژه در برگشت‌های کاذب و حرکت‌های رونددار.

### 4.3 Imbalance / Fair Value Gap

**مزایا:** تعریف قابل الگوریتمی برای displacement و برگشت به محدوده خالی، در صورت تعریف دقیق.

**معایب:** FVG به‌تنهایی تضمین نمی‌کند سفارش در منطقه با fill مطلوب اجرا شود؛ هزینه، gap، و حرکت روندی می‌تواند برگشت را متوقف کند. شواهد تست ثانویه بررسی‌شده برتری پس از هزینه را ثابت نمی‌کند.

**داده:** OHLCV نوبیتکس؛ برای fill و ترتیب درون‌کندلی، L2/trade events. برچسب باید فقط پس از بسته‌شدن کندل/تأیید تعریف‌شده در دسترس باشد.

**ریسک:** متوسط تا بالا؛ مستعد parameter mining.

### 4.4 Supply/Demand Zones و Order Block

**مزایا:** چارچوبی برای خلاصه‌کردن واکنش قیمت و تجمع نقدشوندگی در سطوح.

**معایب:** تعاریف رایج غالباً دستی و subjective هستند؛ وجود کندل مخالف قبل از حرکت، اثبات فعالیت market maker یا نهاد بزرگ نیست. ناحیه پس از وقوع حرکت با hindsight انتخاب می‌شود.

**داده:** فقط OHLCV و معاملات نوبیتکس، به‌علاوه تعریف ثابت و ماشین‌خوان برای ساخت zone، عمر zone، invalidation و touch. L2 کمک می‌کند اما هویت بازیگر را آشکار نمی‌کند.

**ریسک:** بالا از نظر بیش‌برازش/سوگیری نگاه‌به‌آینده.

### 4.5 Cross-asset Lead-Lag داخل خود نوبیتکس

**مزایا:** از حرکت نسبی بین جفت‌های Spot همان صرافی استفاده می‌کند، بدون هیچ داده/معامله بین‌صرافی.

**معایب:** خانواده M7 در AliX قبلاً در 5/9 pair و دو سناریوی هزینه نتیجه اقتصادی منفی و fold instability داشت. در صورت انتخاب مجدد باید فرضیه تازه و داده/ویژگی بنیادی متفاوت داشته باشد؛ صرفاً عوض‌کردن مدل یا symbolها مجاز نیست.

**داده:** تاریخچه چند جفت USDT از خود Nobitex، timestamps مشترک و قابل ممیزی، OHLCV و volume، gap و schema ثابت.

**ریسک:** متوسط تا بالا؛ در حال حاضر اولویت پایین‌تر از RND-A چون شواهد قبلی آن رد شده است.

### 4.6 آربیتراژ مثلثی در داخل Nobitex Spot

این روش با ممنوعیت Cross-Exchange فرق دارد، چون سه تبدیل داخل همان بازار/صرافی انجام می‌شود؛ اما **در این دستور انتخاب نمی‌شود**. هر چرخه سه اجرای واقعی، سه کارمزد، محدودیت precision/min-notional، زمان اجرای ناهماهنگ و ریسک legging دارد. با کارمزد پایه و عمق واقعی، فرصت‌های ظاهری می‌توانند قبل از اجرای leg سوم از بین بروند. هیچ منبع یا داده فعلی برای اثبات سوددهی آن روی Nobitex نداریم. اگر روزی بررسی شود، فقط با داده و quoteهای داخلی نوبیتکس و بدون مقایسه قیمت بین صرافی‌ها خواهد بود.

### 4.7 جریان On-chain / USDT whale flow

**مزایا:** می‌تواند زمینه جریان سرمایه را اضافه کند.

**معایب:** زمان‌بندی واقعی availability، برچسب آدرس و انتساب به نوبیتکس، پوشش provider، لایسنس و تأخیر داده مسئله‌ساز است. حتی داده رایگان explorer ممکن است پایدار، قابل snapshot یا مجاز برای استفاده خودکار نباشد. ارتباط مستقیم آن با microstructure یک نماد در نوبیتکس اثبات نشده است.

**ریسک:** متوسط؛ هزینه غیرنقدی اعتبارسنجی/کیفیت داده بالا. برای فاز اول انتخاب نشد.

---

## 5. هزینه‌ها و قابلیت داده نوبیتکس

### 5.1 داده عمومی

- مستندات رسمی Nobitex برای دفتر سفارش REST نسخه 3 endpoint عمومی orderbook را منتشر کرده و مستندات WebSocket کانال `public:orderbook-{MARKET_SYMBOL}` را ارائه می‌کند.
- کانال candle عمومی نیز برای برخی resolutionها وجود دارد؛ داده OHLC از API رسمی قابل دریافت است.
- Collector موجود AliX برای BTCUSDT از REST seed و WebSocket عمومی book و trades استفاده می‌کند و رکوردهای capture time، exchange timestamp، publisher offset و gap را نگه می‌دارد.
- برای RND-A باید قرارداد trade-side به‌صورت صریح از سند رسمی/نمونه payload تأیید شود. اگر معلوم نشود `type=buy/sell` سمت aggressor است یا نه، شبیه‌ساز اجازه fill ندارد.
- داده‌های M1.6 با نماد BTCIRT و مشکلات integrity، برای این نامزد BTCUSDT ورودی واجدشرایط نیستند.

### 5.2 کارمزد

جدول عمومی کارمزد بررسی‌شده برای tier پایه بازارهای USDT، نرخ maker حدود `0.10%` در هر سمت و taker حدود `0.13%` در هر سمت نشان می‌دهد؛ نرخ دقیق به سطح/گردش 30 روزه و شرایط حساب بستگی دارد. در نتیجه maker رفت‌وبرگشت اسمی حدود 20 bps است، نه صفر. این مقدار در این گزارش **فرض پایه منتشرشده** است و پیش از هر ارزیابی اقتصادی باید با جدول رسمی همان تاریخ و tier مرتبط تطبیق داده شود. این پژوهش هیچ API خصوصی یا کلید حسابی برای خواندن tier استفاده نمی‌کند.

### 5.3 GitHub Actions و هزینه اجرا

در این طرح از runner استاندارد `ubuntu-latest` و ابزارهای متن‌باز استفاده می‌شود. طبق مستندات GitHub، runnerهای استاندارد برای مخزن public شامل سهمیه رایگان‌اند؛ runnerهای بزرگ/اختصاصی یا سرویس‌های داده پولی استفاده نمی‌شوند. ظرفیت، concurrency و مدت workflow باید با سقف‌های رایگان مخزن سازگار بماند. اگر سقف رایگان یا quota مانع اجرای آزمایش شد، مرحله متوقف می‌شود؛ هزینه‌کردن مجاز نیست.

---

## 6. جدول مقایسه مسیرها

«احتمال موفقیت» در این جدول یک **prior کیفی مهندسی** است، نه درصد آماری. AliX برای این خانواده‌ها base-rate معتبر ندارد و `GLOBAL_DSR` نیز قابل محاسبه نیست؛ ساختن عدد 20% یا 60% صرفاً دقت کاذب تولید می‌کرد.

| مسیر | مزیت | عیب/مانع اصلی | هزینه مستقیم | احتمال نسبی موفقیت | سازگاری Nobitex Spot |
|---|---|---|---|---|---|
| Passive L2 Market Making (RND-A) | سازوکار جدید، درآمد بالقوه از spread، نیازمند پیش‌بینی جهت بلندمدت نیست | کارمزد 2 طرف، صف نامعلوم L2، fill تخمینی، adverse selection و inventory | صفر برای داده عمومی/GH استاندارد؛ هزینه مهندسی بالا | **کم، هنوز اثبات‌نشده** | **زیاد از نظر داده/API؛ نامعلوم از نظر سود** |
| RSI/Bollinger range mean reversion | ساده، قابل توضیح، هزینه پیاده‌سازی پایین | شکست در trend regime و خطر threshold mining؛ شاهد Nobitex OOS نداریم | صفر | کم | زیاد |
| Trend Filter + MACD | ابزار شناخته‌شده، پیاده‌سازی ساده | ادعاهای PF/MaxDD مورد اشاره تأیید نشد؛ سیگنال OHLCV قبلی AliX ضعیف | صفر | کم | زیاد |
| Gaussian Channel | اسکریپت عمومی و قاعده قابل بازسازی | کارمزد/لغزش و نتایج مستقل نامعلوم؛ trend-following هم‌خانواده تست‌های قبلی | صفر | کم | زیاد از نظر فنی |
| FVG / Liquidity Sweep / Order Block | قواعد قابل تبدیل به رویداد | تعاریف subjective، تعداد معاملات کم و شواهد ثانویه ضعیف/منفی | صفر | بسیار کم | متوسط تا زیاد، ولی کیفیت سیگنال نامعلوم |
| Donchian + ATR trailing | ساده و testable | در AliX چند بار اقتصادی رد شده؛ تکرار ممنوع مگر فرضیه بنیادی تازه | صفر | بسیار کم بر اساس سابقه فعلی | زیاد از نظر فنی |
| Cross-asset internal lead-lag | فقط داده داخلی نوبیتکس، تنوع نسبی دارایی | M7 با NetPF و stability نامطلوب بسته شد؛ universe تاریخچه‌ای باید دوباره احراز شود | صفر | کم | زیاد |
| Internal triangular Spot arb | سه لگ داخل یک صرافی؛ از نظر قاعده با cross-exchange متفاوت | سه کارمزد، leg risk، precision، محدودیت عمق/سرعت، فرصت‌های سریع | صفر، اما مهندسی بالا | بسیار کم/ناشناخته | متوسط؛ فقط جفت‌های داخلی |
| On-chain flow filter | منبع داده متفاوت | PIT و attribution/coverage/license، اتصال ضعیف به microstructure نوبیتکس | احتمالاً صفر برای explorer عمومی؛ اعتبارسنجی بالا | کم/ناشناخته | متوسط |

---

## 7. پیش‌ثبت قفل‌شده RND-A

**شناسه:** `NOBITEX-RNDA-L2-MAKER-01`  
**وضعیت:** `PREREGISTERED_LOCKED_NOT_EXECUTED`  
**نامزد یگانه:** بازارسازی غیرفعال موجودی‌محور در BTCUSDT Spot نوبیتکس.  
**فایل ماشین‌خوان:** `config/research/nobitex_spot_l2_maker_01.json`.

### 7.1 فرضیه اصلی

یک سیاست تک‌سویه و متوالی (نه market making دوطرفه هم‌زمان) و long-only که برای خرید در بهترین bid و سپس خروج موجودی در بهترین ask از Limitهای غیرفعال استفاده می‌کند، ممکن است پس از هزینه maker، تأخیر و ریسک adverse execution، چرخه‌های flat-to-flat با امید ریاضی مثبت تولید کند؛ به شرطی که اسپرد نوبیتکس به‌اندازه کافی بزرگ و fillهای شبیه‌سازی‌شده محافظه‌کارانه باشند.

فرض صفر: پس از fee و friction stress، expectancy خالص چرخه‌ها مثبت نیست یا تعداد چرخه/پایداری fold کافی حاصل نمی‌شود.

### 7.2 Venue و داده

- تنها venue: `NOBITEX_SPOT`.
- تنها symbol: `BTCUSDT`.
- تنها داده مجاز: REST عمومی Nobitex + WebSocket عمومی orderbook و public trades همان symbol.
- بدون candles/orderbook/trades مرجع از صرافی دیگر؛ هیچ price comparison خارجی وارد ورودی نمی‌شود.
- حداقل پوشش prospective: 7 روز تقویمی و حداقل 72 ساعت مشاهده فعال پذیرفته‌شده، شامل روز و شب. این فقط کف سلامت داده است، نه تضمین کفایت آماری.
- طرح فعلی capture: 84 بلوک 110 دقیقه‌ای، هر دو ساعت یک بلوک، با فاصله برنامه‌ریزی‌شده 10 دقیقه؛ collector و workflow مربوطه باید جداگانه برای 84 segment اعتبارسنجی شوند و workflow M8.2 موجود که به 14 segment محدود است نباید کورکورانه reuse شود.
- هیچ gap، reconnect، publisher offset skip، stale snapshot یا partial bar ترمیم/forward-fill نمی‌شود. بازه‌ای که book/trades هم‌تراز یا معتبر نیست حذف/علامت‌گذاری می‌شود.
- trade-side semantics باید قبل از مدل fill از مستندات رسمی و fixtureهای بدون credential تأیید شود؛ در غیر این صورت `DATA_BLOCKED`.

### 7.3 سیاست ثابت

- Spot، long-only، بدون leverage، بدون short و بدون margin.
- سرمایه اولیه مفروض در backtest: USDT، بدون موجودی BTC اولیه.
- در حالت flat، یک Limit Buy غیرفعال در best bid قرار می‌گیرد، فقط اگر spread فعلی به حد از پیش تعریف‌شده هزینه برسد.
- بعد از هر partial/full fill، quote خرید باقی‌مانده لغو می‌شود و موجودی BTC به‌صورت یک Limit Sell غیرفعال در best ask برای flat شدن عرضه می‌شود؛ تا زمان flat شدن هیچ خرید جدید باز نمی‌شود.
- اندازه quote حداکثر 0.5% NAV و حداکثر 1% از عمق قابل مشاهده در سطح قیمت quote است. موجودی BTC حداکثر 5% NAV است. چرخه فقط زمانی کامل است که موجودی به flat tolerance برابر حداکثر یک گام مقدار قابل معامله طبق market options عمومی برسد؛ dust باقی‌مانده چرخه کامل محسوب نمی‌شود.
- عمر سفارش شبیه‌سازی‌شده: حداکثر 5 ثانیه؛ حداکثر عمر book قابل استفاده: 1 ثانیه؛ latency ورود و لغو هرکدام 250ms. زمان قابل fill فقط پس از رسیدن quote به زمان فعال‌شدن است.
- quote هرگز اجازه عبور از spread/اجرای taker ندارد. اگر در لحظه رسیدن marketable باشد، reject می‌شود، نه fill.
- هیچ قانون خروج بازار (market exit) یا توقف اختیاری بعد از دیدن نتیجه اضافه نمی‌شود. موجودی باز در انتهای نمونه با best bid منهای هزینه خروج محافظه‌کارانه mark-to-market می‌شود و چرخه تکمیل‌شده شمرده نمی‌شود.

### 7.4 شبیه‌سازی صف و fill

- جایگاه صف ما در زمان فعال‌شدن، پشت تمام حجم قابل مشاهده در همان سطح قیمت فرض می‌شود.
- برای عدم قطعیت تجمیع L2، مقدار صف جلو با ضریب 1.25 ضرب می‌شود.
- لغوهای مشاهده‌شده در دفتر سفارش، صف جلو را کاهش نمی‌دهند؛ فقط حجم معاملات aggressor در همان قیمت/قیمت بهتر و با جهت معتبر، می‌تواند صف جلو را مصرف کند.
- fillها partial هستند؛ fill کامل بر اساس یک print یا touch ساده فرض نمی‌شود.
- اگر سمت aggressor از payload رسمی قابل اثبات نباشد، fill در آن بازه صفر/نامعتبر می‌شود؛ هیچ side را از روی حرکت بعدی قیمت حدس نمی‌زنیم.
- در زمان quote/cancel latency، سفارش در بازار قرار نگرفته/لغو نشده تلقی می‌شود؛ هر رویداد رخ‌داده در همین فاصله بر اساس وضعیت زمانی دقیق مدل می‌شود.
- markoutهای 1s، 5s و 30s بعد از fill ثبت می‌شوند؛ اما فیلتر یا threshold پس از دیدن آن‌ها اضافه نخواهد شد.

### 7.5 هزینه و gate اسپرد

- فرض baseline منتشرشده maker: 10 bps در هر سمت، subject to official fee tier confirmation.
- سناریوهای friction استاندارد پروژه `50 bps` و `90 bps` به‌صورت **کل friction رفت‌وبرگشت** ثبت می‌شوند؛ این مقدار شامل fee baseline است و fee نباید دوباره به آن اضافه شود. فرمول هزینه مؤثر: `max(cost_scenario_bps, measured_maker_buy_fee_bps + measured_maker_sell_fee_bps)`. فرمول هزینه مؤثر: `max(cost_scenario_bps, actual_maker_buy_fee_bps + actual_maker_sell_fee_bps)`.
- برای تفکیک گزارش، اجزای پایه fee و reserve stress جداگانه نمایش داده می‌شوند؛ reserve برابر `max(0, effective_total_friction - measured_fee)` است. اگر نرخ واقعی maker بالاتر از فرض پایه باشد، هزینه مؤثر بالاتر جایگزین می‌شود و هیچ تخفیف فرضی اعمال نمی‌شود.
- حداقل spread برای هر سناریو برابر `cost_scenario + 10 bps` است: 60bps برای سناریوی 50 و 100bps برای سناریوی 90. این دو سطح سناریوی هزینه هستند، نه sweep یا انتخاب پس از مشاهده PnL.
- اسپرد کسب‌شده از اختلاف واقعی entry fill و exit fill محاسبه می‌شود؛ realized adverse selection در همین PnL واقعی اثر می‌گذارد و نباید دوباره به‌عنوان loss جداگانه دوباره‌شماری شود.

### 7.6 تقسیم داده و معیارها

- 20% اول داده معتبر chronological فقط برای بررسی صحت ساختار، تأخیر، distribution اسپرد و calibration اجرایی استفاده می‌شود؛ معامله‌ای در آن انجام نمی‌شود.
- 80% باقیمانده به چهار fold زمانی متوالی تقسیم می‌شود. Foldها shuffle نمی‌شوند؛ معامله از مرز fold/segment/gap عبور نمی‌کند.
- واحد معامله: چرخه کامل flat → BTC inventory → flat. Quote update، partial fill و cancel معامله جداگانه نیستند.
- معیارها: total net return، gross spread income، maker fees، stress reserve، `NetPF`، `MaxDD`، completed cycles، fill ratio، partial-fill ratio، maker/taker ratio، متوسط زمان موجودی، max inventory، markoutهای 1s/5s/30s، درصد snapshotهای واجد شرط اسپرد، تعداد quoteهای marketable-rejected، data uptime و تعداد gapها.
- در هر دو سناریوی Cost-50 و Cost-90 باید جداگانه محاسبه شود:
  - `NetPF >= 1.10`
  - حداقل 100 چرخه کامل OOS
  - `MaxDD <= 15%`
  - حداقل 3 از 4 fold پایدار؛ fold پایدار حداقل 20 چرخه، PnL خالص مثبت و fold NetPF > 1.0 دارد.
- اگر چرخه کافی، spread eligibility یا event integrity تأمین نشود: `INSUFFICIENT_SAMPLE / NO-GO`؛ نه threshold tuning، نه افزایش universe، نه بازتعریف چرخه‌ها.
- `GLOBAL_DSR=NOT_COMPUTABLE` به‌علت UNKNOWN بودن تعداد کل آزمون‌های تاریخی. بنابراین حتی PASS شدن معیارهای بالا به‌تنهایی مجوز Champion نیست؛ هرگونه promotion تا زمان audit کامل trial-count همچنان مسدود است.

### 7.7 معیار توقف/NO-GO

- کمتر از 72 ساعت داده فعال معتبر در 7 روز، gap/offset integrity نامعتبر، یا trade-side نامشخص: `DATA_BLOCKED`.
- درصد بسیار کم زمان واجد spread یا کمتر از 100 چرخه OOS: `INSUFFICIENT_SAMPLE / NO-GO`.
- نقض هر یک از NetPF، cycle count، MaxDD یا fold stability در یکی از سناریوهای هزینه: `ECONOMIC_NO_GO` برای همان خانواده و عدم sweep دوباره.
- هرگونه نیاز به داده/هزینه پولی، credential خصوصی، بازار دیگر یا تعامل با سفارش: stop فوری.

### 7.8 وضعیت فعلی

این commit فقط گزارش و پیش‌ثبت را ثبت می‌کند و validator آن را در GitHub Actions کنترل می‌کند. **capture جدید، backtest بازارسازی، paper order یا معامله واقعی هنوز انجام نشده است.** این کار عمدی است: اول قرارداد داده و سیاست قفل می‌شود؛ مرحله داده/مدل باید در workflow جداگانه و فقط با داده عمومی Nobitex اجرا شود.

---

## 8. نقشه اجرای بعدی در GitHub Actions

1. `Nobitex Spot R&D preregistration guard`: اعتبارسنجی schema، hash، venue، symbol، economics gates و invariants؛ تأیید آنلاین Tree SHA شاخه main.
2. `Nobitex public L2 capture`: workflow مستقل، public REST/WS فقط، 84 segment، manifest، offsets/gaps، SHA-256، بدون credential. باید قبل از فعال‌سازی از نظر runner limits و chain semantics آزمون ایستا شود.
3. `Nobitex L2 market-maker evaluation`: فقط artifact hash-pinned مرحله 2 را بخواند؛ trade-side contract و queue model را validate کند؛ fill simulator deterministic؛ چهار fold؛ دو cost stress؛ artifact شامل raw metrics و audit trail.
4. ثبت نتیجه و ADR بعد از تکمیل ارزیابی. CI سبز فقط تأیید کد/گزارش است، نه profitability.

تمام runnerها باید standard `ubuntu-latest` بمانند. استفاده از API خصوصی، `Nobitex-Key`، برداشت، سفارش یا credentials در هیچ‌یک از این workflowها مجاز نیست.

---

## 9. رفرنس‌ها و منابع

### Nobitex و ابزارهای اتصال

- [Nobitex official API docs: REST orderbook v3](https://apidocs.nobitex.ir/market_data/دریافت-دفتر-سفارشات-نسخه-۳)
- [Nobitex official API docs: OHLC](https://apidocs.nobitex.ir/market_data/دریافت-داده-های-ohlc)
- [Nobitex official WebSocket orderbook channel](https://apidocs.nobitex.ir/websocket/websocket-orderbook-channel)
- [Nobitex official WebSocket candle channel](https://apidocs.nobitex.ir/websocket/websocket-candle-channel)
- [Nobitex API key guide](https://apidocs.nobitex.ir/api_key/api-key-guide) (برای شناخت محدودیت‌ها؛ این R&D از API Key استفاده نمی‌کند.)
- [Nobitex official API docs repository](https://github.com/nobitex/docs-api)
- [heppycat/nobitex](https://github.com/heppycat/nobitex)
- [milad-azami/Nobitex](https://github.com/milad-azami/Nobitex)
- [avangardistic/Nobitex-Quant-System](https://github.com/avangardistic/Nobitex-Quant-System)
- [hrft/nobitex_trading](https://github.com/hrft/nobitex_trading)
- [mahdi7985-glitch/Nobitex-signal-bot](https://github.com/mahdi7985-glitch/Nobitex-signal-bot)
- [hadiazt/nobitex.js](https://github.com/hadiazt/nobitex.js)
- [CCXT supported exchanges list](https://github.com/ccxt/ccxt/wiki/Exchange-Markets)
- [Freqtrade exchange configuration](https://www.freqtrade.io/en/stable/exchanges/)

### اندیکاتورها و استراتژی‌های عمومی

- [Gaussian Channel Strategy, TradingView](https://www.tradingview.com/script/erJi1tWf-Gaussian-Channel-Strategy/)
- [CPIPS23 Sniper v3, TradingView](https://www.tradingview.com/script/oyZnEdXA-CPIPS23-Sniper-v3-BTC-ETH/)
- [DEV: MACD ReLoaded strategy](https://dev.to/moonthetrain/tradingview-macd-reloaded-strategy-best-settings-backtest-ggd)
- [DEV: Turtles / Donchian strategy review](https://dev.to/moonthetrain/tradingview-turtles-strategy-does-it-still-work-4hhf)
- [Crypto strategy backtest with walk-forward and costs](https://github.com/pooriag/crypto-strategy-backtest)
- [Tickfloor: FVG research](https://tickfloor.com/research/claims/fair-value-gap)
- [Tickfloor: liquidity sweep research](https://tickfloor.com/research/liquidity-sweep)
- [Tickfloor: TJR / ICT sweep + FVG research](https://tickfloor.com/research/claims/tjr-liquidity-sweep-fair-value-gap)
- [Event-driven crypto market making backtester](https://github.com/lucaspaulien/crypto-market-making) (methodology reference only; data venue is not Nobitex and it is not an AliX input)
- [The Market Maker's Dilemma, SSRN](https://ssrn.com/abstract=5074873) (market-maker fill vs adverse-selection conceptual reference; داده آن Binance Bitcoin perpetual است و فقط شاهد روش‌شناختی محسوب می‌شود)

### AliX internal references

- [ADR-069 R&D strategy pivot](../adr/ADR-069-rd-strategy-pivot.md)
- [ADR-075 M8 market/data eligibility](../adr/ADR-075-m8-microstructure-data-market-eligibility.md)
- [ADR-078 M8.3 microstructure economic backtest](../adr/ADR-078-m8-3-microstructure-economic-backtest.md)
- [Trial Registry](TRIAL_REGISTRY.md)

---

## 10. Final verdict

**No profitable route is currently proven.** The best justified next experiment is not another indicator sweep: it is one narrowly bounded, pre-registered test of passive BTCUSDT market making under conservative queue priority, latency, fee and inventory assumptions. Its prior chance of passing the project gates is low. The main reason to run it is that it tests a new mechanism rather than repainting a failed directional strategy.

Until the RND-A dataset and economic evaluation actually pass all frozen gates, AliX remains **NO-GO**. `Champion=null`, `order_permission=false`, `trading_authorization=NO-GO`, Holdout remains SEALED, Post-Hack remains unread, and main remains frozen.
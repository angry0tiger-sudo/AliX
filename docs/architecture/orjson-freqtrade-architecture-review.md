# بازبینی معماری وابستگی `orjson` در Freqtrade

## شناسنامه و محدوده بررسی

- **BASE_COMMIT:** `4629c7663ab00c28286af03f50e6fe277a702158`
- **BRANCH:** `research/orjson-architecture-spike`
- **Commitهای این شاخه:**
  - `63d88230303b489413a26a15d644419af8a204be` — افزودن PoC ایزوله و Workflow مستقل
  - `198aa169b0036f9e3642706acc42f4491df4109c` — ثبت کامل شواهد Audit و Metadata
  - `84908ccb43453aedb1365fb9dbb930900fb2e89a` — انتشار Noticeهای نسخه‌ها و Metadata
- **فایل‌های تغییرکرده در این شاخه:** فقط فایل‌های مستقل آزمایش و همین گزارش:
  - `.github/workflows/orjson-architecture-spike.yml`
  - `experiments/orjson-architecture-spike/pyproject.toml`
  - `experiments/orjson-architecture-spike/check_lock.py`
  - `experiments/orjson-architecture-spike/check_option_b.py`
  - `experiments/orjson-architecture-spike/summarize_audit.py`
  - `experiments/orjson-architecture-spike/verify_environment.py`
  - `docs/architecture/orjson-freqtrade-architecture-review.md`
- **فایل‌های محافظت‌شده:** `requirements.txt`، `requirements.lock`، کد اصلی برنامه، استراتژی‌ها، تنظیمات امنیتی، Workflowهای اصلی CI و تنظیمات M20/M21 تغییر نکرده‌اند. گام `scope-guard` در Workflow آزمایشی این موضوع و همچنین عدم تغییر SHA شاخه‌های محافظت‌شده را در هر اجرا بررسی می‌کند.
- **SHAهای محافظت‌شده (بدون تغییر):**
  - `main`: `411df535b75cd668e80423ea6c64f87b95e5b86b`
  - `research/m21-preflight-hardening`: `4629c7663ab00c28286af03f50e6fe277a702158`
  - `research/opencode-ci`: `a0c8251b04cf7d367e4215609e208ee1117f37e6`
- **وضعیت ایمنی (بدون تغییر):**

```text
Champion = null
order_permission = false
trading_authorization = NO-GO
private_api_calls = 0
real_order_attempts = 0
ALIX_DRY_RUN = true
ALIX_ALLOW_LIVE_TRADING = false
M20 = NO-GO
M21 = DESIGN REVIEW REQUIRED
WALK_FORWARD = NOT EXECUTED
PAPER_TRADING = NOT AUTHORIZED
LIVE_TRADING = NOT AUTHORIZED
```

هیچ داده بازار Nobitex دریافت یا تحلیل نشد، هیچ اتصال خصوصی یا عمومی به صرافی ایجاد نشد، هیچ سفارش یا عملیات معاملاتی اجرا نشد و هیچ Backtest یا Walk-Forward اقتصادی اجرا نشد. آزمایش‌ها فقط با داده مصنوعی در حافظه و در محیط ایزوله GitHub Actions انجام شدند.

---

## 1. وضعیت فعلی وابستگی‌ها

### Python و ابزارها

- Python هدف پروژه: **3.12** (سرآیند `requirements.txt`، `Dockerfile` با `python:3.12-slim`، `mypy.ini` و همه Jobهای CI با `setup-python` نسخه `3.12`).
- مدیریت وابستگی فعلی پروژه: `pip==25.2` و `pip-tools==7.5.0`.
- `requirements.txt` وابستگی‌های مستقیم را Pin می‌کند؛ `requirements.lock` قفل گذرای تولیدشده با `pip-compile` است.
- CI در Job `quality` با `pip-compile --constraint requirements.lock` قفل را بازتولید و با `diff` بررسی می‌کند.
- `Dockerfile` با `pip install --no-cache-dir -r requirements.lock` نصب می‌کند.
- Job `dependency-audit` دستور `pip-audit -r requirements.lock` را بدون Ignore، Suppress یا `continue-on-error` اجرا می‌کند.

### نسخه‌های فعلی

| مورد | نسخه / وضعیت |
|---|---|
| Python | `3.12` |
| Freqtrade | `2026.7` (در `requirements.txt` و `requirements.lock`) |
| CCXT | `4.5.89` (در `requirements.lock`؛ وابستگی گذرای Freqtrade) |
| orjson | `3.13.0` (در `requirements.lock`؛ وابستگی گذرای Freqtrade و CCXT) |
| Freqtrade-client | `2026.9` (در `requirements.lock`) |
| deepalpha-freqai | `1.1.4` (بدون وابستگی مستقیم به orjson در Metadata) |

آخرین نسخه‌های قابل دسترس که در GitHub Actions با `pip index versions` ثبت شدند:

```text
orjson=3.13.0
freqtrade=2026.11
ccxt=4.5.98
meteorjson=3.13.0
meteorjson-orjson=0.1.0
uv=0.14.0
```

### آخرین CI اصلی پروژه

اجرای CI اصلی روی Commit نهایی `448760ac2acf8fb6f05fb6cfe6f4562c62379318`:

- **Run:** [50602476988](https://github.com/angry0tiger-sudo/AliX/actions/runs/50602476988)
- `quality` (Job `156140337828`): **SUCCESS**
- `unit-tests-coverage` (Job `156140337578`): **SUCCESS** — Notice عمومی: `TOTAL 6635 534 92%` (معادل محاسبه‌شده: `91.95%`)
- `postgres-integration` (Job `156140337921`): **SUCCESS**
- `freqtrade-runtime-smoke` (Job `156140337777`): **SUCCESS**
- `dependency-audit` (Job `156140337824`): **FAILURE** — Annotation: `Dependency audit (no ignores) — Process completed with exit code 1.`

نتیجه CI اصلی: **چهار Job موفق و یک Job ناموفق**. Job `dependency-audit` به­علت چهار آسیب­پذیری ثبت­شده برای `orjson==3.13.0` شکست خورده است. نتیجه Workflow آزمایشی جایگزین نتیجه CI اصلی پروژه نمی­شود.

### خطای Dependency Audit

Audit پایه در Workflow آزمایشی با `pip-audit -r requirements.lock --format json` بازتولید شد و شکست خورد. خلاصه شواهد:

```text
orjson=3.13.0
vulnerability_count=4
PYSEC-2026-4403 / CVE-2026-111182 / GHSA-8w9h-qcf8-jg86
PYSEC-2026-4404 / CVE-2026-111186 / GHSA-gxwc-9pfr-x84p
PYSEC-2026-4405 / CVE-2026-111189 / GHSA-xx49-6mph-j9xm
PYSEC-2026-4406 / CVE-2026-120506 / GHSA-x24x-6cph-g679
```

جزئیات این چهار مورد از GitHub Advisory Database:

- `PYSEC-2026-4403`: Hash collision در `orjson.loads()` و جایگزینی کلید JSON؛ محدوده `2.0.10` تا `3.13.0` با `last_affected: 3.13.0`.
- `PYSEC-2026-4404`: Heap buffer overflow در `orjson.dumps()` هنگام سریال‌سازی رشته‌ها و اعداد؛ نسخه‌های `3.12.0` و `3.13.0`.
- `PYSEC-2026-4405`: Use-after-free در `orjson.loads()` هنگام decode کردن `memoryview` آزادشده؛ محدوده `3.5.0` تا `3.13.0`.
- `PYSEC-2026-4406`: Heap buffer overflow در `orjson.dumps()` هنگام بستن آرایه‌های تودرتو؛ محدوده `3.8.4–3.8.9` و `3.10.6–3.13.0`.

هیچ نسخه Fixشده‌ای در محدوده‌های Advisory ثبت نشده و آخرین نسخه قابل دسترس `orjson` همچنان `3.13.0` است.

---

## 2. وابستگی‌های مستقیم و غیرمستقیم

### گراف وابستگی

```text
requirements.txt
├── freqtrade==2026.7
│   ├── ccxt>=4.5.4  ──► ccxt==4.5.89 (requirements.lock)
│   │                     └── orjson>=3.11.9,<4  (CPython < 3.15) ──► orjson==3.13.0
│   └── orjson (unconditional, unpinned) ─────────────────────────► orjson==3.13.0
└── deepalpha-freqai==1.1.4 (no direct orjson dependency in metadata)
```

- `requirements.txt` هیچ Pin مستقیمی برای `orjson` ندارد.
- `requirements.lock:78` نسخه `orjson==3.13.0` را ثبت کرده است.
- `freqtrade==2026.7` در `pyproject.toml` وابستگی `"orjson"` را به‌صورت اجباری و بدون Marker اعلام می‌کند. فایل `requirements.txt` خود Freqtrade نسخه `orjson==3.11.9` را Pin کرده، اما Metadata نصب‌شده Resolver را به نسخه `3.13.0` می‌رساند.
- آخرین Release رسمی Freqtrade یعنی `2026.11` و شاخه `develop` نیز هنوز `"orjson"` را در `dependencies` دارند.
- Issue باز [freqtrade#13814](https://github.com/freqtrade/freqtrade/issues/13814) درخواست حذف `orjson` را مطرح کرده است؛ Maintainer در پاسخ اعلام کرده برنامه‌ای برای حذف آن ندارد و Issue همچنان Open است.
- `ccxt==4.5.89` در `pyproject.toml` وابستگی `orjson>=3.11.9,<4` را برای CPython `<3.15` و معماری‌های مشخص اعلام می‌کند.
- نسخه جدیدتر `ccxt==4.5.98` این وابستگی را به Extra اختیاری `orjson` منتقل کرده و در نبود آن به `json` استاندارد Fallback می‌کند؛ اما این تغییر به‌تنهایی وابستگی اجباری Freqtrade را حذف نمی‌کند.

### مصرف‌کنندگان واقعی `orjson`

کد خود پروژه AliX هیچ `import orjson` مستقیمی ندارد و از `json` استاندارد استفاده می‌کند. مصرف‌کنندگان واقعی در وابستگی‌های ثالث هستند:

**Freqtrade 2026.7:**

- `freqtrade/misc.py`: `orjson.dumps(data, default=str, option=orjson.OPT_SERIALIZE_NUMPY).decode("utf-8")`
- `freqtrade/rpc/api_server/webserver.py`: `orjson.dumps(content, option=orjson.OPT_SERIALIZE_NUMPY)` در `FTJSONResponse.render`
- `freqtrade/rpc/api_server/ws/serializer.py`: `orjson.dumps(data, default=_json_default)` در `HybridJSONWebSocketSerializer._serialize`
- `scripts/ws_client.py`: `orjson.dumps(message)` و `orjson.loads(...)` در ابزار WebSocket

**CCXT 4.5.89:**

- `python/ccxt/base/exchange.py`: ابتدا `import orjson as json_parser` را امتحان می‌کند؛ در صورت موفقیت `json_parser.dumps(data).decode("utf-8")` و `json_parser.loads` استفاده می‌شود. در صورت `ImportError` به `json` استاندارد Fallback می‌کند.
- `on_json_response = staticmethod(json_parser.loads)` مستقیماً به Parser انتخاب‌شده وابسته است.

---

## 3. مقایسه گزینه‌های A، B و C

### گزینه A — حفظ `orjson` فعلی

- آخرین نسخه قابل دسترس `orjson` همان `3.13.0` است و هر چهار Advisory شناخته‌شده آن را در محدوده آسیب‌پذیر قرار می‌دهند.
- هیچ نسخه امن جدیدتری وجود ندارد.
- نسخه‌های قدیمی‌تر یا در محدوده‌های دیگر Advisory هستند، یا نیازمندی `ccxt` (`orjson>=3.11.9,<4`) و سازگاری Python 3.12/Freqtrade را برآورده نمی‌کنند؛ بنابراین Downgrade راهکار امن و پشتیبانی‌شده‌ای نیست.
- ارتقای Freqtrade به `2026.11` و CCXT به `4.5.98` هم `orjson` را از Freqtrade حذف نمی‌کند.
- **نتیجه:** حذف یا رفع آسیب‌پذیری بدون تغییر upstream ممکن نیست؛ Audit باید قرمز بماند.

### گزینه B — استفاده از `meteorjson`

**وضعیت نگهداری و انتشار:**

- `meteorjson` یک Fork موقت از `orjson` توسط Trail of Bits است؛ Release اولیه `v3.13.0` در `2026-12-09` منتشر شده و Tag آن `bdfa9aea7d3fc5b83f776465f6f19f447631c641` است.
- README صریحاً اعلام می‌کند پنجره نگهداری شش‌ماهه است و در **2027-05-31** پایان می‌یابد.
- Classifier بسته `Development Status :: 3 - Alpha` است.
- ادعای سازگاری API با `orjson 3.13.0` و پشتیبانی CPython `3.10` تا `3.15` دارد.
- `CHANGELOG` برای نسخه `3.13.0` رفع مشکلاتی از جمله حفظ کلیدهای دارای Hash Collision در Deserialization و اصلاح رزرو Buffer خروجی هنگام سریال‌سازی آرایه‌های NumPy را ثبت کرده است. یک `SECURITY.md` نیز اضافه شده است.
- در GitHub Advisory Database برای `meteorjson` و `meteorjson-orjson` در زمان بررسی Advisory ثبت‌شده‌ای یافت نشد و Audit محیط نصب‌شده Option C نیز یافته‌ای گزارش نکرد؛ با این حال این موارد به‌تنهایی اثبات مستقل امنیت حافظه‌ای یا اثبات کامل رفع هر چهار آسیب‌پذیری نیستند.

**نام ماژول و Distribution:**

- نام Distribution اصلی `meteorjson` و نام Import آن `meteorjson` است.
- Extra `meteorjson[orjson]` بسته `meteorjson-orjson==0.1.0` را نصب می‌کند. نام Distribution آن `meteorjson-orjson` است، نه `orjson`.
- این بسته یک فایل Startup از نوع `.pth` و یک Finder در `sys.meta_path` نصب می‌کند تا `import orjson` را به `meteorjson` Alias کند. این کار نام ماژول Python را فراهم می‌کند، اما نیازمندی Distribution با نام `orjson` در Metadata بسته‌های Freqtrade و CCXT را برآورده نمی‌کند.

**سازگاری با Resolver:**

- آزمایش واقعی در GitHub Actions با `pip install --dry-run --report` روی `freqtrade==2026.7`، `ccxt==4.5.89` و `meteorjson[orjson]==3.13.0` نشان داد Resolver همچنان `orjson==3.13.0` را انتخاب و نصب می‌کند.
- بنابراین `meteorjson[orjson]` به‌تنهایی `orjson` آسیب‌پذیر را حذف نمی‌کند و Audit را سبز نمی‌کند.
- استفاده از `meteorjson` خالص بدون Extra باعث می‌شود `import orjson` در Freqtrade شکست بخورد؛ CCXT Fallback می‌کند اما Freqtrade کد خود را مستقیماً تغییر نداده است و تغییر کد Freqtrade مجاز نیست.

### گزینه C — آزمایش `uv` و `exclude-dependencies`

**تنظیمات PoC ایزوله:**

- پروژه مستقل در `experiments/orjson-architecture-spike/pyproject.toml`
- وابستگی‌های مستقیم آزمایش: `freqtrade==2026.7`، `ccxt==4.5.89`، `meteorjson==3.13.0`، `meteorjson-orjson==0.1.0`
- `[tool.uv] package = false` و `exclude-dependencies = ["orjson"]`
- ابزار `uv==0.14.0`
- هیچ تغییری در `requirements.txt`، `requirements.lock` یا Dockerfile اصلی انجام نشد.

**نتایج واقعی:**

1. **حذف از Lock:** `uv.lock` تولید شد، دو بار پشت سر هم تولید و با SHA-256 مقایسه شد و `uv lock --check` موفق بود. SHA-256 قفل: `6ffbe63cd6e6359c7e3b60195747935ba963c63d286cf00918b01147348a76c3`. در Lock هیچ Package با نام `orjson` وجود ندارد و نسخه‌های `freqtrade==2026.7`، `ccxt==4.5.89`، `meteorjson==3.13.0` و `meteorjson-orjson==0.1.0` ثبت شده‌اند.
2. **نصب ایزوله:** `uv sync --locked` محیط ایزوله با 85 بسته نصب کرد. بررسی Metadata نصب‌شده نشان داد Distribution با نام `orjson` نصب **نیست**.
3. **Import و API:** `import orjson` از طریق Shim به `meteorjson` رسید. Import و فراخوانی مسیرهای واقعی Freqtrade `2026.7` و CCXT `4.5.89` روی داده مصنوعی موفق بود:
   - `freqtrade.misc.dump_json_to_file` با NumPy و datetime
   - `HybridJSONWebSocketSerializer._serialize` با DataFrame و Callback پیش‌فرض
   - `FTJSONResponse.render` با NumPy و `OPT_SERIALIZE_NUMPY`
   - `ccxt.base.exchange.json_dumps`، `Exchange.json` و `Exchange.on_json_response`
   - `freqtrade --version`
4. **Audit محیط نصب‌شده:** `pip-audit --path <site-packages>` روی 85 بسته نصب‌شده **0 یافته** گزارش کرد.
5. **Audit فایل Exportشده با دستور استاندارد پروژه:** `pip-audit -r <exported-requirements>` با کد خروج 1 شکست خورد و `orjson=3.13.0` را با چهار آسیب‌پذیری گزارش کرد، با وجود اینکه فایل Export هیچ خط `orjson` نداشت. علت مشاهده‌شده این است که `pip-audit -r` به‌صورت پیش‌فرض وابستگی‌های Metadata را Resolve می‌کند و Freqtrade/CCXT نیازمندی `orjson` را دوباره وارد Resolver می‌کنند. عبور از این Audit بدون `--no-deps` یا Ignore/Suppress که ممنوع است ممکن نیست.
6. **انسجام Metadata وابستگی‌ها:** `uv pip check` با کد خروج 1 شکست خورد:

```text
Checked 85 packages
Found 2 incompatibilities
The package `freqtrade` requires `orjson`, but it's not installed
The package `ccxt` requires `orjson>=3.11.9,<4 ; ...`, but it's not installed
```

7. **سازگاری کامل Runtime:** فقط Import و APIهای مصنوعی بالا بررسی شدند. اجرای کامل API Server، WebSocket واقعی، FreqAI، Backtest یا اتصال به صرافی انجام نشد و مجاز نیست؛ بنابراین سازگاری کامل Runtime **INSUFFICIENT EVIDENCE** است.

---

## 4. شواهد سازگاری یا ناسازگاری

### شواهد سازگاری فنی Option C

- Lock بازتولیدپذیر و بدون Distribution `orjson`.
- Environment نصب‌شده بدون Distribution `orjson`.
- Import واقعی `freqtrade==2026.7` و `ccxt==4.5.89` موفق.
- فراخوانی APIهای واقعی مصرف‌کننده `orjson` در Freqtrade و CCXT روی داده مصنوعی موفق.
- `freqtrade --version` در محیط ایزوله موفق.
- `pip-audit --path` محیط نصب‌شده بدون یافته.

### شواهد ناسازگاری یا نقض شرایط

- `uv pip check` صریحاً دو ناسازگاری Metadata گزارش می‌کند: Freqtrade و CCXT همچنان `orjson` را به‌عنوان Distribution لازم اعلام می‌کنند و نصب نشده است.
- `pip-audit -r` روی فایل Exportشده با دستور استاندارد پروژه شکست می‌خورد و `orjson==3.13.0` آسیب‌پذیر را دوباره گزارش می‌کند؛ عبور از آن فقط با `--no-deps` یا Ignore ممکن است که ممنوع است.
- `exclude-dependencies` یک Override سراسری در Resolver است که نیازمندی اعلام‌شده توسط Freqtrade و CCXT را نادیده می‌گیرد؛ هرچند در `pyproject.toml` و Lock صریح است، نیازمندی واقعی بسته‌ها را برآورده نمی‌کند و از نظر معماری «کار کردن دور نیازمندی» محسوب می‌شود.
- `meteorjson` یک Fork موقت با پنجره نگهداری محدود و وضعیت Alpha است و Shim آن از Startup Hook از نوع `.pth` و `sys.meta_path` استفاده می‌کند که سطح حمله و پیچیدگی زنجیره تأمین را افزایش می‌دهد.
- هیچ اثبات مستقل امنیتی برای رفع کامل آسیب‌پذیری‌های حافظه‌ای `meteorjson` ارائه نشده است؛ Audit سبز محیط نصب‌شده به‌تنهایی برای اثبات امنیت کافی نیست.

### مقایسه کوتاه با `json` استاندارد و `jiter`

- `json` استاندارد در CCXT مسیر Fallback دارد، اما Freqtrade از `orjson.dumps` با `OPT_SERIALIZE_NUMPY` و `default` استفاده می‌کند و جایگزینی مستقیم `json` بدون تغییر کد Freqtrade یا Shim سازگار نیست.
- `jiter` یک Parser سریع JSON است و جایگزین کامل APIهای `dumps`، `loads`، `OPT_SERIALIZE_NUMPY` و `default` به‌شکل Drop-in برای `orjson` نیست و نیازمندی Distribution با نام `orjson` را نیز برآورده نمی‌کند.

---

## 5. نتایج واقعی GitHub Actions

### Workflow آزمایشی مستقل

- **Run نهایی شواهد کامل:** [50602477003](https://github.com/angry0tiger-sudo/AliX/actions/runs/50602477003) (روی Commit `448760ac2acf8fb6f05fb6cfe6f4562c62379318`)
- Workflow فقط روی شاخه `research/orjson-architecture-spike` فعال است و `research-walk-forward.yml` را اجرا نمی‌کند.

| Job | شناسه | نتیجه | شواهد کلیدی |
|---|---|---|---|
| `scope-guard` | `156140337864` | SUCCESS | عدم تغییر فایل‌های ممنوع، عدم تغییر `requirements.txt`/`requirements.lock`، عدم تغییر SHA شاخه‌های محافظت‌شده |
| `baseline-evidence` | `156140392489` | SUCCESS | `orjson=3.13.0` با 4 آسیب‌پذیری؛ نسخه‌های قابل دسترس `orjson=3.13.0`, `freqtrade=2026.11`, `ccxt=4.5.98` |
| `option-b-pip-resolver` | `156140392546` | SUCCESS | Resolver پیپ همچنان `orjson==3.13.0` را با `freqtrade==2026.7` و `ccxt==4.5.89` انتخاب کرد |
| `option-c-uv-poc` | `156140392543` | FAILURE (Fail-Closed) | Lock بدون `orjson`، محیط بدون Distribution `orjson`، Import/API موفق، Audit محیط نصب‌شده بدون یافته؛ اما `pip-audit -r` و `uv pip check` شکست خوردند |

Noticeهای کلیدی Job گزینه C:

```text
orjson_in_lock=False
orjson_distribution_installed=False
orjson_module=meteorjson
freqtrade=2026.7
ccxt=4.5.89
imports_and_apis_ok=True
uv_pip_check_exit=1
exported requirements pip-audit exit=1
exported requirements audit: dependency_count=85 findings=1 orjson=3.13.0
installed environment audit: dependency_count=85 findings=0
uv.lock sha256=6ffbe63cd6e6359c7e3b60195747935ba963c63d286cf00918b01147348a76c3 deterministic=true
```

خلاصه صریح نتایج Workflow آزمایشی: **سه Job موفق و Job `option-c-uv-poc` ناموفق (Fail-Closed)**. گزینه C از نظر Import و APIهای آزمایش­شده موفق بوده است (`imports_and_apis_ok=True`)،اما `uv pip check` دو ناسازگاری Metadata را گزارش کرده است (Freqtrade و CCXT هر دو نیازمندی `orjson` را دارند در حالی که نصب نیست). `pip-audit -r` روی requirements export­شده همچنان چهار آسیب­پذیری `orjson==3.13.0` را گزارش کرده است. Audit محیط نصب­شده صفر یافته داشته (`findings=0`)،اما این نتیجه جایگزین Audit استاندارد وابستگی­ها نمی­شود و نباید به­عنوان اثبات امنیت تلقی گردد. تصمیم نهایی هر سه گزینه A، B و C همچنان **NO-GO** است.

Artifactهای قابل بررسی در Run آزمایشی:

- `orjson-spike-baseline-evidence`
- `orjson-spike-option-b-evidence`
- `orjson-spike-option-c-evidence` (شامل `uv.lock`، خروجی `pip-audit`، `uv pip list/freeze`، `uv tree`، `environment-verification.json`، `uv-pip-check.txt` و سایر فایل‌های شواهد)

### CI اصلی پروژه روی Commit نهایی `448760ac2acf8fb6f05fb6cfe6f4562c62379318`

- **Run:** [50602476988](https://github.com/angry0tiger-sudo/AliX/actions/runs/50602476988)
- **چهار Job موفق و یک Job ناموفق:** `quality` (`156140337828`)، `unit-tests-coverage` (`156140337578`)، `postgres-integration` (`156140337921`) و `freqtrade-runtime-smoke` (`156140337777`) موفق؛ `dependency-audit` (`156140337824`) ناموفق.
- Job `dependency-audit` به­علت چهار آسیب­پذیری `orjson==3.13.0` شکست خورده است.
- همین وضعیت روی Push شاخه آزمایشی نیز برقرار است؛ این Workflow جایگزین CI اصلی نیست.

---

## 6. وضعیت امنیتی راهکارها

| گزینه | وضعیت امنیتی | ارزیابی |
|---|---|---|
| A — حفظ `orjson==3.13.0` | چهار آسیب‌پذیری شناخته‌شده و بدون نسخه Fix؛ Audit قرمز | **FAIL / NO-GO** |
| B — `meteorjson` بدون Exclusion | Resolver همچنان `orjson==3.13.0` آسیب‌پذیر را نصب می‌کند؛ Shim `.pth` و Fork موقت | **FAIL / NO-GO** |
| C — `uv` + `exclude-dependencies` + `meteorjson-orjson` | Distribution آسیب‌پذیر نصب نمی‌شود و Audit محیط نصب‌شده پاک است، اما Metadata وابستگی‌ها ناسازگار است، `pip-audit -r` استاندارد شکست می‌خورد، و راهکار به Override سراسری و Fork موقت متکی است | **FAIL / NO-GO برای Production** |

هیچ‌یک از گزینه‌ها بدون Ignore، Suppress، `--no-deps`، دست‌کاری Metadata یا تغییر غیرمجاز کد Freqtrade یک مسیر امن و قابل‌دفاع برای Production فراهم نمی‌کند. سبز بودن Audit محیط نصب‌شده در Option C به‌تنهایی اثبات امنیت نیست، زیرا Audit استاندارد فایل Requirements شکست می‌خورد و Metadata بسته‌ها ناسازگار است.

---

## 7. ریسک‌های فنی و عملیاتی

### گزینه A

- ریسک بحرانی حافظه‌ای و امنیتی در `loads` و `dumps` (Heap Overflow، Use-after-free و Hash Collision).
- ریسک ادامه‌دار بودن Audit قرمز و توقف Gateهای انتشار.
- هیچ مسیر رفع بدون تغییر Upstream وجود ندارد.

### گزینه B

- Resolver با `pip` همچنان `orjson` آسیب‌پذیر را نصب می‌کند؛ Audit سبز نمی‌شود.
- در صورت نصب هم‌زمان `orjson` و `meteorjson-orjson`، Shim با `sys.meta_path` می‌تواند Import را به `meteorjson` هدایت کند در حالی که Distribution آسیب‌پذیر همچنان در محیط حاضر است؛ این وضعیت گیج‌کننده و از نظر زنجیره تأمین نامطلوب است.
- تغییر کد Freqtrade برای استفاده از `meteorjson` ممنوع است و کد اصلی پروژه نیز نباید برای این کار تغییر کند.
- Fork موقت با پشتیبانی محدود تا `2027-05-31` و وضعیت Alpha.

### گزینه C

- ناسازگاری Metadata: `uv pip check` دو نیازمندی برآورده‌نشده گزارش می‌کند.
- ناسازگاری با Audit رسمی پروژه: `pip-audit -r` بدون `--no-deps` شکست می‌خورد؛ استفاده از `--no-deps` ممنوع است.
- `exclude-dependencies` نیازمندی‌های Freqtrade/CCXT را نادیده می‌گیرد و از نظر حاکمیت وابستگی نیازمند تصمیم معماری و ریسک‌پذیری صریح است؛ در شرایط فعلی «پنهان‌کردن/دور زدن نیازمندی» تلقی می‌شود.
- `.pth` Startup Hook در هر اجرای Python کد اجرا می‌کند و Finder سراسری به `sys.meta_path` اضافه می‌کند.
- جایگزینی `pip-tools` با `uv` نیازمند تغییر Lock Format، Dockerfile، CI، Pre-commit، مستندات و فرآیند Audit است؛ این تغییرات در این مرحله مجاز نیستند و مهاجرت کامل اثبات نشده است.
- سازگاری کامل Runtime (API Server، WebSocket واقعی، FreqAI، Backtest) اثبات نشده و **INSUFFICIENT EVIDENCE** است.

---

## 8. تأثیر هر گزینه بر پایداری پروژه

- **A:** بدون تغییر ابزارها و Lock، اما آسیب‌پذیری امنیتی باقی می‌ماند و Gate امنیتی پروژه دائماً قرمز است؛ پایدار از نظر عملیاتی اما غیرقابل قبول از نظر امنیتی.
- **B:** تغییر Lock و افزودن Shim و Fork موقت، بدون حل واقعی Audit و با ایجاد ابهام در Import و زنجیره تأمین؛ پایداری کمتر از وضعیت فعلی.
- **C:** از نظر فنی در محیط ایزوله کار می‌کند اما نیازمند تغییر بنیادی ابزار مدیریت وابستگی و Lock و ناسازگار با Audit استاندارد فعلی است؛ ریسک عملیاتی و نگهداری بالا و برای Production ناپایدار.

---

## 9. میزان تغییرات لازم برای پیاده‌سازی

| گزینه | تغییرات لازم | ارزیابی |
|---|---|---|
| A | هیچ تغییری؛ ادامه وضعیت فعلی | تغییر صفر اما امنیت رفع نمی‌شود |
| B | نیاز به Exclusion یا تغییر Metadata/کد Freqtrade برای حذف واقعی `orjson` | متوسط تا زیاد؛ بخشی از آن ممنوع است |
| C | جایگزینی `pip-tools` با `uv`، تغییر Lock Format، Dockerfile، CI، Pre-commit و مسیر Audit؛ افزودن `meteorjson` و Shim | زیاد؛ خارج از محدوده این مرحله و بدون اثبات کامل |

---

## 10. پیشنهاد معماری مستدل

1. **هیچ‌یک از گزینه‌های A، B یا C در وضعیت فعلی برای Production تأیید نمی‌شود.**
2. `requirements.txt`، `requirements.lock` و CI اصلی تغییر نکنند و Gate `dependency-audit` فعال و قرمز باقی بماند؛ هیچ Ignore، Suppress یا `continue-on-error` اضافه نشود.
3. Option C فقط به‌عنوان شواهد پژوهشی ایزوله در همین شاخه نگه داشته شود و به‌عنوان Migration وارد شاخه‌های اصلی یا Dockerfile نشود.
4. مسیر پیشنهادی برای آینده: انتظار برای حذف واقعی `orjson` از Freqtrade در Upstream (یا پشتیبانی رسمی Upstream از `meteorjson`) و سپس ارزیابی مجدد با `pip-tools` و `pip-audit -r requirements.lock` بدون هیچ Override یا Ignore.
5. در صورت تصمیم Owner به بررسی بیشتر Option C، پیش‌شرط‌های لازم عبارت‌اند از: پذیرش صریح ریسک `exclude-dependencies`، بازبینی مستقل امنیتی `meteorjson`، حل سازگاری `pip-audit -r` بدون `--no-deps`، و آزمون کامل Runtime در محدوده مجاز. تا آن زمان وضعیت **NO-GO / BLOCKED** است.

---

## 11. تصمیم نهایی GO یا NO-GO برای هر گزینه

- **Option A (حفظ `orjson` فعلی): NO-GO** — هیچ نسخه امن و سازگاری وجود ندارد و Audit قرمز است.
- **Option B (`meteorjson` بدون Exclusion): NO-GO** — Resolver همچنان `orjson` آسیب‌پذیر را نصب می‌کند و نیازمندی Distribution برآورده نمی‌شود.
- **Option C (`uv` + `exclude-dependencies` + `meteorjson-orjson`): NO-GO برای استقرار Production** — محیط نصب‌شده از Distribution آسیب‌پذیر پاک است و Import/APIهای مصنوعی کار می‌کنند، اما `uv pip check` ناسازگاری Metadata را گزارش می‌کند، `pip-audit -r` استاندارد بدون `--no-deps` شکست می‌خورد، و راهکار به Override سراسری و Fork موقت متکی است. ادامه بررسی فقط به‌صورت ایزوله و پژوهشی مجاز است، نه Migration.

**جمع‌بندی نهایی:** `NO-GO` برای هر سه گزینه به‌عنوان راهکار Production؛ `DEPENDENCY_AUDIT = BLOCKED` و `SECURITY_GATE = FAIL` باقی می‌ماند. هیچ تغییر وابستگی اصلی یا شاخه محافظت‌شده‌ای انجام نشد.

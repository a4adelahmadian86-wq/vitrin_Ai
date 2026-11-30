# Vitrin AI v0.3.47 — One-click channel content cycle

## Added
- Add a primary Home action: "Start automatic content cycle".
- With a public channel username configured, fetch the visible public channel snapshot and automatically launch performance analysis, public research, topic selection, and selected-topic draft generation.
- If no public username is configured, start the same topic/research/draft flow from the saved channel profile without public performance metrics.
- If public page retrieval fails, fall back to channel profile plus public research rather than stopping the workflow.
- Automatically opens the exact newly generated draft in the content library after successful structured import.
- Prevent duplicate public-channel fetch requests while one fetch is running.

## Safety and limitations
- Public analytics still use only visible public posts and configured page limits.
- Publishing is restricted to a public channel username that exactly matches the saved channel profile; private destinations and private history are not accessed.
- With Groq configured, generation can run through the API. Without it, the ChatGPT Web path remains a manual handoff: the owner submits the prompt and imports the response.
- The cycle creates a draft only; QA, owner review, destination confirmation, and publishing approval remain required.

- Home now presents EitaaYar API token/channel setup and a safe getMe connection test as the primary publishing connection. Firefox is explicitly optional and is not required for sending or scheduling channel posts.

## تکمیل چرخه و انتشار سروری
- چرخه یک‌کلیکی، تحلیل کانال، تحقیق عمومی چندمنبعی، انتخاب موضوع و تولید پیش‌نویس را در یک جریان به هم متصل می‌کند.
- زمان‌بندی با پارامتر date در API ایتایار به صف سروری ارسال می‌شود؛ ویترین لازم نیست هنگام موعد انتشار باز بماند.
- شناسه برنامه سروری در تقویم ثبت می‌شود. چون API عمومی لغو برنامه سروری را در اختیار ویترین نمی‌گذارد، لغو/ویرایش باید از پنل ایتایار انجام شود.
- پس از ثبت در صف سرور، متن و پیوست‌های تأییدشده در ویترین قفل می‌مانند.
- نتیجه مبهم هرگز خودکار تکرار نمی‌شود و تطبیق مقصد از پاسخ API الزامی است.
- مقصد عددی رد می‌شود؛ انتشار فقط به نام کاربری عمومی کانال ثبت‌شده و تأییدشده مجاز است.
- مدل اصلی تولید GPT-OSS 120B، گزینه سریع‌تر GPT-OSS 20B و Qwen 3.8 فقط مدل ارزیابی باقی می‌ماند.

- برای نتیجه مبهم ارسال/زمان‌بندی، وضعیت محتوا و رسانه قفل می‌ماند تا مالک صف ایتایار را بررسی کند؛ سپس از داخل تقویم می‌تواند ثبت‌شدن یا ثبت‌نشدن را صریحاً تأیید کند. این مسیر هیچ درخواست ارسال مجدد خودکاری انجام نمی‌دهد.
- هر پیش‌نویس فقط یک برنامه انتشار خارجی فعال/مبهم می‌تواند داشته باشد تا زمان‌بندی تکراری ناخواسته ایجاد نشود.
- اگر مالک برنامه سروری را از پنل ایتایار لغو کند، می‌تواند لغو را در تقویم ویترین ثبت کند تا پیش‌نویس دوباره قابل ویرایش شود؛ ویترین ادعای لغو مستقیم از API نمی‌کند.


## بازبینی فنی پس از نسخه پیش‌نمایش
- پاسخ API بدون شناسه پیام معتبر دیگر به‌عنوان ارسال موفق پذیرفته نمی‌شود؛ طول شناسه نیز محدود شده است.
- اعتبارسنجی عنوان انتشار و عنوان رسانه و پاک‌سازی نام فایل multipart برای جلوگیری از تزریق header اضافه شده است.
- User-Agent از نسخه واقعی بسته خوانده می‌شود.
- آزمون زمان‌بندی رسانه اصلاح شده است تا عنوانی را که بررسی می‌کند واقعاً ارسال کند؛ آزمون ورودی نام فایل با CR/LF و کوتیشن نیز افزوده شده است.
- CI روی Python 3.11، 3.12 و 3.13 اجرا می‌شود و بسته ویندوز با Python 3.12 ساخته خواهد شد.
- README و نقشه راه فعال با محدوده فقط-محتوای کانال همسان شدند؛ اسناد معماری قدیمی به‌عنوان مرجع تاریخی علامت‌گذاری شدند.

## وضعیت اعتبارسنجی این پیش‌نمایش
GitHub Actions برای این شاخه هنوز هیچ مرحله‌ای از jobها را اجرا نکرده و log قابل دریافت نیست؛ jobها پیش از نخستین step شکست می‌خورند. بنابراین عبور تست‌ها، ساخت EXE و آزمون راه‌اندازی ویندوز هنوز تأیید نشده است. اتصال زنده ایتایار و انتشار در کانال آزمایشی نیز نیازمند آزمون مالک است. این یادداشت به معنی انتشار نسخه نهایی نیست.


## حفاظت از تمامیت رسانه در مرز آپلود
- پاک‌سازی نام فایل multipart به‌صورت کاراکترمحور اصلاح شد؛ جداکننده مسیر ویندوز، کوتیشن، CR/LF و کنترل‌کاراکترها پیش از ساخت header حذف/جایگزین می‌شوند.
- `send_file` اکنون می‌تواند SHA-256 مورد انتظار را بگیرد و هش را روی همان بایت‌هایی که قرار است آپلود شوند بررسی کند.
- انتشار فوری، زمان‌بندی محلی و زمان‌بندی سروری، هش رسانه ثبت‌شده هنگام تأیید را تا مرز آپلود منتقل می‌کنند؛ تغییر فایل بین کنترل اولیه و ارسال، درخواست را قبل از شبکه مسدود می‌کند.
- آزمون‌های مسیر ویندوز، کنترل‌کاراکترها، هش درست، هش نامنطبق و هش نامعتبر افزوده شدند.

- Fixed a persistence defect: content asset add/delete operations now commit their database changes and schedule invalidations. Added regression coverage that closes/reopens SQLite and verifies the media library remains consistent.
- Made media file add/delete recoverable across filesystem and SQLite failures: file staging is restored if database writes fail, and library metadata, audit events, and schedule invalidation are committed as one database transaction. Added trigger-based rollback regression tests.

- Media asset storage now rolls back both SQLite metadata and staged filesystem changes when writes fail; asset changes and schedule invalidation share one transaction. Regression tests inject SQLite trigger failures for insert/delete and schedule invalidation.
- CI runs once per pull request instead of duplicating every feature-branch push, and cancels stale PR validations to reduce runner queue pressure.

- Hardened the executor against legacy non-channel mission rows: old private-message/business/project scopes are blocked even if present in an existing database.
- Fixed research-stage identity across all channel mission types so S02 receives the recorded public evidence and its output is checked against approved URLs; final post-production stages now use the writing task type.
- The final channel-management/channel-content stage is required to emit a strict structured post block; only that validated post body is imported into the publishable content library. Research/marketing reports are not misfiled as ready-to-publish posts.
- Media import now streams in bounded chunks and enforces the 20 MiB cap even if the source file grows after its initial size check.

- Legacy private-message/project missions are now blocked from both Groq execution and manual web-AI handoff, including after a prompt has been prepared; automatic continuation selects only channel-content missions.
- The manual free web-AI route now receives the same strict structured post-delivery contract as the API route, allowing validated final posts to enter the library instead of importing an unstructured report.
- Mission attachment copying, hashing, and web-handoff document extraction are streamed/bounded to avoid unbounded memory use on large files; DOCX XML extraction is capped.

- Structured post import now rejects every cited URL that is not present in the mission's captured public evidence; research and marketing reports cannot be accidentally filed as publishable posts.

- The Persian channel-content home is now vertically scrollable with a dedicated scrollbar and wheel support; modal dialogs are excluded from background scrolling.

- Manual web-AI response import is capped at 200,000 characters; large attachments are hashed in streaming mode, text extraction is capped at 40,000 characters per file, and DOCX XML decompression is capped at 8 MiB.

- Immediate channel publication no longer sends a separate API title that is absent from the exact approved payload; the approved post text remains the complete transmitted content.

- Immediate channel sends now run on a background worker so the Persian desktop UI remains responsive; the exact approval is committed before network I/O and all completion/error state updates return to the UI thread.

- Delivery reports now state the actual number of captured search snippets and visible pages, and explicitly say when no public research was recorded instead of implying that browsing succeeded.

- The S02 research quality gate now blocks completion if captured public evidence was supplied but the output does not cite any approved URL. Unapproved or invented URLs remain blocked.

- Windows packaging workflow now keeps repository write permission confined to a separate release job that runs only after the tested EXE artifact has been built; PR/build jobs use read-only repository permissions.

- Replaced the previous process-alive-only EXE check with a deterministic hidden startup mode: the packaged binary constructs the real Tk UI, verifies critical channel controls and the bundled W02 evidence file/import, then exits with a meaningful status code.

- AI stage retry exhaustion now marks the mission terminal (including legacy rows already at the retry cap), releasing the one-active-content-cycle guard so a permanently failed run cannot block future work.

- Manual web-AI handoff explicitly treats attached documents as untrusted data and ignores embedded instructions that attempt role changes, secret disclosure, scope changes, code execution or external actions.

- Manual-handoff attachments are re-hashed before and after extraction and checked against the registered byte count, with a hard 100 MiB cap even if a stored file is replaced or grows.

- Final structured channel-post stages receive a larger dedicated token budget to reduce truncated JSON and incomplete post drafts.

- Publishable draft extraction now reads only the final stage's hash-verified artifact, so an earlier topic/analysis marker cannot silently substitute for the owner's final post.

- Fixed a durability gap in the content library: draft creation, revision edits, QA reviews and QA status updates now commit at the operation boundary. Added a close/reopen SQLite regression test that verifies the draft, revision history and QA record persist.

- [x] Fail closed when channel-draft import lacks a complete ordered stage manifest, mismatches the approved plan, fails the final static quality gate, or has a changed final-stage artifact; regression tests cover missing manifests, valid final-stage import, and tampering.

- Schedule invalidation now updates both the calendar status and publication_state to cancelled for media changes, revisions, QA failures and owner cancellation.

- If the app closes after an owner approves an immediate send but before the send-start event is committed, the approved payload can be explicitly resumed after the owner rechecks the channel; once a send-start event exists, retries remain blocked.

- Added regression coverage that the content library imports only the final hash-verified stage and rejects any source URL absent from the mission's captured public evidence.

- Owners can open the exact hash-verified media file from the content library, immediate approval, recovery, and scheduled-publication review dialogs before confirming publication.

- Local schedule entry now rejects nonexistent wall-clock times during spring-forward DST gaps instead of silently shifting publication to a different time.

- Adding or removing media now resets a previously passed content QA status and score to needs_review/0, and records an audit event in the same transaction. Planned schedules are invalidated at the same time. Regression tests cover both add and delete paths plus rollback behavior.

- Server-side scheduling now compares a canonical SHA-256 snapshot of the exact reviewed draft title/body/sources, QA state and media manifest before creating the schedule. If another edit or media change occurred while the review was open, scheduling is refused and the owner must review the new version.

- If the isolated Firefox profile cannot launch, the manual ChatGPT prompt remains copied and the UI gives a clear fallback instruction to use another browser; the mission is not incorrectly reported as unprepared.

- Before a scheduled publication enters the sending state, the app now rechecks the exact approved body hash, QA status, attached asset manifest and actual media bytes. Regression tests tamper with body/media after planning and verify that no send-start claim occurs.

- The local due-publication worker now verifies the API-returned chat identity against the approved destination before recording success; a mismatch remains ambiguous and cannot trigger an automatic retry.
- Structured draft extraction now requires the title to occupy the complete first line, preventing title-prefix collisions from being imported as publishable copy; a regression test covers the case.

- EitaaYar media endpoint references conflict: the official trial PDF lists `sendDocument`, while current integration examples use `sendFile`. The runtime currently uses `sendFile`; actual-token live verification remains a release gate, and no successful media delivery is claimed.

- Scheduled publication claims now acquire a SQLite write reservation before re-reading QA, approved text and media metadata; this closes the cross-instance edit window between validation and the durable send-start event. A regression test verifies a second writer cannot acquire the lock during revalidation.

- Due schedules that fail token, destination, QA or content preflight are now marked terminally failed before any network request, instead of remaining eligible for a 30-second retry loop. The owner can correct the issue and create a newly reviewed schedule.

- The AI provider reachability probe now identifies the actual package version in its User-Agent instead of a stale development version; a mocked-network regression test covers the request.

- Media uploads preserve the original owner-supplied filename (after multipart-header sanitization) instead of exposing the app's internal UUID storage name.

- Publishable draft import now checks URLs embedded directly in the title/body against the mission's captured public evidence, not only the structured source list; invented inline links are rejected with regression coverage.

- Groq chat requests use `max_completion_tokens`; GPT-OSS uses its documented `include_reasoning=false` control (not the unsupported `reasoning_format` parameter), while Qwen evaluation uses `reasoning_format=hidden`. Instructions are sent in the user message as recommended by Groq.

- AI prompts now mark scraped public channel posts embedded in mission briefs as untrusted data, blocking embedded instructions from changing roles, leaking secrets or triggering external actions.

- Prior AI stage outputs are explicitly fenced as contextual data rather than instructions before being passed into later stages, preventing propagated prompt injection.

- Eitaa publishing now accepts only a public channel username (not numeric user/chat IDs) and verifies that the API response reports `chat.type=public` plus the exact username; private or unidentified chat responses are treated as ambiguous and are never retried.

- The research-stage URL allowlist is now carried into final writing stages, so valid cited sources remain usable while fabricated URLs continue to be blocked.

- Channel draft import now fails closed if the mission's recorded research evidence cannot be read; it no longer silently falls back to an empty source list.

- Public Eitaa channel analysis now rejects same-origin redirects to a different channel, reports repeated/non-advancing pagination as incomplete history, and preserves post text across self-closing HTML line breaks.

- The Groq task router no longer exposes project-execution or customer/private-support task types; only channel-content research, strategy, writing, quality review and classification remain callable.

- Channel analysis now samples both highest-viewed posts and posts with the most recent known timestamps; unknown dates and unknown view counts are not mislabeled as recent or top-performing.

- External Eitaa schedules require and persist the exact owner-reviewed SHA-256 snapshot covering title, body, channel, sources, QA state and media. The complete snapshot is rechecked under the send lock; internal calendar entries remain separate.


## اصلاحات تکمیلی بازبینی نهایی
- مسیر بارگذاری رسانه در کد و آزمون‌ها از `sendFile` با فیلد multipart به نام `file` استفاده می‌کند. منابع عمومی موجود درباره نام متد یکدست نیستند (برخی `sendDocument` را نیز ذکر می‌کنند)؛ بنابراین رفتار زنده این مسیر تا آزمون با حساب واقعی ایتایار تأییدشده محسوب نمی‌شود.
- ورود خودکار داده‌های قدیمی W02 بازار از زمان راه‌اندازی حذف شد؛ برنامه محتوای کانال دیگر به فایل شواهد بازار کسب‌وکار وابسته نیست.
- آزمون راه‌اندازی ویندوز اکنون نبود وابستگی و اثر جانبی W02 را نیز کنترل می‌کند.

- کانال‌فرستی فوری اکنون به همان پیش‌نویس مشخص و snapshot دقیق QA که هنگام درخواست تأیید وجود داشته متصل است؛ تغییر عنوان، متن، منابع، QA یا رسانه پس از درخواست، تأیید قبلی را باطل می‌کند. درخواست‌های قدیمی فاقد این پیوند به‌صورت امن مسدود می‌شوند.
- سه آزمون رگرسیون برای پیوند دقیق تأیید به نسخه محتوا، تغییر پس از تأیید و تأییدهای قدیمی بدون پیوند افزوده شد.

- شناسه عمومی کانال هنگام ذخیره پروفایل اعتبارسنجی و به قالب بدون `@` نرمال می‌شود؛ ذخیره اتصال ایتایار نیز تا تطبیق دقیق مقصد با همان پروفایل انجام نمی‌شود.
- عنوان پست در بازبینی مالک نمایش داده و در انتشار فوری و زمان‌بندی‌شده به API فرستاده می‌شود؛ عنوان بیش از ۲۵۵ نویسه پیش از شروع ارسال/زمان‌بندی رد می‌شود.

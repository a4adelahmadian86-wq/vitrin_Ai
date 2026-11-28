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
- A private channel can be a publishing destination through EitaaYar, but private history is not read by this workflow.
- With Groq configured, generation can run through the API. Without it, the ChatGPT Web path remains a manual handoff: the owner submits the prompt and imports the response.
- The cycle creates a draft only; QA, owner review, destination confirmation, and publishing approval remain required.

- Home now presents EitaaYar API token/channel setup and a safe getMe connection test as the primary publishing connection. Firefox is explicitly optional and is not required for sending or scheduling channel posts.

## تکمیل چرخه و انتشار سروری
- چرخه یک‌کلیکی، تحلیل کانال، تحقیق عمومی چندمنبعی، انتخاب موضوع و تولید پیش‌نویس را در یک جریان به هم متصل می‌کند.
- زمان‌بندی با پارامتر date در API ایتایار به صف سروری ارسال می‌شود؛ ویترین لازم نیست هنگام موعد انتشار باز بماند.
- شناسه برنامه سروری در تقویم ثبت می‌شود. چون API عمومی لغو برنامه سروری را در اختیار ویترین نمی‌گذارد، لغو/ویرایش باید از پنل ایتایار انجام شود.
- پس از ثبت در صف سرور، متن و پیوست‌های تأییدشده در ویترین قفل می‌مانند.
- نتیجه مبهم هرگز خودکار تکرار نمی‌شود و تطبیق مقصد از پاسخ API الزامی است.
- شناسه عددی مقصد ایتایار نیز پشتیبانی می‌شود.
- مدل اصلی تولید GPT-OSS 120B، گزینه سریع‌تر GPT-OSS 20B و Qwen 3.8 فقط مدل ارزیابی باقی می‌ماند.

- برای نتیجه مبهم ارسال/زمان‌بندی، وضعیت محتوا و رسانه قفل می‌ماند تا مالک صف ایتایار را بررسی کند؛ سپس از داخل تقویم می‌تواند ثبت‌شدن یا ثبت‌نشدن را صریحاً تأیید کند. این مسیر هیچ درخواست ارسال مجدد خودکاری انجام نمی‌دهد.
- هر پیش‌نویس فقط یک برنامه انتشار خارجی فعال/مبهم می‌تواند داشته باشد تا زمان‌بندی تکراری ناخواسته ایجاد نشود.
- اگر مالک برنامه سروری را از پنل ایتایار لغو کند، می‌تواند لغو را در تقویم ویترین ثبت کند تا پیش‌نویس دوباره قابل ویرایش شود؛ ویترین ادعای لغو مستقیم از API نمی‌کند.

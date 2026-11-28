# Vitrin AI v0.3.46 — Selected topic to ready-to-review draft

## Added
- Channel performance analysis now asks the AI to select the strongest next-topic hypothesis from the prioritized topic plan.
- The AI produces a structured JSON block containing selected topic, post title, full body, CTA, hashtags, and source URLs.
- Vitrin validates the block and imports only the selected post body into the content library; the full analysis report remains in the mission artifact.
- Source URLs are accepted into the draft only when they match URLs actually collected for that mission.
- CTA and missing hashtags are appended to the draft body within the 4,000-character post limit.
- Both Groq and manual ChatGPT Web delivery paths use the same integrity-checked import routine.

## Safety and limits
- Invalid/missing structured output does not create a misleading draft; the mission artifact remains available for review.
- AI-selected source URLs must be HTTPS and must match collected public research URLs; invented links are not attached as verified sources.
- The resulting content draft starts in QA draft state. It is not automatically approved or published.
- Owner review, QA, exact destination approval, and EitaaYar publication controls remain mandatory.

## تکمیل‌های ایمنی و اتصال
- شناسه‌های عددی پنل ایتایار نیز در کنار username پشتیبانی می‌شوند.
- پاسخ API باید مقصد دقیق تأییدشده را با username یا شناسه عددی بازگشتی تطبیق دهد؛ در غیر این صورت نتیجه مبهم اعلام و ارسال مجدد مسدود می‌شود.
- زمان‌بندی سروری ایتایار با timestamp یونیکس برای متن و فایل پشتیبانی می‌شود؛ محتوای ثبت‌شده در صف سرور تا تعیین نتیجه قابل ویرایش نیست.
- مدل تولیدی به GPT-OSS 120B/20B محدود است؛ Qwen 3.8 صرفاً برای ارزیابی مصنوعی کیفیت فارسی است.

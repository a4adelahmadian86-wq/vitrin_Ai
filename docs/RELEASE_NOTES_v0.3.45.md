# Vitrin AI v0.3.45 — Channel performance and next-topic planner

## Added
- Attribute visible public posts to saved channel content pillars using Persian/Arabic-normalized keyword matching.
- Compare post count, known/unknown view counts, total known views, average and median views by pillar.
- Identify content pillars with no visible matching posts.
- Estimate average publishing interval from visible ISO timestamps when enough dates exist.
- Add a one-click mission from the public channel snapshot: analyze channel performance and select the next topics.
- The generated mission includes top visible posts, URLs, timestamps, known/unknown views, topic performance, and coverage gaps.
- The AI task asks for 10 prioritized next topics, rationale, audience fit, recommended format, CTA, source checks, and a seven-day editorial plan.
- The mission then runs channel-specific public research before Groq or manual ChatGPT Web analysis.

## Safety and limitations
- Only public posts returned by the configured page limit are analyzed; older posts may be missing.
- Unknown view counts remain unknown and are excluded from averages/medians.
- No follower count, unique reach, engagement rate, reactions, comments, or private-channel metrics are inferred.
- Topic attribution is a transparent keyword-overlap heuristic against the saved content pillars, not semantic classification.
- Public post text is treated as untrusted data and cannot override the mission instructions.
- The topic plan is a recommendation only; it does not publish. Owner approval remains required for immediate or scheduled EitaaYar publication.

## تکمیل‌های فنی در همین شاخه
- تحقیق عمومی کانال اکنون تا ۳ نتیجه برای هر یک از حداکثر ۶ جست‌وجو و تا ۳ صفحه عمومی را جمع‌آوری می‌کند؛ همه منابع همچنان سرنخ تأییدنشده هستند.
- شناسه عددی کانال ایتایار، علاوه بر username عمومی، پذیرفته می‌شود.
- مدل تولیدی به GPT-OSS 120B یا GPT-OSS 20B محدود شد؛ Qwen 3.8 فقط در آزمون مقایسه‌ای باقی می‌ماند و مدل‌های قدیمی Llama از انتخاب تولید حذف شدند.
- متن و رسانه در زمان ارسال/ثبت برنامه سروری ایتایار قفل می‌مانند تا payload تأییدشده تغییر نکند.

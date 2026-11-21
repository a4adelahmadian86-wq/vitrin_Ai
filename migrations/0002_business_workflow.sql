CREATE TABLE IF NOT EXISTS business_stages (
  stage_id TEXT PRIMARY KEY,
  stage_order INTEGER NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  depends_on_json TEXT NOT NULL DEFAULT '[]',
  acceptance_gate TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'not_started' CHECK(status IN ('not_started','ready','running','blocked','needs_owner_decision','qa_pending','completed','failed','superseded')),
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_business_stages_order ON business_stages(stage_order);
INSERT OR IGNORE INTO business_stages(stage_id,stage_order,title,description,depends_on_json,acceptance_gate,status,updated_at) VALUES
('S01',1,'خط مبنا و محدوده','تثبيت الهدف والقيود والحقایق ومرزهای کسب‌وکار','[]','ثبت دامنه، فرضیات و موارد نامعلوم','ready',datetime('now')),
('S02',2,'تحقیق بازار','گردآوری شواهد تاریخ‌دار از بازار ایران، رقبا و نشانه‌های پرداخت','["S01"]','ثبت منابع، تاریخ و محدودیت شواهد','not_started',datetime('now')),
('S03',3,'انتخاب بخش مشتری','مقایسه بخش‌های مشتری با معیارهای یکسان','["S02"]','رتبه‌بندی مبتنی بر شواهد','not_started',datetime('now')),
('S04',4,'اعتبارسنجی تقاضا','بررسی نیاز واقعی، فوریت، تکرار و تمایل به پرداخت','["S02","S03"]','شواهد کافی یا بازگشت به تحقیق','not_started',datetime('now')),
('S05',5,'پیشنهاد ارزش','تعریف پیشنهاد روشن و قابل اثبات','["S04"]','همه ادعاها قابل اثبات باشند','not_started',datetime('now')),
('S06',6,'طراحی خدمت یا محصول','تعریف دامنه، ورودی، خروجی، استثنا، هزینه و معیار پذیرش','["S05"]','مشخصات کامل و قابل آزمون','not_started',datetime('now')),
('S07',7,'آزمون توان هوش مصنوعی','آزمون هر قابلیت در حالت عادی، ناقص و مرزی','["S06"]','بدون خطای بحرانی و با QA کافی','not_started',datetime('now')),
('S08',8,'هویت برند','تعیین جایگاه، لحن، هویت و کاراکتر','["S01","S05"]','راهنمای برند منسجم','not_started',datetime('now')),
('S09',9,'نظام محتوا','پژوهش، برنامه‌ریزی، تولید و QA محتوا','["S08"]','محتوای منبع‌دار و آماده صف انتشار','not_started',datetime('now')),
('S10',10,'جذب مخاطب و سرنخ','ساخت قیف قابل سنجش و بدون اسپم','["S05","S09"]','تعریف شاخص و ثبت سرنخ مجاز','not_started',datetime('now')),
('S11',11,'ارزیابی سفارش','تطبیق درخواست واقعی با توان و دامنه آزموده','["S06","S07"]','عدم‌قطعیت حیاتی یا خارج از توان مسدود شود','not_started',datetime('now')),
('S12',12,'قیمت و پیشنهاد','محاسبه هزینه و آماده‌سازی پیشنهاد','["S11"]','مبنای هزینه و دامنه روشن باشد','not_started',datetime('now')),
('S13',13,'اجرای پروژه','اجرای فقط روش‌های اعتبارسنجی‌شده و ثبت خروجی','["S12"]','اجرای در محدوده سفارش و توان آزموده','not_started',datetime('now')),
('S14',14,'کنترل کیفیت و تحویل','بررسی معیارها، نقص‌ها و بسته تحویل','["S13"]','نقص بحرانی بسته شود؛ پیام تحویل جداگانه تأیید شود','not_started',datetime('now')),
('S15',15,'تحلیل و بهبود','اندازه‌گیری رشد، فروش، هزینه و کیفیت','["S10","S14"]','تصمیم اصلاحی مبتنی بر داده واقعی','not_started',datetime('now'));

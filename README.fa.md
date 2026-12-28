<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
    <img src="assets/banner-light.svg" width="540" alt="Papilio Storage">
  </picture>
  <h1>Papilio Storage</h1>
  <p dir="rtl">ذخیرهٔ فایل روی دیسک، در حافظه و در مقصدهای راه دور از جمله S3 و SFTP</p>

[English](README.md) · [برنامهٔ آزمون](tests/README.md) · [MIT](LICENSE)

</div>

## وضعیت توسعه

این مخزن خصوصی فعلاً ساختار اولیهٔ بسته را برای پایتون ۳.۱۱ و بالاتر دارد.
رابط برنامه‌نویسی هنوز در مرحلهٔ طراحی است.

[پیاده‌سازی فعلی](https://github.com/PapilioAPI/papilio-files/tree/main/src/papilio_files/storage)

## نصب محلی

این دستورها را در محیط مجازی و از ریشهٔ مخزن اجرا کنید.

```sh
python -m pip install .
python -c "import papilio_storage"
```

در صورت موفقیت، دستور دوم بدون نمایش پیام پایان می‌یابد.

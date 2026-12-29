<div align="center" dir="rtl">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
    <img src="assets/banner-light.svg" width="540" alt="Papilio Storage">
  </picture>
  <h1>Papilio Storage</h1>
  <p dir="ltr">
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/CHANGELOG.md"><img alt="Repository version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-2458B8"></a>
    <a href="https://pypi.org/project/papilio-storage/"><img alt="PyPI" src="https://img.shields.io/pypi/v/papilio-storage?color=2458B8"></a>
    <a href="https://t.me/papilio_framework"><img alt="Papilio Telegram channel" src="https://img.shields.io/badge/Telegram-Papilio-26A5E4?logo=telegram&amp;logoColor=white"></a>
    <a href="https://pypi.org/project/papilio-storage/"><img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&amp;logoColor=white"></a>
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-7C3AED"></a>
  </p>
  <p>
    <a href="https://github.com/PapilioAPI/papilio-storage/tree/main/docs">مستندات</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/releases">انتشارها</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/CHANGELOG.md">تغییرات</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/CONTRIBUTING.md">مشارکت</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/issues">گزارش مشکل</a> ·
    <a href="https://github.com/PapilioAPI/papilio-storage/blob/main/README.md">English</a>
  </p>
</div>

<div dir="rtl">

ذخیره و بازیابی همگام و ناهمگام در حافظه، دیسک، S3، SFTP و فضای دور با امکان استفاده از چند مقصد.

هر مقصد را جداگانه تنظیم کنید. برای آزمایش از حافظه و برای ذخیرهٔ پایدار از دیسک یا کلاینت راه دور استفاده کنید.

## نصب

<div dir="ltr">

```sh
python -m pip install papilio-storage
```

</div>

## نمونهٔ استفاده

دو قطعه بنویسید و سپس پنج بایت از موقعیت شش بخوانید. خروجی world است.

<div dir="ltr">

```python
from papilio_storage.memory import MemoryStorage

store = MemoryStorage()
store.write("notes/hello", [b"hello ", b"world"])
with store.open("notes/hello", offset=6, length=5) as chunks:
    assert b"".join(chunks) == b"world"
```

</div>

## امکانات اختیاری

`remote`, `sftp`, `sftp-aio`, `local`, `local-aio`, `s3`, `s3-aio`, `watch`, `dishka`, `all`

<div dir="ltr">

```sh
python -m pip install "papilio-storage[remote]"
```

</div>

## راهنماهای کاربردی

- [Storage](https://github.com/PapilioAPI/papilio-storage/blob/main/docs/storage.md)

## بسته‌های مرتبط

[`papilio-files`](https://github.com/PapilioAPI/papilio-files) · [همهٔ بسته‌های Papilio](https://github.com/PapilioAPI/papilio/blob/main/README.fa.md#ابزارهای-اکوسیستم)

## مجوز

کد این پروژه با [مجوز MIT](https://github.com/PapilioAPI/papilio-storage/blob/main/LICENSE) منتشر می‌شود.

---

[معماری](https://github.com/PapilioAPI/papilio-storage/blob/main/ARCHITECTURE.md) · [مشارکت](https://github.com/PapilioAPI/papilio-storage/blob/main/CONTRIBUTING.md) · [امنیت](https://github.com/PapilioAPI/papilio-storage/blob/main/SECURITY.md)

</div>

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
    <img src="assets/banner-light.svg" width="540" alt="Papilio Storage">
  </picture>
  <h1>Papilio Storage</h1>
</div>

[English](README.md) · [راهنما](docs/README.md) · [معماری](ARCHITECTURE.md) · [مشارکت](CONTRIBUTING.md) · [امنیت](SECURITY.md) · [MIT](LICENSE)

ذخیره و بازیابی همگام و ناهمگام در حافظه، دیسک، S3، SFTP و فضای دور با امکان استفاده از چند مقصد.

هر مقصد را جداگانه تنظیم کنید. برای آزمایش از حافظه و برای ذخیرهٔ پایدار از دیسک یا کلاینت راه دور استفاده کنید.

## نصب از سورس

نسخهٔ توسعه • پایتون >=3.11. در محیط مجازی و از ریشهٔ مخزن اجرا کنید.

```sh
python -m pip install "papilio-files @ git+https://github.com/PapilioAPI/papilio-files.git@main" .
```

وابستگی‌های خانواده از شاخهٔ اصلی دریافت می‌شوند. برای نصب تکرارپذیر، شناسهٔ کامیت را جایگزین `main` کنید.

## نمونه

```python
from papilio_storage.memory import MemoryStorage

store = MemoryStorage()
store.write("note", [b"hello"])
assert store.exists("note")
```

## امکانات اختیاری

`remote`, `sftp`, `sftp-aio`, `local`, `local-aio`, `s3`, `s3-aio`, `watch`, `dishka`, `all`

نمونهٔ نصب

```sh
python -m pip install "papilio-files @ git+https://github.com/PapilioAPI/papilio-files.git@main" ".[remote]"
```

[راهنمای استفاده و تنظیمات](docs/README.md) · [GitHub Issues](https://github.com/PapilioAPI/papilio-storage/issues)

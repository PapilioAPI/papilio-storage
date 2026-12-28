# Local streaming benchmark

Install the local-aio extra. Run `python benchmarks/stream.py --mib 1024` from an installed environment on Linux.
It writes generated 256 KiB zero blocks once to a temporary directory, including
SHA-256 and content detection. Peak RSS covers the process. Results include OS
page caching and exclude fsync, network transfer, S3 and encryption.
Use a fresh process for each size. Ensure the temporary filesystem has enough space.

Run `python benchmarks/quality.py` with the image extra to measure encode
time and output bytes at three quality levels on the same generated pixels.
Each output is reopened and decoded. Compare results within each codec.

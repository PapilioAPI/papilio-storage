#!/usr/bin/env bash
set -euo pipefail
# The official MinIO release is available on GitHub independently of Docker Hub.
image=$(docker build --platform linux/amd64 -q - <<'DOCKERFILE'
FROM scratch
ADD --chmod=755 --checksum=sha256:7c5bd8512c6e966455b1d198209358b2d191c77a83ab377c4073281065fb855f https://github.com/minio/minio/releases/download/RELEASE.2025-09-07T16-13-09Z/minio.linux-amd64.RELEASE.2025-09-07T16-13-09Z /minio
ENTRYPOINT ["/minio"]
DOCKERFILE
)
server=$(docker run --rm -d -p 127.0.0.1::9000 "$image" server /data)
trap 'docker stop "$server" >/dev/null' EXIT
export PAPILIO_TEST_S3_URL="http://$(docker port "$server" 9000/tcp)"
for attempt in {1..60}; do
  if curl -fs "$PAPILIO_TEST_S3_URL/minio/health/ready"; then
    python -I -m pytest --import-mode=importlib "$@"
    exit 0
  fi
  sleep 0.5
done
docker logs "$server"
exit 1

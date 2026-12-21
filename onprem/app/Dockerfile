# Image for both on-prem services (sensor simulator and S3 exporter).
FROM python:3.13-slim

# IAM Roles Anywhere credential helper: exchanges the client certificate for
# temporary AWS credentials. Pinned version, checksum verified, per CPU type.
# The CPU type is read inside the build, so it is right on Apple Silicon and Intel alike.
ARG SIGNING_HELPER_VERSION=1.8.6
RUN set -eux; \
    apt-get update; apt-get install -y --no-install-recommends curl ca-certificates; \
    case "$(uname -m)" in \
      x86_64)        arch=X86_64;  sha=3553fdc515e5682541a9ebdd37031ec7f461169aa13ccbb6fbd5b7259644113d ;; \
      aarch64|arm64) arch=Aarch64; sha=b8a1800a9f483674a376170e1eabc0796a4ad3b7ac048670de9346975e9925dc ;; \
      *) echo "unsupported architecture $(uname -m)"; exit 1 ;; \
    esac; \
    curl -fsSL -o /usr/local/bin/aws_signing_helper \
      "https://rolesanywhere.amazonaws.com/releases/${SIGNING_HELPER_VERSION}/${arch}/Linux/Amzn2023/aws_signing_helper"; \
    echo "${sha}  /usr/local/bin/aws_signing_helper" | sha256sum -c -; \
    chmod +x /usr/local/bin/aws_signing_helper; \
    apt-get purge -y curl; apt-get autoremove -y; rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./

CMD ["python", "-u", "simulator.py"]

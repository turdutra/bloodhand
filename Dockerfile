# docker build -t bloodhand .        (tests: docker build --target test .)
# Same conventions as Venna: pinned Blood toolchain, generic CPU build, uid 568.
FROM debian:trixie-slim AS build
ARG BLOOD_VERSION=0.0.24
ARG BLOOD_SHA256=e17a873659d8efbc8b772a50fdfda5d4caa34918f03d69b7bbc519028aceda94
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates clang curl git lld \
 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/blood.tar.gz \
      "https://github.com/anomalyco/blood/releases/download/v${BLOOD_VERSION}/blood-${BLOOD_VERSION}-linux-x86_64.tar.gz" \
 && echo "${BLOOD_SHA256}  /tmp/blood.tar.gz" | sha256sum -c - \
 && mkdir /opt/blood && tar -xzf /tmp/blood.tar.gz -C /opt/blood && rm /tmp/blood.tar.gz
ENV PATH=/opt/blood:$PATH
WORKDIR /src
COPY . .
RUN blood pkg fetch
# BLOOD_CPU=generic: without it the program needs a CPU with AVX2.
RUN BLOOD_CPU=generic blood build app.main -o /bloodhand

FROM build AS test
RUN apt-get update && apt-get install -y --no-install-recommends python3
RUN blood check && blood test && python3 tests/e2e.py /bloodhand

FROM debian:trixie-slim AS app
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/* \
 && groupadd --system --gid 568 apps \
 && useradd --system --uid 568 --gid 568 --no-create-home apps
COPY --from=build /bloodhand /usr/local/bin/bloodhand
ENV PORT=8080
# Give freed memory back. Without these, every login leaves about 19 MB in the process for good.
ENV MALLOC_ARENA_MAX=2 MALLOC_MMAP_THRESHOLD_=131072
USER 568:568
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s CMD ["bloodhand", "--health"]
ENTRYPOINT ["bloodhand"]

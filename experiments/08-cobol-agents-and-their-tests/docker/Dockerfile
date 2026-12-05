# V9 toolchain: GnuCOBOL 3.2 (Debian trixie), a JDK and Python 3. No network is needed after the build.
FROM debian:trixie-slim
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends gnucobol3 default-jdk-headless python3 coreutils >/dev/null \
 && rm -rf /var/lib/apt/lists/*
ENV COB_LS_FIXED=TRUE
WORKDIR /work

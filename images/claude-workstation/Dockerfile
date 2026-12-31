# Always-on Claude Code workstation, driven through Remote Control. Deployed by
# apps/claude-workstation/, built by .github/workflows/claude-workstation.yml.
#
# /home/claude is a PersistentVolume at runtime and hides whatever the image puts there, so
# every tool is installed under /usr/local or /opt.
#
# This image is public. Nothing secret goes in it: logins are done once, inside the pod.
#
# resolute-20261123
FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd

SHELL ["/bin/bash", "-euo", "pipefail", "-c"]
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      bash-completion build-essential ca-certificates cmake curl dnsutils fd-find file git \
      iproute2 iputils-ping jq less locales man-db meson netcat-openbsd ninja-build \
      openssh-client pkg-config procps python3 python3-dev python3-pip python3-venv ripgrep \
      rsync shellcheck socat sudo tini tmux tree unzip vim xz-utils zip zsh \
 && rm -rf /var/lib/apt/lists/*

COPY fetch.sh /usr/local/bin/fetch

# --- Infrastructure CLIs. Versions follow what they talk to:
#   kubectl = the cluster, argocd and kubeseal = the running servers, terraform = CI.
RUN cd /tmp \
 && fetch https://dl.k8s.io/release/v1.37.1/bin/linux/amd64/kubectl \
      65691ff77eb6fa44c908b77a1082c9f092c3b9733b5cefabec0d1104890e21a8 kubectl \
 && fetch https://github.com/argoproj/argo-cd/releases/download/v3.6.1/argocd-linux-amd64 \
      46d2fc941071f0a0c36326a67a431d34b1479e1a24737f7b367abc93968beadc argocd \
 && fetch https://get.helm.sh/helm-v4.3.3-linux-amd64.tar.gz \
      6cdf79e68da335e67f615c89c9ff090ff4733dbfef5ee8fd5f93ffbdd7460656 helm.tgz \
 && fetch https://github.com/bitnami-labs/sealed-secrets/releases/download/v0.41.2/kubeseal-0.41.2-linux-amd64.tar.gz \
      666b5db6788ad1dedb56e2d97064e1cc3779aa77bbd6f4b56b62beeb1941ed79 kubeseal.tgz \
 && fetch https://releases.hashicorp.com/terraform/1.15.8/terraform_1.15.8_linux_amd64.zip \
      d25ce7b6902013ad905db3d2eab0be4cd905887fe88b81a6171b8d5503c31f3d terraform.zip \
 && fetch https://github.com/cli/cli/releases/download/v2.107.0/gh_2.107.0_linux_amd64.tar.gz \
      3ff57ee1d323cf8ccb836f8fa4e59b9490aec0ebf596478e90f2ddd796bbb270 gh.tgz \
 && fetch https://github.com/grafana/gcx/releases/download/v1.10.0/gcx_1.10.0_linux_amd64.tar.gz \
      6d2732e6577a12b24bddb4509365dd67039a2a767e5c5e50eb4e915e4ad193da gcx.tgz \
 && tar xzf helm.tgz --strip-components=1 linux-amd64/helm \
 && tar xzf kubeseal.tgz kubeseal \
 && tar xzf gh.tgz --strip-components=2 gh_2.107.0_linux_amd64/bin/gh \
 && tar xzf gcx.tgz gcx \
 && unzip -q terraform.zip terraform \
 && install -m 0755 kubectl argocd helm kubeseal gh gcx terraform /usr/local/bin/ \
 && rm -rf /tmp/*

# AWS publishes no checksum for this zip (only a signature), so the hash was taken from the
# download when it was pinned.
RUN cd /tmp \
 && fetch https://awscli.amazonaws.com/awscli-exe-linux-x86_64-2.44.0.zip \
      69a1b056e16e7900df1995097187c658e3ecc4230f69592933537e4e027baade aws.zip \
 && unzip -q aws.zip && ./aws/install && rm -rf /tmp/*

# --- adb and fastboot. Google publishes only a sha1 (in repository2-3.xml), so the sha256 was
# taken from a download that matched it.
RUN cd /tmp \
 && fetch https://dl.google.com/android/repository/platform-tools_r37.0.3-linux.zip \
      214548146cadb2ca3508143d8a1d4be4c59de5bb837253e3ede89ed74cf450d1 platform-tools.zip \
 && unzip -q platform-tools.zip platform-tools/adb platform-tools/fastboot \
 && install -m 0755 platform-tools/adb platform-tools/fastboot /usr/local/bin/ \
 && rm -rf /tmp/*

# --- Node and uv.
RUN cd /tmp \
 && fetch https://nodejs.org/dist/v26.15.0/node-v26.15.0-linux-x64.tar.xz \
      8cca2e7a67e8e7d21ba7929638b18c5ad1c77a3229c1105b687dd1522b7c3fc6 node.txz \
 && fetch https://github.com/astral-sh/uv/releases/download/0.13.15/uv-x86_64-unknown-linux-gnu.tar.gz \
      0bfe1e1319fcf977189b2cae1e39de6525f9412714a580b5c6d209d03e7dceab uv.tgz \
 && tar xJf node.txz -C /usr/local --strip-components=1 --no-same-owner --exclude='*.md' --exclude='*/LICENSE' \
 && tar xzf uv.tgz -C /usr/local/bin --strip-components=1 --no-same-owner \
 && rm -rf /tmp/*

# --- Go and Rust.
RUN cd /tmp \
 && fetch https://go.dev/dl/go1.27.5.linux-amd64.tar.gz \
      174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91 go.tgz \
 && tar xzf go.tgz -C /usr/local --no-same-owner \
 && rm -rf /tmp/*
RUN cd /tmp \
 && fetch https://static.rust-lang.org/dist/rust-1.100.1-x86_64-unknown-linux-gnu.tar.xz \
      cf0d1dc00dbccc0bc63ec0bdb3da8bafe3e969cb3fbfa36dc5e6205467a50fea rust.txz \
 && tar xJf rust.txz \
 && ./rust-1.100.1-x86_64-unknown-linux-gnu/install.sh --prefix=/usr/local --without=rust-docs \
 && rm -rf /tmp/*

# --- Java 25 LTS, Maven, and the Kafka and JMeter CLIs.
RUN cd /tmp && mkdir -p /opt/java /opt/maven /opt/kafka /opt/jmeter \
 && fetch https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jdk_x64_linux_hotspot_25.0.5.1_2.tar.gz \
      760f91b22c3efc9bd1b64ff950598231be82928cc807e30691a0e7a2995a62c0 jdk.tgz \
 && fetch https://archive.apache.org/dist/maven/maven-3/3.10.3/binaries/apache-maven-3.10.3-bin.tar.gz \
      7d3df2acfb4fd2a6e0e2bd19509e336484cc7c205e6c26bdba4cf5656a6513ee64d97e8de0350eb484b8e905c9b4b0058b9a14086293fed788599b593a3c16ff maven.tgz \
 && fetch https://archive.apache.org/dist/kafka/4.3.2/kafka_2.13-4.3.2.tgz \
      c2063485f90312bba795052df3e49b8eea337adf97f1111b946c60771c7a2f088055d2ccc7221d72fe30bd6a3f7a58348f14e14240eaddfe60446ea1c033618b kafka.tgz \
 && fetch https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-5.6.3.tgz \
      5978a1a35edb5a7d428e270564ff49d2b1b257a65e17a759d259a9283fc17093e522fe46f474a043864aea6910683486340706d745fcdf3db1505fd71e689083 jmeter.tgz \
 && for t in java:jdk maven:maven kafka:kafka jmeter:jmeter; do \
      tar xzf "${t#*:}.tgz" -C "/opt/${t%%:*}" --strip-components=1 --no-same-owner; \
    done \
 && rm -rf /tmp/*

# --- Headless Chromium through Playwright, with the system libraries it needs.
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
RUN npm install -g playwright@1.66.0 \
 && playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/* /root/.npm /tmp/*

# --- Claude Code. Updates come from this file, not from the auto-updater, so what runs is
# what is in git.
RUN fetch https://downloads.claude.ai/claude-code-releases/2.1.346/linux-x64/claude \
      b76dfbed1b73751a5485bb8d44ea15325854909ac82010a77143b6210c220d06 /usr/local/bin/claude \
 && chmod 0755 /usr/local/bin/claude
COPY managed-settings.json /etc/claude-code/managed-settings.json
ENV DISABLE_UPDATES=1

# --- The user. Not root, because Claude Code refuses some modes as root, but with full sudo
# inside the container. The base image ships an "ubuntu" user on uid 1000.
RUN userdel -r ubuntu 2>/dev/null || true; \
    useradd -m -u 1000 -U -s /usr/bin/zsh claude \
 && echo 'claude ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/claude \
 && chmod 0440 /etc/sudoers.d/claude \
 && ln -s /usr/bin/fdfind /usr/local/bin/fd

COPY profile.sh /etc/profile.d/workstation.sh
COPY zshrc tmux.conf /usr/local/share/workstation/
COPY entrypoint.sh run-rc.sh /usr/local/bin/

ENV JAVA_HOME=/opt/java SHELL=/usr/bin/zsh NPM_CONFIG_PREFIX=/home/claude/.local \
    PATH=/home/claude/.local/bin:/home/claude/.cargo/bin:/home/claude/go/bin:/usr/local/go/bin:/opt/java/bin:/opt/maven/bin:/opt/kafka/bin:/opt/jmeter/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

USER claude
WORKDIR /home/claude
ENTRYPOINT ["/usr/bin/tini", "-g", "--", "/usr/local/bin/entrypoint.sh"]

# shellcheck shell=sh
# Login shells rebuild PATH from /etc/profile, which would lose the image's own PATH.
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$HOME/go/bin:/usr/local/go/bin:/opt/java/bin:/opt/maven/bin:/opt/kafka/bin:/opt/jmeter/bin:$PATH"

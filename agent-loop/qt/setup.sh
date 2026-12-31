#!/bin/bash
# Unpacks a Debian trixie tree with Qt 6, a compiler and Vulkan into .local/qt/root. No root rights,
# nothing outside .local/qt changes, no maintainer scripts run.
#   setup.sh           install exactly the versions in packages.lock
#   setup.sh --lock    resolve the newest versions, rewrite packages.lock, install
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
q=$repo/.local/qt
lock=$here/packages.lock
mirror=https://deb.debian.org/debian
# Debian 13/trixie archive signing key, as published on https://ftp-master.debian.org/keys.html
key_url=https://ftp-master.debian.org/keys/archive-key-13.asc
key_fpr=04B54C3CDCA79751B16BC6B5225629DF75B188BD
# The approved list (docs/research/app.md). "?essential" is what every Debian system and image has.
wanted=(g++ cmake ninja-build libturbojpeg0-dev libcivetweb-dev libvulkan-dev glslang-tools
    mesa-vulkan-drivers qt6-base-dev qt6-declarative-dev qt6-declarative-dev-tools qt6-multimedia-dev
    qml6-module-{qtquick,qtquick-controls,qtquick-templates,qtquick-layouts,qtquick-window}
    qml6-module-{qtqml-workerscript,qtmultimedia,qttest}
    '?essential')

mkdir -p "$q"/{apt/lists/partial,apt/cache,apt/empty,apt/home,debs/partial,build}

# The key: exactly one primary key, with the pinned fingerprint.
[ -s "$q/apt/key.asc" ] || curl -fsS --proto =https -o "$q/apt/key.asc" "$key_url"
fprs=$(GNUPGHOME=$q/apt/home gpg --batch -q --no-autostart --with-colons --show-keys "$q/apt/key.asc" 2>/dev/null |
    awk -F: '$1=="pub"{p=1} $1=="fpr"&&p{print $10; p=0}')
[ "$fprs" = "$key_fpr" ] || { echo "key fingerprint mismatch: '$fprs'" >&2; exit 1; }

# A private apt: none of the host's sources, keys, state or hooks.
: > "$q/apt/status"
echo "deb [signed-by=$q/apt/key.asc arch=amd64] $mirror trixie main" > "$q/apt/sources.list"
cat > "$q/apt/apt.conf" <<CONF
Dir::Etc::main "/dev/null";
Dir::Etc::parts "$q/apt/empty";
Dir::Etc::sourcelist "$q/apt/sources.list";
Dir::Etc::sourceparts "$q/apt/empty";
Dir::Etc::preferencesparts "$q/apt/empty";
Dir::Etc::trustedparts "$q/apt/empty";
Dir::Etc::trusted "/dev/null";
Dir::State "$q/apt";
Dir::State::status "$q/apt/status";
Dir::Cache "$q/apt/cache";
Dir::Cache::archives "$q/debs";
APT::Architecture "amd64";
APT::Architectures "amd64";
APT::Install-Recommends "false";
APT::Sandbox::User "";
Acquire::Languages "none";
Acquire::AllowInsecureRepositories "false";
Debug::NoLocking "true";
CONF
export APT_CONFIG=$q/apt/apt.conf

update() {
    apt-get update -q --error-on=any
}

if [ "${1:-}" = --lock ]; then
    update
    mapfile -t debs < <(apt-get install -qq --print-uris "${wanted[@]}" | awk '{print $2}')
    apt-get install -q -y --download-only "${wanted[@]}"
    for f in "${debs[@]}"; do
        echo "$(dpkg-deb -f "$q/debs/$f" Package) $(dpkg-deb -f "$q/debs/$f" Version)" \
            "$(sha256sum < "$q/debs/$f" | cut -d' ' -f1) $f"
    done | LC_ALL=C sort > "$lock"
fi

# Fetch what the lock names and the cache lacks. apt checks it against the signed index, we
# against the lock.
missing=()
while read -r name version sha file; do
    echo "$sha  $q/debs/$file" | sha256sum --status -c 2>/dev/null || missing+=("$name=$version")
done < "$lock"
if [ ${#missing[@]} -gt 0 ]; then
    update
    (cd "$q/debs" && apt-get download -q "${missing[@]}")
fi
while read -r name version sha file; do
    echo "$sha  $q/debs/$file" | sha256sum --status -c || { echo "bad or absent: $file" >&2; exit 1; }
done < "$lock"

# Unpack. Trixie has a merged /usr, whose links maintainer scripts would otherwise make.
rm -rf "$q/root" "$q/root.new"
r=$q/root.new
mkdir -p "$r"/usr/{bin,sbin,lib,lib64}
for d in bin sbin lib lib64; do ln -s "usr/$d" "$r/$d"; done
while read -r name version sha file; do
    dpkg-deb -x "$q/debs/$file" "$r"
done < "$lock"

# What maintainer scripts would have done and a build or a run needs.
ln -s g++ "$r/usr/bin/c++"
ln -s gcc "$r/usr/bin/cc"
ln -s mawk "$r/usr/bin/awk"
cp "$r/usr/share/base-passwd/passwd.master" "$r/etc/passwd"
cp "$r/usr/share/base-passwd/group.master" "$r/etc/group"
for d in blas lapack; do
    if [ -d "$r/usr/lib/x86_64-linux-gnu/$d" ]; then
        echo "/usr/lib/x86_64-linux-gnu/$d" >> "$r/etc/ld.so.conf.d/zz-alternatives.conf"
    fi
done
mkdir -p "$r"/{proc,dev,sys,tmp,repo,build}
bwrap --unshare-all --die-with-parent --bind "$r" / --proc /proc --dev /dev /usr/sbin/ldconfig
mv "$r" "$q/root"
echo "tree ready: $(du -sh "$q/root" | cut -f1), debs $(du -sh "$q/debs" | cut -f1)"

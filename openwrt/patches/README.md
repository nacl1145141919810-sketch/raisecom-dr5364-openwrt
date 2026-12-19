# OpenWrt patches

Plain unified diffs against openwrt/openwrt main (2026-12-19).

- `0001-...patch`: tclinux-trx.sh accepts a kernel that exactly fills the 4 MiB target
- `0002-...patch`: DR5364 DTS, image entry, board.d LAN/LED config and upgrade support

Apply with `git apply`:

```sh
git apply openwrt/patches/0001-*.patch
git apply openwrt/patches/0002-*.patch
```

The submitted PR is https://github.com/openwrt/openwrt/pull/27547

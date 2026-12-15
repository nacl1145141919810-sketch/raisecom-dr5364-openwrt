# OpenWrt patches

Plain unified diffs against openwrt/openwrt main (2026-12-15).

- `0001-...patch`: adds the DR5364 DTS, image entry and board.d LAN/LED configuration
- `0002-...patch`: tclinux-trx.sh fix for a 4 MiB kernel that fills the padding target

Apply with `git apply` in an openwrt/openwrt checkout:

```sh
git apply openwrt/patches/0001-*.patch
git apply openwrt/patches/0002-*.patch
```

The submitted PR is https://github.com/openwrt/openwrt/pull/27547

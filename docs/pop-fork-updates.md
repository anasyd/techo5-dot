# Echo Pop community update channel

Use branch `release/churro-117-door` in both anasyd/techo5 and anasyd/techo5-dot. The daemon is built with `dot,cannoli,churro,popfork`. It checks [the latest signed manifest](https://github.com/anasyd/techo5-dot/releases/latest/download/manifest.json) on either channel. A missing manifest stops the check. Firmware uses the separate custom signing domain. The upstream add-on catalog keeps its original key. A stock installation does not trust this feed.

## Maintaining the fork

Merge reviewed upstream commits into these branches. Do not force-sync over the branches. Resolve conflicts with the LED regression tests intact. On Linux, from the daemon repository's echod directory run:

```sh
go test -tags dot,cannoli,churro ./internal/hardware/led ./internal/update ./internal/feature/firmware
go test -tags dot,cannoli,churro,popfork ./internal/hardware/led -run TestPlainAW21018Bar -v
```

Check that the AW21018 test actually ran. Review the new upstream Dot release and its supported kernel, slot layout, storage needs and daemon compatibility. Use clean checkouts with Go, Python 3, cryptography and the GitHub CLI. Use a new empty output path. Example from the Dot fork:

```sh
gh release download dot-v1.0.117 -R HuskerMinion/techo5-dot -D ../official -p manifest.json -p manifest.json.sig -p 'techo5-churro-rootfs-*.tar.gz'
python3 tools/pop-release.py ../techo5 ../official ../release v1.0.117-pop.1 --key "$HOME/.config/techo5-pop/release.pem"
tools/pop/check.sh ../techo5 v1.0.117-pop.1 ../release
```

The packager authenticates the original manifest, checks both hashes, rebuilds the daemon, replaces only the daemon and release label in the public tarball, and compares all members. The packager also runs the LED and signed-feed tests. A missing or skipped test fails the build. Discard the output directory on any failure. Keep the signing key private and backed up offline. Use a trusted signing machine only. Never use a dump of a personal device. No private keys go in Git or CI.

Review the four outputs, publish them together as the latest GitHub release with tag `dot-v1.0.117-pop.1` targeting the reviewed Dot fork commit, and run `tools/pop/check.sh ../techo5 v1.0.117-pop.1 online`. Increment the packaging revision or base version each time. Git merges do not publish firmware or trigger device installs.

## Operation

Leave automatic installation off during evaluation. Verify the release URL and version in Home Assistant. A daemon-only switch leaves the old root filesystem and kernel in place. A future slot update requires room on the device and a verified recovery route. Do not install this tarball on a different board or feed it to the stock USB installer. The Bluetooth pairing shortcut and LED support come from upstream. The fork adds [optional doorbell talkback](https://github.com/anasyd/techo5/blob/0d49d0fbb938d17e982c6ddb2826142e98c4b78e/docs/pop-door-talk.md). Switching back to an official daemon removes those controls. Changing a Home Assistant label does not change the device's signer.

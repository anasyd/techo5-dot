# Echo Pop install session notes

This note records what the local install attempts establish about the Echo Pop with U-Boot
`2019.04-g0a0a16d`. It does not claim that TECHO5 was installed on that boot chain.

## Device and USB setup

- The unit identified itself as Echo Pop `churro` on MediaTek MT8519.
- The internal USB data leads were connected to D+, D- and ground. The Pop was powered separately
  from its 12 V adapter. The USB lead's 5 V wire was not used.
- There was no confirmed UART connection. The test used USB at power-on and Amazon Fastboot.
- Fastboot reported U-Boot `2019.04-g0a0a16d`, `secure: yes`, and no support for variables such as
  `bootimage_size`, `boot_part`, or `unlocked`.

## What happened

1. The installer dependencies and 8349 loader artifacts were prepared. One initial run stopped at
   `ImportError: cannot import name 'laser' from 'firebreak'`; that run did not reach the unit.
2. Several runs missed or failed the brief MediaTek BL2 USB window. Trace logs show the D7 handshake
   and RAM transfer sometimes timing out or returning mismatched bytes. Those attempts sent no flash
   or erase command.
3. On a later trace, the D7 transfer completed, the loader acknowledged its checksum, and D5 was
   accepted. The device then enumerated as Amazon Fastboot, not as an unlocked TECHO5 loader.
4. Fastboot reads continued to report the updated U-Boot and `secure: yes`. The installer could not
   complete its expected verification sequence on this boot chain. The Pop then returned to its
   ordinary boot path after power cycling.
5. A later backup-only run printed that the RAM access loader was ready and began a read-only Linux
   verification-kernel boot, waiting for USB serial `0525:a4a7`. The transcript available here does
   not include a completed backup summary or the full install/write/readback sequence.

The attempted route must therefore be described as a diagnosis and a partial read-only bring-up,
not as a verified full install. If TECHO5 is currently running, preserve the actual installer log,
release version, and `techo5-release`/slot status before recording it as an installed system.

## What issue #141 resolved

The upstream report [techo5-dot#141](https://github.com/HuskerMinion/techo5-dot/issues/141) matches
the key failure: BL2 accepts the protocol exchange, but the unit falls back to Amazon's locked
`2019.04-g0a0a16d` Fastboot. The maintainer confirmed that the installer had only been proven on
factory 2023 Pops with an older boot chain, and that the installer stopped before writing anything
on the updated chain.

That issue was useful because it separated three facts that had been conflated during the repeated
LED and USB attempts:

- a BL2 D7/D5 acknowledgement means the USB loader exchange completed;
- an Amazon Fastboot enumeration is not proof that the bootloader is unlocked or that a TECHO5
  kernel booted;
- the later U-Boot generation is the compatibility boundary, not a reason to retry a flash command.

The issue did not provide an unlock code or a supported install method for this updated boot chain.
The current install guide documents it as unsupported and says the installer stops before writes.
Do not use slot-formatting or restore commands as an experiment on this unit.

## Reproducible record to keep for a future supported attempt

Before a full install, save the exact repository commits and release files, the `--dry-run` output,
the complete `--backup-only` output, the backup's `SHA256SUMS`, and the final slot/health output.
Keep secrets and device-specific keys out of issue reports. A successful install record needs the
installer's write, read-back verification, first-boot health, and slot commit outputs; a successful
USB handoff by itself is not enough.

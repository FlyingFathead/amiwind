# SPDX-License-Identifier: GPL-3.0-only
"""Which drive the Amiga starts from: the game's hard disk image, ahead of any floppy (HDF-BOOT-NO-FLOPPY-SCAN-77).

Kickstart starts the bootable drive with the highest boot priority. The floppy drive DF0: has priority 5, so a hard
disk partition at 0 loses to a disk left in DF0:, and that disk's boot block runs first. The game's boot partition
(DH0) therefore has priority 6. The floppy drives stay connected and empty, so an exchange disk can still be inserted
during play.

The value is written in two places:
- in the image itself: the DH0 partition of the drive's partition table (RDB, tools/world_volumes.py), which the
  image step reads back and refuses when it differs (require_boot_order). For an RDB drive this value decides: in
  FS-UAE the hard disk code takes the boot priority from the partition table and uses the configuration's value only
  to tell a drive that is not bootable (-128 or lower) or not mounted (-129 or lower); WinUAE shares that code (its
  change log says so), Amiberry has not been checked;
- in every emulator configuration the tools write (FS-UAE hard_drive_0_priority, the boot priority field of the
  WinUAE and Amiberry hardfile2 line), so a configuration says the same as the drive it starts.

A higher priority puts the image first when it can start; it does not stop an emulator from looking at the floppy
drives, and when the image cannot start the next drive may still be tried. An image written with priority 0 keeps it
when only a configuration is changed.

tools/AmiWind-FS-UAE-launcher.py runs beside the image without the source tree and keeps its own copy of
HDF_BOOT_PRIORITY; tests/test_hdf_boot_order.py checks the two are equal.
"""

FLOPPY_BOOT_PRIORITY = 5     # DF0:, set by Kickstart
HDF_BOOT_PRIORITY = 6        # the game's boot partition (DH0): above DF0:
AWCTL_BOOT_PRIORITY = -128   # a test session's remote-console folder: mounted, never started from

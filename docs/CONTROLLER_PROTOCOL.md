# Controller Ethernet protocol (reverse-engineered)

Observed from a single packet capture of the PC software jogging the machine ([`machine/test capture.pcapng`](../machine/test%20capture.pcapng)).
Jog only: a real job (start to finish) has not been captured yet. Tags: **[C]** confirmed, **[I]** inferred, **[?]** open.

> **Safety.** The protocol has no authentication. Keep the controller on an isolated network or VLAN, never on
> general WiFi or the internet, and supervise any remotely triggered job. Physical interlocks are the real safety layer.


- UDP, PC 10.1.1.10:ephemeral -> card 10.1.1.168:502. Strict request/response, no broadcast/discovery. Not Modbus. [C]
- Other endpoints in File\ipAdd.ini: height controller (ZF/FTC) 10.1.1.169:502, laser 10.1.1.170:10001,
  on-board services on .168 ports 999/888/666. Card IP is configurable (register "Network IP address", File\IPSet.exe). [C]
- Frame: `seq:u16 BE | crc:u16 | len:u16 BE | payload`; crc = CRC-16/MODBUS over (len+payload), written high byte
  first; len = payload length. Reply echoes seq. [C, checked on read and write frames]
- Payload = `00 <op>` + little-endian body. [C]
  - op 0x30 read: `addr:u32, count:u16` -> reply echoes header + count*4 bytes (32-bit registers).
  - op 0x40 write: `addr:u32, n:u16, ...` -> reply `addr:u32`.
- Poll loop every ~200 ms: reads 10000 x18, 1000 x36, 50000 x26, 60001 x120. One-off reads 2000 x50, 11000 x41.
  1000 block = status (reg 1000=0x67 product id, 1001=20178 fw version, 1005=running flag toggles during jog);
  50000 block = config (IP/mask/gateway/baud); 60001 block = per-axis info incl. positions in um. [C values, I meanings]
  Register names are in Lang\lang.txt (`RegNameN`, `RORegName`, `SystemRWRegName`, `AxisRWRegName`...).
- Writes seen: addr 101 = command channel (jog = `n=6: 3, axis, 50000, 599, 5990, target_um`; stop =
  `n=5: 1, 0x1f, 2, 5999, 200000`; `n=4: 9999, 2, 1, 0|1`), addr 103 = FIFO control (`1`, `3`),
  addr 102 = FIFO data (1192-byte frames: frame id + 99 x 12-byte items). [C bytes, I meanings]
- Architecture: the PC is the motion planner and streams FIFO frames to the card (registers "Sent pulses by PC",
  "FIFO frame identification", "Axis external cache margin"; ini MCFifoTime/MaxItemPerFrame). A normal job is
  STREAMED, not uploaded. Whole-file upload only exists as "Offline Process" (.enc/.encex). [I - no job in capture yet]
- No authentication of any kind. Software log Log\*.log prints raw TX/RX buffers on errors (useful ground truth).

## Still needed
- Capture of a short real job (start -> finish) and of an "Offline Process" generate+upload, to confirm streaming vs upload.
- Ghidra pass on CADModule.dll (interpreter around 0x1000cf50-0x10013600) for G7/G29/T/P/Q/D semantics, and on
  NCModule.dll for the op/address table.

**Full .chf/.aut reference: see CHF_AUT_FORMAT.md (keep that file as the source of truth; the summary below may lag).**


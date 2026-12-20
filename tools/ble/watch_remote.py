"""BLE remote-control listener for FT_Vox2_F668 (MOYOUNG-V2) on Windows.

Subscribes to 0xFEE3 notifications and logs every watch-originated event
(music controls, find phone, camera shutter, etc.) so you can map them to PC actions.

Usage:
  python watch_remote.py [seconds]   # default: 45s capture window (0 = run forever)
"""

import asyncio
import datetime as dt
import sys
from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"

# Opcode -> action, keyed on the opcode byte (data[4]). Full-frame overrides win.
# Source: crpblelib-1.8.3-0321 dispatcher (com.crrepa.m.a) - see BLE_OPCODES.md
ACTION_MAP: dict[int, str] = {
    0x35: "find_phone",
    0x62: "find_phone_ack",
    0x81: "find_phone",
    0x82: "find_phone",
    0x65: "incoming_call_number",
    0x67: "phone_operation",  # music/phone keys; payload[0] = operation id (capture to map)
    0xB5: "sos",
    0xF4: "a2dp_state",
}
FRAME_MAP: dict[str, str] = {
    # "feea2005...": "play_pause",
}
# 0x67 payload[0] operation IDs (moyoung_ble_plugin PhoneOperationType)
PHONE_OPS: dict[int, str] = {
    0: "play_pause",
    1: "previous",
    2: "next",
    3: "reject_call",
    4: "volume_up",
    5: "volume_down",
    6: "play",
    7: "pause",
}


async def main() -> None:
    duration = int(sys.argv[1]) if len(sys.argv) > 1 else 45
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=20.0)
    if not dev:
        raise SystemExit(
            f"Watch {ADDR} not found — make sure phone BT is OFF and watch is awake."
        )

    async with BleakClient(dev, timeout=25.0) as client:
        print(f"Connected to {dev.name} ({dev.address})! MTU={client.mtu_size}")
        print(
            f"Listening on 0xFEE3 for {duration}s..." if duration else "Listening on 0xFEE3 (Ctrl+C to stop)..."
        )
        print("Try pressing Music (Play/Pause, Next, Prev, Vol+/Vol-), Find Phone, or Camera Shutter on the watch.\n")

        count = 0

        def on_notify(_sender, data: bytearray) -> None:
            nonlocal count
            hx = data.hex()
            if hx == "feea200532":  # periodic sleep-sync/heartbeat
                return
            count += 1
            ts = dt.datetime.now().strftime("%H:%M:%S")
            op = f"0x{data[4]:02x}" if len(data) >= 5 else "?"
            label = FRAME_MAP.get(hx) or (ACTION_MAP.get(data[4], "unmapped") if len(data) >= 5 else "unmapped")
            if len(data) >= 6 and data[4] == 0x67:
                label = PHONE_OPS.get(data[5], f"phone_op_{data[5]:02x}")
            print(f"[{ts}] #{count:02d}  op={op}  hex={hx}  ({label})", flush=True)

        await client.start_notify(NTFY, on_notify)
        try:
            if duration > 0:
                await asyncio.sleep(duration)
            else:
                while True:
                    await asyncio.sleep(1.0)
        except KeyboardInterrupt:
            pass
        finally:
            try:
                await client.stop_notify(NTFY)
            except Exception:
                pass
        print(f"\nDone. Captured {count} event(s).")


if __name__ == "__main__":
    asyncio.run(main())

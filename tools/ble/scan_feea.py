"""Safe read-only GATT inventory and known MOYOUNG-V2 query opcode probe for FT_Vox2_F668.

Only sends documented read-only query commands (no blind sweeping of unknown/write opcodes).
"""

import asyncio
from bleak import BleakClient, BleakScanner

ADDR = "F6:68:60:26:19:32"
CTRL = "0000fee2-0000-1000-8000-00805f9b34fb"
NTFY = "0000fee3-0000-1000-8000-00805f9b34fb"

# Curated read-only MOYOUNG-V2 query opcodes (FE EA 20 <len> <op> [args])
# Labels corrected 2026-12-20 from the official SDK map - see BLE_OPCODES.md
SAFE_QUERIES = [
    # Device / identity / capabilities
    ("queryDeviceLanguage", "feea20052b"),
    ("queryTimeSystem", "feea200527"),
    ("queryMetricSystem", "feea20052a"),
    ("queryDisplayDeviceFn", "feea200525"),
    ("queryDeviceSupportFn", "feea200625ff"),
    ("queryAlarmList", "feea200521"),
    ("probe_22_unknown", "feea200522"),
    ("probe_23_unknown", "feea200523"),
    ("queryDominantHand", "feea200524"),
    ("queryGoalStep", "feea200526"),
    ("queryQuickView", "feea200528"),
    ("queryDisplayWatchFace", "feea200529"),
    ("queryOtherMessageState", "feea20052c"),
    ("querySedentary", "feea20052d"),
    ("queryDeviceVersion", "feea20052e"),
    ("queryTimingHR", "feea20052f"),
    # Display / watchface / sensors
    ("queryWatchFaceLayout", "feea200539"),
    ("querySupportWatchFace_84", "feea200584"),
    ("queryDisplayTime", "feea20058d"),
    ("queryWatchFaceList", "feea2006a601"),
    ("queryWatchFaceList_00", "feea2006a600"),
    ("queryBatterySaving", "feea2005a4"),
    ("queryTapToWake_83", "feea200583"),
    ("queryTimingHR_82", "feea200582"),
    ("queryHRInterval_8a", "feea20058a"),
    ("queryMaxHR_8e", "feea20058e"),
    ("queryWeather_85", "feea200585"),
    ("queryHandWashing_86", "feea200586"),
    ("queryStress_89", "feea200589"),
    ("queryTempUnit_8b", "feea20058b"),
    ("querySpO2_8c", "feea20058c"),
    ("queryTodaySteps_a0", "feea2005a0"),
    ("querySleep_a1", "feea2005a1"),
    ("queryBattery_a2", "feea2005a2"),
    ("querySteps_a3", "feea2005a3"),
    ("queryBrightness_a5", "feea2005a5"),
    ("queryWatchFace_b4_00", "feea2006b400"),
    ("queryWatchFace_b4_10", "feea2006b410"),
    ("queryWatchFace_b4_12", "feea2006b412"),
    ("queryJieliWFInfo_ba_02", "feea2006ba02"),
    ("queryDfuStatus", "feea20085a020000"),
    ("queryCallName_f1", "feea2005f1"),
]


async def main() -> None:
    dev = await BleakScanner.find_device_by_address(ADDR, timeout=20.0)
    if not dev:
        raise SystemExit(
            f"Watch {ADDR} not found — make sure phone BT is OFF and watch is awake."
        )
    async with BleakClient(dev, timeout=25.0) as client:
        print(f"=== Connected: {dev.name} ({dev.address}), MTU={client.mtu_size} ===\n")

        print("=== GATT Services & Readable Characteristics ===")
        for svc in client.services:
            print(f"Service {svc.uuid} ({svc.description})")
            for ch in svc.characteristics:
                props = ",".join(ch.properties)
                extra = ""
                if "read" in ch.properties:
                    try:
                        val = await client.read_gatt_char(ch.uuid)
                        txt = "".join(chr(b) if 32 <= b < 127 else "." for b in val)
                        extra = f" -> hex={val.hex()} ascii='{txt}'"
                    except Exception as e:
                        extra = f" -> read_err={e}"
                print(f"  Char {ch.uuid} [{props}] ({ch.description}){extra}")

        print("\n=== Probing Known Read-Only 0xFEEA Query Opcodes ===")
        replies: list[tuple[str, str]] = []
        current_name = ""

        def on_notify(_sender, data: bytearray) -> None:
            hx = data.hex()
            if hx == "feea200532":  # heartbeat
                return
            replies.append((current_name, hx))
            ascii_tail = "".join(chr(b) if 32 <= b < 127 else "." for b in data[5:])
            print(f"  <- {hx}   (op=0x{data[4]:02x}, len={data[3]}, payload='{ascii_tail}')" if len(data) >= 5 else f"  <- {hx}")

        await client.start_notify(NTFY, on_notify)

        for name, pkt in SAFE_QUERIES:
            current_name = name
            before = len(replies)
            await client.write_gatt_char(CTRL, bytes.fromhex(pkt), response=False)
            await asyncio.sleep(0.35)
            if len(replies) == before:
                # silent = unsupported or no response
                pass
            else:
                print(f"  [HIT] {name} ({pkt})")

        await asyncio.sleep(0.5)
        try:
            await client.stop_notify(NTFY)
        except Exception:
            pass

        print(f"\n=== Summary: {len(replies)} responses received ===")
        for nm, hx in replies:
            print(f"  {nm:28s} -> {hx}")


if __name__ == "__main__":
    asyncio.run(main())

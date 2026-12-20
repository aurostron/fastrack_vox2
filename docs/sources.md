# Sources and references

Everything used to understand this watch, grouped by topic.

## MoYoung platform

- MoYoung (ODM): <https://moyoung.com/>
- Da Fit app (MoYoung): <https://apps.apple.com/us/app/da-fit/id1316004998>
- `moyoung_ble_plugin` (official Flutter plugin): <https://pub.dev/packages/moyoung_ble_plugin>
- MoYoung BLE SDK inside the plugin (`crpblelib`)

## Protocol documentation

- Gadgetbridge - Moyoung protocol: <https://gadgetbridge.org/internals/specifics/moyoung-protocol>
- Gadgetbridge - Moyoung devices: <https://gadgetbridge.org/gadgets/wearables/moyoung/>
- Gadgetbridge PR adding MOYOUNG-V2: <https://codeberg.org/Freeyourgadget/Gadgetbridge/pulls/4070>
- Gadgetbridge tools / Wireshark dissector: <https://codeberg.org/Freeyourgadget/Gadgetbridge-tools/src/branch/main/moyoung/wireshark>
- Early MoYoung-V2 fork: <https://github.com/krzys-h/Gadgetbridge-MT863>

## Main MCU - Goodix GR551x

- GR551x product page: <https://www.goodix.com/en/product/connectivity/ble/gr551x>
- GR551x DFU Application Note: <https://www.goodix.com/en/docview/GR551x%20DFU%20Application%20Note?objectId=62&objectType=document&version=228>
- GR5xx DFU Development Application Note: <https://www.goodix.com/en/docview/GR5xx%20DFU%20Development%20Application%20Note?objectId=206&objectType=document&version=431>
- GProgrammer: <https://www.goodix.com/en/software_tool/gprogrammer_ble>
- GProgrammer User Manual: <https://docs.goodix.com/en/online/detail/gprogrammer_user_guide/Rev.2.5/c061634c9e999679cb4337c654613cf9>
- GR551x Developer Guide: <https://docs.goodix.com/en/online/detail/gr551x_develop_guide/Rev.2.7/29e137a071c09e5ca6475eaa7b48b395>
- OpenHarmony Goodix SoC port (examples): <https://github.com/openharmony/device_soc_goodix>
- Arduino/PlatformIO core for GR551x: <https://github.com/Artemia76/platform-gr551x>

## Audio SoC - JieLi

- JieLi UBOOT tool: <https://github.com/jielitech/jl-uboot-tool>
- JieLi misc tools: <https://github.com/jielitech/jl-misctools>
- JieLi firmware format docs: <https://github.com/jielitech>
- AC695N / AC79 SDK EQ sources (as referenced in the modding guide)

## Community reverse engineering

- Reverse engineering MoYoung watch faces: <https://www.elabins.com/blog/reverse-engineering-moyoung-watch-faces-in-the-browser>
- MoYoung RE toolkit (glasses, firmware acquisition): <https://github.com/mahi-v-v/moyoung-re-toolkit>
- DaFlasher files (older MoYoung watches): <https://github.com/atc1441/DaFlasherFiles>
- Pine64 forum - MOY-TBH5 firmware notes: <https://forum.pine64.org/showthread.php?pid=51139&tid=8114>

## Regulatory

- FCC filings for Titan Company (grantee `2AK9F`): <https://fccid.io/2AK9F>

## Tooling used

- jadx: <https://github.com/skylot/jadx>
- CFR: <https://www.benf.org/other/cfr/>
- Bleak (Python BLE): <https://github.com/hbldh/bleak>
- Capstone: <https://www.capstone-engine.org/>
- DM Sans font: <https://fonts.google.com/specimen/DM+Sans>

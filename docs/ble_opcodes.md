# Vox 2 BLE Opcode Map (0xFEEA, MOYOUNG-V2)

Protocol map for the Fastrack Vox 2 (`FT_Vox2_F668`, firmware `MOY-HEO5-1.1.4`)
reconstructed from the official MoYoung SDK (`moyoung_ble_plugin` 1.2.22 →
`crpblelib-1.8.3-0321.aar`, decompiled with CFR/jadx) and live probing.

Opcode space is shared between directions: a request is `... <op> <args>` and the
reply/event usually echoes the same `<op>` with a payload.

## Frame format

```
FE EA 20 <len> <op> <payload...>
```

- `FE EA` – magic
- `20` – protocol flag byte: `0x20` normal, `0x10` when the negotiated MTU is 20 bytes, `0x2X` with the high length bits for frames > 255 bytes
- `len` – total frame length = payload + 5
- `op` – opcode (this document)
- Written to the control characteristic `0xFEE2` (write-no-response); bulk data goes over `0xFEE6`; responses/events arrive on `0xFEE3` (notify).

## Master table (122 opcodes)

| Op | Phone → Watch (command) | Watch → Phone (response/event) | Meaning | Verified |
| --- | --- | --- | --- | --- |
| `0x11` | c.b(CRPAlarmInfo cRPAlarmInfo) |  | a; all new alarm; physiologcal period; alarm; ... |  |
| `0x12` | q1.a(CRPUserInfo cRPUserInfo) |  | user info |  |
| `0x14` | z.a(int n2) |  | dominant hand |  |
| `0x15` | e0.a(CRPFunctionInfo object) |  | display device function; dislpay device function |  |
| `0x16` | g0.a(int n2) |  | goal step; goal steps |  |
| `0x17` | o1.a(int n2) |  | time system |  |
| `0x18` | a1.a(boolean bl) |  | quick view |  |
| `0x19` | a2.b(int n2) |  | support watch face; display watch face |  |
| `0x1A` | r0.a(int n2) |  | metric system |  |
| `0x1B` | o0.a(int n2) |  | device language; watch face detail; watch face store list; watch face store tag list |  |
| `0x1C` | v0.a(boolean bl) |  | other message state |  |
| `0x1D` | d1.a(boolean bl) |  | sedentary reminder |  |
| `0x1E` | u.a(int n2) |  | device version |  |
| `0x1F` | l0.a(int n2) |  | timing measure heart rate; history heart rate; history timing heart rate; movement state; ... |  |
| `0x21` | c.a() | `l()` – CRPAlarmCallback.onAlarmList; payload: c.a | new alarm; all alarm; device dfu status; dfu type; ... | yes |
| `0x22` |  |  |  | yes |
| `0x24` | z.a() | `P()` – CRPDeviceDominantHandCallback.onDominantHand | dominant hand | yes |
| `0x25` | e0.b(), e0.a() | `n()` – CRPDeviceFunctionCallback.onFunctionChenge | device support function; display device function; dislpay device function |  |
| `0x26` | g0.a() | `W()` – CRPDeviceGoalStepCallback.onGoalStep | goal step; goal steps | yes |
| `0x27` | o1.a() | `U0()` – CRPDeviceTimeSystemCallback.onTimeSystem | time system | yes |
| `0x28` | a1.a() | `D0()` – CRPDeviceQuickViewCallback.onQuickView | quick view | yes |
| `0x29` | a2.e() | `N()` – CRPDeviceDisplayWatchFaceCallback.onDisplayWatchFace | display watch face | yes |
| `0x2A` | r0.a() | `g0()` – CRPDeviceMetricSystemCallback.onMetricSystem | metric system | yes |
| `0x2B` | o0.a() | `o()` – CRPDeviceLanguageCallback.onDeviceLanguage | device language; watch face detail; watch face store list; watch face store tag list | yes |
| `0x2C` | v0.a() | `x0()` – CRPDeviceOtherMessageCallback.onOtherMessage | other message state |  |
| `0x2D` | d1.a() | `H0()` – CRPDeviceSedentaryReminderCallback.onSedentaryReminder | sedentary reminder | yes |
| `0x2E` | u.a() | `J()` – CRPDeviceVersionCallback.onDeviceVersion | device version | yes |
| `0x2F` | l0.c() | `a0()` – CRPDeviceTimingMeasureHeartRateCallback.onTimingMeasure | timing measure heart rate; today heart rate | yes |
| `0x31` | o1.b() |  | sync time |  |
| `0x32` | f1.b() | `K0()` – CRPSleepChangeListener.onSleepChange | a |  |
| `0x33` | f1.a(byte by), i1.a(byte by) | `b0()` – cRPStepChangeListener.onHistoryStepChange; CRPSleepChangeListener.onHistorySleepChange | a; history step; sleep time |  |
| `0x34` | l0.b(byte by) | `k()` – CRPHeartRateChangeListener.onMeasureComplete | g; last dynamic rate; movement heart rate |  |
| `0x35` | l0.d(byte by) | `a()` – CRPFindPhoneListener.onFindPhone; CRPFindPhoneListener.onFindPhoneComplete | history timing heart rate; today heart rate |  |
| `0x36` | l0.c(byte by) |  | timing measure heart rate; today heart rate |  |
| `0x37` | l0.b() | `j0()` – CRPHeartRateChangeListener.onMovementMeasureResult | g; last dynamic rate; movement heart rate | yes |
| `0x38` | s1.a(CRPWatchFaceLayoutInfo cRPWatchFaceLayoutInfo) |  | watch face layout |  |
| `0x39` | s1.a() | `c1()` – CRPDeviceWatchFaceLayoutCallback.onWatchFaceLayoutChange | watch face layout | yes |
| `0x3A` | e1.a(int n2) | `L0()` – CRPSleepActionChangeListener.onSleepActionChange | sleep action |  |
| `0x3B` | m1.b(boolean bl), m1.c(boolean bl), m1.b(), m1.a(byte by) | `T0()` –  | b; f; h; continue temp state; ... |  |
| `0x3C` | e.b(int n2) | `V0()` – CRPBloodOxygenChangeListener.onContinueBloodOxygen | d; history blood oxygen; timing blood oxygen; ai watch face; ... |  |
| `0x3D` | f.a(int n2) | `C()` – CRPBloodPressureChangeListener.onContinueBloodPressure | watch face background; e; history blood pressure; last24 hour blood pressure; ... |  |
| `0x3E` | e.c(int n2) | `B()` – CRPBloodOxygenChangeListener.onContinueBloodOxygen | continue blood oxygen state; last24 hour blood oxygen |  |
| `0x3F` | m1.a(int n2) | `E()` – CRPTempChangeListener.onContinueTemp | f; continue temp state; last24 hour temp; timing measure temp |  |
| `0x42` | t1.a(CRPFutureWeatherInfo object) |  | future weather; today weather |  |
| `0x43` | t1.b(CRPTodayWeatherInfo cRPTodayWeatherInfo) |  | today weather |  |
| `0x44` | g1.a(byte by, String object), g1.a() |  | music control; lyrics; song title |  |
| `0x45` | p0.a(String string2) |  | local city |  |
| `0x51` | t.c(), t.a(), t.b() |  | user mode; shut down |  |
| `0x52` | f0.a() |  | gsensor calibration |  |
| `0x53` | h.a(), p.b() | `z()` –  | camera view; bound vibration |  |
| `0x54` | j1.a(byte by) |  | step length |  |
| `0x57` | p1.b() | `X0()` – CRPTrainingChangeListener.onRealtimeTrainingChange | training realtime data |  |
| `0x59` |  | `O0()` – cRPStepsCategoryChangeListener.onStepsCategoryChange | cRPStepsCategoryChangeListener.onStepsCategoryChange |  |
| `0x5A` | w.c(), w.a(byte by), w.a(), w.g(), w.f() | `L()` – cRPDeviceTestModeCallback.onTestMode; CRPAvailableStorageCallback.onAvailableSize; CRPDeviceUIVersionCodeCallback.onUIVersionCode; payload: d.a | available storage; device dfu status; dfu type; test mode state; ... | yes |
| `0x5C` |  | `y()` – cRPCaloriesCategoryChangeListener.onCaloriesCategoryChange | cRPCaloriesCategoryChangeListener.onCaloriesCategoryChange |  |
| `0x5D` |  | `O()` – cRPDistanceCategoryChangeListener.onDistanceCategoryChange | cRPDistanceCategoryChangeListener.onDistanceCategoryChange |  |
| `0x62` | d0.a(boolean bl) | `a()` – CRPFindPhoneListener.onFindPhone; CRPFindPhoneListener.onFindPhoneComplete | find phone |  |
| `0x63` |  |  | hs dfu; hs dfu address |  |
| `0x64` |  | `d()` – CRPDeviceHandWashingPeriodCallback.onHandWashingPeriod | CRPDeviceHandWashingPeriodCallback.onHandWashingPeriod |  |
| `0x65` |  | `x()` – CRPCallNumberListener.onCallNumber | CRPCallNumberListener.onCallNumber |  |
| `0x66` | p.a() | `g()` – CRPTempChangeListener.onMeasureTemp | camera view; physiologcal period; subscribe device battery |  |
| `0x67` | r1.a(int n2), r1.b(int n2) | `k0()` – cRPPhoneOperationListener.onOperationChange | current volume; max volume |  |
| `0x68` | l0.a(boolean bl), l0.a(byte by) | `Z()` – CRPMovementStateListener.onMeasureState; CRPMovementStateListener.onMeasuring; CRPMovementStateListener.onStartFailed; CRPMovementStateListener.onStartSuccess | timing measure heart rate; history heart rate; history timing heart rate; movement state; ... |  |
| `0x69` | f.c(), f.d() |  | measure blood pressure |  |
| `0x6B` | e.a(boolean bl) | `r()` – CRPBloodOxygenChangeListener.onBloodOxygen | watch face; c; frimware version; timing blood oxygen measure state |  |
| `0x6C` |  | `Y0()` –  |  |  |
| `0x6D` | l0.b(boolean bl) | `v0()` – CRPHeartRateChangeListener.onOnceMeasureComplete | g; last dynamic rate; movement heart rate |  |
| `0x6E` |  |  |  |  |
| `0x6F` | b0.b(int n2), b0.a(int n2) | `S()` – v.onCancel; v.onFail; v.onMeasureComplete; v.onTransCpmplete | a; e c g heart rate |  |
| `0x71` | y.a(CRPPeriodTimeInfo cRPPeriodTimeInfo) |  | do not distrub time |  |
| `0x72` | b1.a(CRPPeriodTimeInfo cRPPeriodTimeInfo) |  | quick view time |  |
| `0x73` | c1.a(CRPSedentaryReminderPeriodInfo cRPSedentaryReminderPeriodInfo) |  | sedentary reminder period |  |
| `0x74` |  | `b1()` –  |  |  |
| `0x75` | w0.a(CRPPhysiologcalPeriodInfo cRPPhysiologcalPeriodInfo) |  | physiologcal period |  |
| `0x77` | a0.a(CRPDrinkWaterPeriodInfo cRPDrinkWaterPeriodInfo), g.a(byte[] byArray), g.a(byte[] byArray, boolean bl, int n2), g.a(boolean bl, byte[] byArray), j0.a(CRPHandWashingPeriodInfo cRPHandWashingPeriodInfo), k0.a(byte by, boolean bl) | `y0()` – cRPDeviceBondStateCallback.onBondState | water intake; connectivity check; bond; drink water reminder period; ... |  |
| `0x78` | j.a(boolean bl) |  | breathing light |  |
| `0x7B` | s0.a(byte by) |  | music player state |  |
| `0x7C` | n1.a(byte by) |  | temp unit |  |
| `0x7D` | x.a(byte by) |  | display time |  |
| `0x7E` | e.a(int n2), e.b(boolean bl), f.a(boolean bl), m1.a(boolean bl) |  | watch face; watch face background; c; d; ... |  |
| `0x7F` | l.a(int n2), l.a() |  | brightness |  |
| `0x81` | y.a() | `a()` – CRPFindPhoneListener.onFindPhone; CRPFindPhoneListener.onFindPhoneComplete | do not distrub time |  |
| `0x82` | b1.a() | `a()` – CRPFindPhoneListener.onFindPhone; CRPFindPhoneListener.onFindPhoneComplete | quick view time | yes |
| `0x83` | c1.a() | `G0()` – CRPDeviceSedentaryReminderPeriodCallback.onSedentaryReminderPeriod | sedentary reminder period | yes |
| `0x84` | a2.d() | `R0()` – CRPDeviceSupportWatchFaceCallback.onSupportWatchFace | support watch face | yes |
| `0x85` | w0.a() | `z0()` – cRPDevicePhysiologcalPeriodCallback.onPhysiologcalPeriod | physiologcal period | yes |
| `0x86` |  |  |  | yes |
| `0x87` | a0.a(), g.a(boolean bl), j0.a(), k0.a() | `F0()` –  | water intake; connectivity check; bond; drink water reminder period; ... |  |
| `0x88` | j.a() | `t()` – CRPDeviceBreathingLightCallback.onBreathingLight | breathing light |  |
| `0x8C` | n1.a() | `e1()` – cRPWeatherChangeListener.onTempUnitChange | temp unit | yes |
| `0x8D` | x.a() | `M()` – cRPDeviceDisplayTimeCallback.onSupportAlwayOn; CRPDeviceDisplayTimeCallback.onDisplayTime | display time | yes |
| `0x8E` | e.a(), e.c(), f.b(), m1.a() | `D()` – cRPTempChangeListener.onContinueState; CRPBloodOxygenChangeListener.onContinueState; CRPBloodOxygenChangeListener.onTimingMeasure; CRPBloodPressureChangeListener.onContinueState | watch face; c; f; continue blood oxygen state; ... |  |
| `0x8F` |  | `u()` – cRPDeviceBrightnessCallback.onBrightness | cRPDeviceBrightnessCallback.onBrightness |  |
| `0x94` | d.a(boolean bl) |  | a; support quick contact; connectivity check; bond; ... |  |
| `0x95` | m0.b(int n2), m0.a(int n2), m0.a(int n2, int n3), m0.a(boolean bl) |  | b; hrv; hrv measure count; hrv measure interval; ... |  |
| `0x9A` | x0.a(CRPPillReminderInfo cRPPillReminderInfo), x0.a(int n2) |  | pill reminder |  |
| `0x9C` | l1.a(boolean bl) |  | tap to wake state |  |
| `0xA1` |  | `f()` – CRPTempChangeListener.onMeasureState | CRPTempChangeListener.onMeasureState |  |
| `0xA4` | d.a() | `p()` – CRPBatterySavingChangeListener.onBatterSaving | a; support quick contact; connectivity check; bond; ... | yes |
| `0xA5` | m0.a() | `c0()` – CRPHrvChangeListener.onHrvChange; CRPHrvChangeListener.onMeasureCount; CRPHrvChangeListener.onMeasureInterval; CRPHrvChangeListener.onMeasureResult | hrv; hrv measure count; hrv measure interval; measure hrv |  |
| `0xA6` | a2.f() | `d1()` – CRPDeviceWatchFaceListCallback.onWatchFaceList | watch face list | yes |
| `0xAA` | x0.a() | `A0()` – CRPPillReminderCallback.onPillReminder | pill reminder |  |
| `0xAB` | e.b(), f.a(), l0.a() | `w0()` – cRPBloodOxygenChangeListener.onHistoryBloodOxygen; cRPHeartRateChangeListener.onHistoryHeartRate; CRPBloodPressureChangeListener.onHistoryBloodPressure | watch face background; d; timing measure heart rate; e; ... |  |
| `0xAC` | l1.a() | `S0()` – cRPTapToWakeCallback.onWakeState | tap to wake state |  |
| `0xB2` | p1.a(), p1.a(int n2), p1.a(int n2, int n3) | `W0()` – cRPTrainingChangeListener.onHistoryTrainingChange; CRPTrainingChangeListener.onTrainingChange | history training; training |  |
| `0xB3` | i0.a(), i0.a(int n2, int n3), i0.a(double d2, double d3) | `Y()` – CRPGpsChangeListener.onGpsPathChange; CRPGpsChangeListener.onHistoryGpsPathChange; CRPGpsChangeListener.onLocationChanged; CRPGpsChangeListener.onUpdateEpoChange; CRPGpsChangeListener.onUpdateGpsLocationChange | gps detail; history gps; local location |  |
| `0xB4` | a2.c(), a2.b(), a2.a(), a2.a(int n2), a2.a(int[] nArray), a2.a(int n2, boolean bl) | `t0()` – cRPDeviceSupportWatchFaceCallback.onJieliDownloadWatchFaceList; CRPDeviceSupportWatchFaceCallback.onJieliSupportWatchFace; CRPDeviceSupportWatchFaceCallback.onSifliSupportWatchFace; CRPWatchFaceDeleteCallback.onComplete; CRPWatchFaceDeleteCallback.onError | jieli watch face; watch face; support watch face; display watch face; ... |  |
| `0xB5` | h1.a(CRPSosInfo object), t1.a(CRPTodayWeatherInfo cRPTodayWeatherInfo) |  | sos; sos state; future weather; sos preset info; ... |  |
| `0xB6` | f1.b(byte by), i1.b(byte by), l0.a(byte by, byte by2) | `o0()` – CRPSleepChangeListener.onHistorySleepChange; CRPStepChangeListener.onHistoryStepChange | a; timing measure heart rate; history heart rate; history step; ... |  |
| `0xB7` | w.b() | `J0()` – CRPAvailableStorageCallback.onAvailableSize; payload: d.b | available storage |  |
| `0xB8` | f1.a(byte by, byte by2), f1.a(), z1.a(CRPVibrationStrength cRPVibrationStrength), z1.a() | `n0()` – cRPSleepTimeCallback.onSleepTime; CRPVibrationStrengthCallback.onVibrationStrength | a; sleep time; vibration strength |  |
| `0xB9` | c.a(CRPAlarmInfo object), c.a(int n2), c.b(), c.c(), c0.a(CRPElectronicCardInfo cRPElectronicCardInfo), c0.a(int n2), c0.a(), c0.b(int n2), c0.a(List<Integer> list), i.b(boolean bl), i.a(), i.a(boolean bl), i.b(), i.a(CRPHistoryDay cRPHistoryDay), k.a(CRPBreathingTrainingInfo cRPBreathingTrainingInfo), k1.c(), k1.a(boolean bl), k1.a(), k1.b(boolean bl), k1.b(), k1.a(byte by), o.a(CRPCalendarEventInfo cRPCalendarEventInfo), o.b(int n2), o.a(int n2), o.c(), o.a(boolean bl, int n2), o.b(), o.a(), q0.a(), r.c(), r.a(), r.b(), r.a(CRPCustomKeyInfo cRPCustomKeyInfo), s.a(CRPTrainingDayInfo cRPTrainingDayInfo), s.a(byte by), s.a(CRPDailyGoalsInfo object, byte by), u0.d(), u0.b(), u0.c(), u0.a(), y1.b(), y1.a(), y1.a(CRPStockInfo cRPStockInfo), y1.a(CRPStockPriceInfo cRPStockPriceInfo), y1.a(byte by), y1.a(byte[] byArray), z0.a(), z0.a(boolean bl), z0.a(byte by), z0.a(CRPQuickResponsesDetailInfo cRPQuickResponsesDetailInfo) | `q0()` –  | a; calendar event; stock; all new alarm; ... |  |
| `0xBA` | a2.g(), n0.a() | `f0()` – CRPJieliWatchFaceCallback.onWatchFaceInfo | jieli watch face info |  |
| `0xBB` | a.b(), a.a(CRPChatErrorCode cRPChatErrorCode), a.c(), a.a(String object), a.a(), a.a(CRPWatchFaceLayoutInfo cRPWatchFaceLayoutInfo), a.a(int n2, boolean bl), a.a(boolean bl, boolean bl2), a0.c(), a0.a(CRPNewDrinkWaterPeriodInfo cRPNewDrinkWaterPeriodInfo), a0.a(int n2), a0.b(), a0.b(int n2), a0.d(), a0.a(CRPWaterIntakeInfo cRPWaterIntakeInfo), a0.b(CRPWaterIntakeInfo cRPWaterIntakeInfo), a0.a(CRPWaterIntakeInfo.WaterIntakeType waterIntakeType, int n2), a0.e(), a0.a(List<CRPWaterIntakeInfo> object), b2.a(), b2.b(byte by), b2.a(CRPWorldClockInfo cRPWorldClockInfo), b2.a(byte by), b2.a(byte[] byArray), h1.a(boolean bl), h1.a(), o1.c(), t0.a(CRPMuslimTasbihSettingInfo cRPMuslimTasbihSettingInfo), t0.e(), t0.a(boolean n2, List<Integer> list), t0.c(), t0.b(boolean n2, List<Integer> list), t0.d(), t0.a(boolean bl, Map<CRPMuslimPrayerNotifcationType, Boolean> object2), t0.b(), t0.a(CRPMuslimPrayerCalculationInfo cRPMuslimPrayerCalculationInfo), t0.a(), t0.a(CRPMuslimLocationInfo object), v1.a(), v1.a(CRPChatErrorCode cRPChatErrorCode), v1.b(), v1.a(String object), v1.a(f object, byte[] byArray, byte by), v1.a(f object), w1.a(), w1.a(byte by), x1.a(Boolean bl), x1.a() | `r0()` –  | a; water intake; connect; world clock; ... |  |
| `0xBC` | h0.c(), h0.b(), h0.a(), h0.a(String object) | `s0()` –  | gomore e u i d; saved gomore key; support gomore; gomore key |  |
| `0xF1` | m.a() | `v()` – CRPBtAddressCallback.onAddress; payload: a.a | bt address | yes |
| `0xF2` | y0.d(), y0.b(), y0.a(), y0.c(), y0.b(byte by), y0.a(CRPContactInfo cRPContactInfo), y0.a(byte by) | `B0()` – cRPContactNumberSymbolCallback.onSupportSymbol; CRPContactConfigCallback.onContactConfig; CRPContactCountCallback.onContactCount; CRPContactListener.onSavedFail; CRPContactListener.onSavedSuccess | support quick contact; contact; contact avatar; contact count; ... |  |
| `0xF3` |  |  |  |  |
| `0xF4` | b.a() | `j()` – cRPA2DPConnectStateListener.onConnectState | a; a2 d p state; bond |  |
| `0xF5` | b.a(CRPA2DPConnectStateListener.A2DPConnectState a2DPConnectState) |  | a; a2 d p state; bond |  |
| `0xF7` |  | `q()` –  |  |  |
| `0xF8` | n.a() |  | bond |  |

## DFU / version subcommands (`0x5A`, `0x63`)

| Frame | Reply | Meaning |
| --- | --- | --- |
| `feea20065a00` | `MOYOUNG-V2` | platform name |
| `feea20065a01` | `MOY-HEO5-1.1.4` | firmware version |
| `feea20065a04` | `GR240DHL1.9` | UI/hardware version |
| `feea20065a08` | `00 00 08 00 56 31 2e 31` | FS `V1.1`, 512 KB free (little-endian, /1024) |
| `feea20085a020000` | `5a 02 00 01` | DFU status: state 0, type 1 |
| `feea20065a09` | echo | test mode |
| `feea20066300` | (no reply) | query HS DFU address (`0x63` [0]); `[1]` enables HS DFU |

## Notes

- `Verified` = the watch answered this opcode during a read-only probe (Session 9 or the 2026-12-20 extended probe).
- Extended probe (2026-12-20, MTU 247): answered `0x26` → `feea200526`, `0x2E` → `feea20062e01` (version 1), `0x37` → `feea204d37` + 72 zero bytes, `0x8C` → `feea20068c00` (temp unit Celsius). Silent: `0x57`, `0x71`, `0x72`, `0x73`, `0x75`, `0xBC`, `0xB8`, `0xAC`.
- `0x22` and `0x86` answered on-device but do not exist in this SDK version (newer firmware additions).
- `0x32` was previously called the "heartbeat"; it is the sleep-data sync request (`feea200532` = empty sleep sync).
- `0x7D`/`0x8D` display time, `0x7F` brightness, `0x94`/`0xA4` battery saving, `0x29` active watchface, `0x39` watchface layout, `0x84` supported watchfaces, `0xF1` BT MAC – all confirmed earlier and in the SDK.
- `0xBB` is the generic file-transfer opcode in the SDK; the watch's watchface upload path uses `0x74` + `0xFEE6` data + `0x19`/`0x29` (see `watchface_work/upload_watchface.py`).

## PC → Watch quick commands (`watch_send.py`)

| Preset | Frame | Effect |
| --- | --- | --- |
| `find` | `feea200561` | buzz/vibrate the watch |
| `display_time <s>` | `feea20067d <s>` | screen-on timeout |
| `brightness <n>` | `feea20067f <n>` | brightness level |
| `battery_saving on/off` | `feea200694 01/00` | battery saving |
| `watchface <n>` | `feea200619 <n>` | switch active watchface slot |
| `camera_enter` | `feea200566` | open camera shutter remote |
| `camera_exit` | `feea2006530e` | close camera remote |
| `calibrate` | `feea200552` | g-sensor calibration |
| `sync_time` | `feea200a31 <epoch BE> 08` | set clock (GMT+8 convention) |
| `bond_vibrate` | `feea2006530c` | post-bond vibration |
| `bt_mac` | `feea2006f100` | query BT MAC (verified: replies `feea200bf15b1936d807dc`) |
| `reset` | `feea20065102` | reboot watch |
| `shutdown` | `feea20065100` | power off |
| `user_mode` | `feea2007512500` | user mode |
| `raw <hex>` | – | send any frame |

## Watch-originated events (for `watch_remote.py`)

| Op | Payload | Event |
| --- | --- | --- |
| `0x35` | – | find-phone: `onFindPhone` / `onFindPhoneComplete` |
| `0x62` | – | find-phone start/stop ack |
| `0x81` / `0x82` | – | find-phone variants |
| `0x65` | call number string | incoming call number |
| `0x67` | `[id]` | phone/music operation via `CRPPhoneOperationListener.onOperationChange`: 0 play/pause, 1 previous, 2 next, 3 reject call, 4 vol up, 5 vol down, 6 play, 7 pause |
| `0xB5` | SOS info | SOS state / preset info |
| `0xF4` | state | A2DP (Classic BT audio) connect state |

_Generated from `com.crrepa.f` (107 builder methods) and `com.crrepa.m.a` (dispatcher)._

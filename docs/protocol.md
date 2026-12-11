# Nerf Laser Ops Pro – blaster Bluetooth LE protocol

Decoded from the original app (BlasterController in Assembly-CSharp.dll).
"Confirmed" = read in code. Parameter meanings marked (?) are inferred.

## GATT
| Role | UUID |
| --- | --- |
| Service | 073e1435-85d1-455c-97cd-0b8262f20eac |
| Notify (blaster → phone) | 073e1382-85d1-455c-97cd-0b8262f20eac |
| Write (phone → blaster) | 073e1383-85d1-455c-97cd-0b8262f20eac |

Client Characteristic Configuration descriptor 0x2902 is written to enable
notifications. Byte 0 of every message = code. Multi-byte numbers are big-endian
(the app takes BitConverter little-endian bytes and swaps them).

## Commands (write)
| Code | Name | Bytes |
| --- | --- | --- |
| 0x20 | RequestMACID | [0x20] |
| 0x33 | RequestTeam | [0x33] |
| 0x34 | RequestBlasterType | [0x34] |
| 0x35 | RequestBlasterAttributes | [0x35] |
| 0x36 | SetRawBlasterAttributes | 13 bytes, same layout as the 0x35 reply: [0x36, soundPack, maxAmmo, damage, reloadIdx, firingRateIdx, blasterType, maxHP, level, firstNameId, lastNameId, 0, disabledCooldown]. The original sends it WITHOUT 0x57 before every game (ProgressionManager.ApplyBlasterAttributes), and only saves (0x36 factory stats + 0x57) on level-up to store level/name. So 0x36 alone is expected to last until power-off (to verify). |
| 0x37 | PowerShotEnable | [0x37] |
| 0x38 | RequestHitPoints | [0x38] |
| 0x39 | SetHitPoints | [0x39, hp] |
| 0x3A | RequestAmmoLevel | [0x3A] |
| 0x3B | SetAmmoLevel | [0x3B, ammo] |
| 0x3C | SetBlasterRespawnTime | [0x3C, time] |
| 0x3D | SetTeam | [0x3D, team] team: 0 = red, 1 = blue, 2 = free-for-all (violet). Works mid-game (confirmed 2026-11-18). |
| 0x40 | RequestGameUpdate | [0x40] |
| 0x41 | StartGame | [0x41, delayMs_hi, delayMs_lo] delay = seconds × 1000 |
| 0x42 | EndGame | [0x42] |
| 0x43 | SetSoundPackage | [0x43, pack 0–4] |
| 0x44 | SetPlayerID | [0x44, id] |
| 0x46 | SetBlasterType | [0x46, type] (0 Pistol/AlphaPoint, 1 Rifle/DeltaBurst, 2 Sidearm, 3 Sniper, 4 Uzi) |
| 0x47 | RequestGameStatus | [0x47] |
| 0x48 | RequestPlayerId | [0x48] |
| 0x49 | SetPlayerAndTeam | [0x49, playerId, team] |
| 0x4A | GameSetup | 12 bytes, see below |
| 0x4B | RequestFirmwareVersion | [0x4B] |
| 0x4C | SetDisabledCooldownDuration | [0x4C, duration, increment, max] |
| 0x4D | SetBlasterDamageModifier | [0x4D, …] (?) |
| 0x4E | PlaySound | [0x4E, index, interrupting] (?) |
| 0x4F | ToggleDeviceSound | [0x4F, …] (?) |
| 0x50 | OverrideLED_Color | [0x50, colorIndex, seconds] (?) |
| 0x51 | RequestBatteryLevel | [0x51] |
| 0x53 | HealingModeEnable | [0x53] |
| 0x54 | RequestStatOnPlayer | [0x54, playerId] |
| 0x55 | RequestDamageModifier | [0x55] |
| 0x56 | ClearBlasterAttribute | [0x56] (writes to blaster, careful) |
| 0x57 | SaveBlasterAttribute | [0x57] (persists attributes, careful) |
| 0x58 | EngageBaseStationMode | [0x58] |
| 0x5A | SimulateHit | shooterId, shooterTeamId, damage, powerShot, healingShot (?) |
| 0x5B | SetToyVolume | [0x5B, level] level 0–31 (31 = default/loudest, 0 = silent; confirmed 2026-11-18). Original app resends it on every connect. |
| 0x5C | HealingModeDisable | [0x5C] |

### 0x4A GameSetup (12 bytes)
| Byte | Value | Original app source |
| --- | --- | --- |
| 0 | 0x4A | |
| 1 | disabled cooldown increment | GameConfigMP.DisabledCooldownIncrement (0) |
| 2 | disabled cooldown max | DisabledCooldownDurationMax (10) |
| 3 | max disabled count = lives | NbRevive if main blaster, else 255 (unlimited?) (?) |
| 4–5 | game duration, seconds | TotalTime minus elapsed countdown |
| 6–7 | health decrement start time | HealthDecrementStartTime (0 = off) |
| 8 | health decrement tick time | (0) |
| 9 | health decrement value | (0) |
| 10–11 | pre-game delay, ms | countdown seconds × 1000 |

Single player sends lives/cooldowns/health-drain as 0.

## Reports (notify)
| Code | Name | Bytes |
| --- | --- | --- |
| 0x30 | Hit received | [0x30, shooterTeam, shooterPlayerId, damage, newHP]; if shooterTeam == own team (and not FFA) it is a heal: HP += damage capped at max |
| 0x31 | Ammo changed | [0x31, ammo] |
| 0x32 | Shot fired | [0x32, ?, ammo] |
| 0x33 | Team | [0x33, team] |
| 0x34 | Blaster type | [0x34, type] |
| 0x35 | Attributes | [0x35, audioIndex, maxAmmo, damage, reloadTimeIdx, firingRateIdx, blasterType, maxHP, level, firstNameId, lastNameId, ?, disabledCooldown] |
| 0x38 | HP | [0x38, hp] |
| 0x3A | Ammo | [0x3A, ammo] |
| 0x3E | Disabled (eliminated) | [0x3E] – app starts a timer of disabledCooldown + 6 s |
| 0x3F | Reactivated | [0x3F] – HP and ammo back to max |
| 0x40 | Game update | [0x40, deathCount, ammo, hp] |
| 0x47 | Game status | [0x47, shotsFired_hi, shotsFired_lo] |
| 0x48 | Player ID | [0x48, id] |
| 0x49 | Trigger pulled | [0x49]; ammo 0 → "empty" event, else shotsFired++ |
| 0x4B | Firmware version | [0x4B, version] |
| 0x4D | Damage modifier | [0x4D, a, b] |
| 0x51 | Battery | [0x51, level_hi, level_lo] raw; AlphaPoint 550–829, DeltaBurst 566–843 |
| 0x52 | Reloaded | [0x52] |
| 0x54 | Stats on player | [0x54, shotsReceived_hi, shotsReceived_lo, timesDisabled, enemyPlayerId] |

## Observed on real hardware (2026-11-18, AlphaPoint, fw 0x0F)
- Advertises as name "NerfV", service 073e1435…, manufacturer id 0x1434 with
  payload [MAC reversed (6 bytes; last byte can differ from the BLE address,
  e.g. EF:37:… → ec), level, firstNameId, lastNameId, 00, 80, dd].
  Seen: FE:58:39:6B:9C:BE level 3 names 24/22; EF:37:22:11:79:B9 level 1 names 37/41.
  So level and name are readable from the scan without connecting.
- START MODES: holding the trigger while switching on = app mode (advertises,
  connectable). Simply switching on = standalone mode, no Bluetooth advertising
  at all (confirmed with a 30 s scan). Players must use trigger-held start.
- Write characteristic is write-without-response.
- Extra characteristics in the Laser Ops service, purpose unknown:
  073e0755/0756 (notify), 073e0757/0758 (write), 073e1440 (notify), 073e1441 (write).
- Service 00001530-1212-efde-1523-785feabcd123 = Nordic DFU (firmware update).
  NEVER write to it.
- Every request answered within ~60 ms. 0x35 reply matched the documented layout
  (stock AlphaPoint level 3: max ammo 10, damage 2, max HP 10, reload idx 2, rate idx 1).
- 0x40 reply is 12 bytes: 40 00 0a 0a 0a 0a 00 00 00 00 00 00 (bytes 4+ not decoded yet).
- 0x55 is answered with 0x4D [0, 0].
- Battery 834 when fully charged (above the app's 829 max for AlphaPoint).
- Outside a game, trigger pulls send only 0x49 (no 0x32 / ammo change).
  A blaster in app mode that is not in a game does not fire at all.
- Game test (0x49 1 0 → 0x4A 60 s, lives 255 → 0x41 0 0): no reply to 0x49/0x4A/0x41/0x42,
  but 0x33/0x48 then report team 0 / player 1. In game each pull sends 0x49 then
  0x32 [02, ammo]; byte1 = 2 = the blaster's damage (?). Ammo 10 → 5 after 5 shots.
- 0x40 reply layout guess: [40, deaths, ammo, hp, maxHP?, lives, 0…]. Byte 5 was 0x0a
  before setup and 0xff after 0x4A with lives 255.
- 0x47 after 5 shots = 00 05.
- 0x54 reply = [54, hits_hi, hits_lo, timesDisabled, playerId]; it also answers for
  ids nobody used (all zeros).
- 0x42 EndGame works: afterwards trigger pulls send only 0x49 (blaster stops firing).
  No reply to 0x42. Game timer from 0x4A also ends the game by itself (death-like sound).
- Reload button: 0x52, then 0x31 [maxAmmo] about 0.5 s later.
- Disconnect plays a distinct "strange" sound on the blaster.

### Two-blaster game, 2026-11-18 (tools/blaster.py game …), all confirmed
Setup per blaster: 0x49 [pid, team] → 0x4A (120 s, lives 3, cooldown max 10) → 0x41 00 00.
- Hit: 0x30 [shooterTeam, shooterPid, damage, newHP] arrives ~10 ms after the
  shooter's 0x32. Matched every real hit (B1 hit 4×, B2 hit 5×).
- Elimination at HP 0: 0x3E [01, 02] = [deaths so far?, lives left?] (3 lives, first death).
- Respawn 0x3F came 15.1 s after 0x3E: a 10-beep countdown (cooldown max 10) plus ~5 s.
- 0x40 = [40, deaths, ammo, hp, maxHP, livesLeft, 0×6]; B2 after one death: 01 0a 0a 0a 02.
- 0x47 shots fired counted correctly (5 and 4).
- 0x54 stats correct: B2 about player 1 = 5 hits, eliminated 1×; B1 about player 2 = 4 hits, 0×.
- Stats stay readable after 0x42.

### Disconnect test, 2026-11-18 (game … --drop B2), confirmed
- B2 disconnected on purpose and B1 lost range for real (owner walked away), both for ~90 s.
  Both kept playing offline: hits, deaths, respawns, shots and reloads were all counted.
  After reconnecting, 0x40 / 0x47 / 0x54 included everything that happened offline.
- 0x54 counters are CUMULATIVE since power-on: game setup/start does not reset them.
  Totals = previous game + this game exactly. The app must store a 0x54 baseline at
  game start and subtract it (or players power-cycle). 0x40 deaths/lives did reset.
- 0x3E [deathsThisGame, livesLeft] confirmed (second death: 02 01).
- A disconnected blaster could not be found again until back in range (Windows
  BleakDeviceNotFoundError while away); reconnecting needs no new setup, the game continues.
- On reconnect the blaster sent 0x47 (shots fired) on its own.
- The owner heard no disconnect sound during the game (the sound may only play outside a game).

## Progression in the original (code reading, 2026-11-24)
- Saved on the blaster: factory stats + level + name ids only. XP, points and upgrade stars live in the
  phone's save. Upgraded stats are applied in RAM via 0x36 before each game.
- Original in-game stats: ammo/damage/HP/cooldown from m_BlasterProgressionMatrix[type][stat][stars],
  reload from the same table, firing rate from m_FiringRateTable (3 = 250 ms for all types).
  Stat ids: 0 damage, 1 HP, 2 disabled cooldown, 3 ammo, 4 reload, 5 firing rate.
- Factory stats (m_FactoryBlasterStats, same stat order): AlphaPoint [2,10,10,10,2,1],
  DeltaBurst [1,10,10,18,2,0], Sidearm [2,10,10,7,2,1].

## Lookup tables
- Reload time index → ms: 0, 250, 500, 750, 1000, 1500, 2000, 2500, 3000, 4000, 5000
- Firing rate index → ms between shots: 1000, 500, 333, 250, 200

## Original start sequence (Base Station, from code reading)
Connect → subscribe notify → request attributes (0x35) → engage base station
mode (0x58) → set player and team (0x49) → game setup (0x4A) → start (0x41)
→ … → end game (0x42) → for each other player: request stats (0x54).
Order between 0x49/0x4A not fully traced; confirm in testing.

## Phone-to-phone (Base Station hosting, not needed for our app)
Host phone advertises its own GATT service 11111111-1111-1111-1111-11111111…
with characteristics 11113333-1111-1111-1111-111111111111 and
11114444-1111-1111-1111-111111111111 (HostingManager / RemoteServerController).

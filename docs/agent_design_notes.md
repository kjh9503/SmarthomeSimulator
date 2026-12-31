# Agent simulator: design notes and references

State: 2026-10-29, repo commit a1d0c42. Korean version: `docs/agent_design_notes.ko.md`. What was decided, why, what was checked, and the sources.
Marks: **[src]** taken from a source listed in References; **[assume]** our assumption, no source;
**[ours]** measured in our own runs (profile 063, Python, seed 63, 365 days of 2026, unless noted).

## 1. Purpose and framing

- The data set is a **controlled benchmark**: one simulated person per profile, one year of a smart home and a phone,
  with hidden patterns whose ground truth is known. It is not claimed to be "realistic life data".
- The method to be tested reads the raw phone log and outputs the person's patterns as **if-then rules**.
- Consequences for the design:
  - patterns and ordinary life must not differ in form (no log line that only patterns make, see 8);
  - realism matters where it changes how hard the patterns are to find; values should come from recent sources;
  - runs must be reproducible: same profile + same seed = same log (tested in `tests/test_port.py`).

## 2. Profile = list of rules

- A rule (`behaviours` entry): trigger -> conditions (all must hold) -> probability -> actions.
  `kind` is `pattern` (hidden, ground truth) or `routine` (ordinary life).
- Triggers: `time_window` (checked every minute, fires when the conditions turn true), `daily` (one random minute in
  a window), `rate` (perHour), `event` (home device report, phone event, person arrive/depart/wake/sleep, weather).
- Per-step options: `when` (step only if conditions hold), `probability`, `revert` (afterMinutes, byDevice = the person
  sets the device to switch itself off: air conditioner, purifier, TV), `{"choice": [...], "weights": [...]}` and `{min, max}` values drawn each time, `cookingMinutes`.
- The probability of a rule is one number. Variation by season or time of day is made by splitting rules (`months`,
  `days`, windows) or by conditions on weather / outdoor values / sensors (e.g. airing the window: Apr-Oct 0.35,
  Nov-Mar 0.12). Only window and balcony-door rules differ by month in 063.

## 3. Engine (agent runner, `smarthome_sim/agent.py`)

- Loop per minute: `sim.tick()` (world advances one minute), event rules for new happenings, scheduled items
  (reverts, delayed checks, morning check), time triggers, running tasks continue.
- The engine never writes simulator variables: it calls simulator functions per action (`home.command` -> `sim.run`,
  `home.record` -> `sim.set_value`, `person.moveRoom` -> `phone.move_room`, app control -> `phone.control_home`).
  Refusals (asleep, not at home, not in that room, driving) come from the simulator.
- A body action first moves the person to the device's room (`go_to`), so the log shows the occupancy change.
- One body task at a time; a task in a wait of 15 min or more can be interrupted; a daily rule is deferred at most 180 min.
- Actions inside a minute advance by 3-15 s each; phone app chains run at their own seconds (never before what
  already happened in that minute).

## 4. Off checks (`smarthome_sim/off_rules.json`) [assume, agreed with the user]

Before sleep, before leaving, and in the morning (within 60 min after waking) the person switches off what is on,
each with its own probability:

| Device | Bedtime | Leaving | Morning |
|---|---|---|---|
| light | 0.95 | 0.98 | 0.9 |
| lamp | 0.9 | 0.97 | 0.85 |
| tv, speaker | 0.95 | 0.99 | 0.9 |
| air purifier, heating, humidifier | 0.8 | 0.9 | 0.8 |
| cooling | 0.8 | 0.92 | 0.8 |
| window / balcony door Nov-Mar | 0.98 | 0.99 | 0.95 |
| window / balcony door Apr-Oct | 0.85 | 0.95 | 0.5 |

Stove and oven: cooking time is drawn (063: lognormal median 15 min, sigma 0.6; breakfast median 6, sigma 0.5) and the
off is scheduled; device auto-off after 240 min (stove) and 720 min (oven) as a last guard. [assume]

## 5. Household appliances (prompt `pipeline/prompt_agent_profile.md`)

Every house variant has every device type; whether a person uses one is decided by the rules. Groups:

| Group | Devices | Rule | Source |
|---|---|---|---|
| A everyone uses, guarded by conditions | cooling, heating, washer, light, lock/door | must be written | air conditioner 98% of households [src Gallup 2025]; drum washer 66% + top-loader 35% [src Gallup 2023] |
| B everyone owns, frequency varies | tv, stove, curtain, window, lamp | as the persona | TV 99% [src Gallup 2023] |
| C owned by some | air purifier 66%, humidifier 39%, dryer 35%, dishwasher 24%, oven 21%, AI speaker 18%, robot vacuum 15% | only if owned | [src Gallup 2023, 2025] |
| D not operated | sensors, router, doorbell, smoke alarm | none | |

Thresholds: cooling on at 26-28 C (default 27), heating on at 18-20 C (default 19) [assume]. Test with 063 + these
rules [ours]: 28/18 C gave cooling on 8 days a year; 27/19 C gave cooling 26 days (Jul-Aug only), heating 107 days,
washer 45 days. Open: summer indoor temperatures in the simulator may be low (Aug living room max 28.8 C without
cooling); sleeping with cooling on conflicts with the bedtime off check.

## 6. Repeated operations on one device

- No minimum interval per device in the engine. Most short on->off pairs come from one rule (hall light, cooking),
  as the rule means. Collisions between paths were all "switch on / open -> soon leaving or sleeping -> the off check
  switches it off" [ours].
- (a) second action too soon: not seen on its own in 063; on hold. (b) switching on just before leaving or sleep:
  **solved 2026-10-29** by "a person does not switch on what they are about to leave" (agent.py `leaving_soon`):
  before switching on / opening, the engine looks at today's planned departures and sleep (the minutes of daily
  rules, drawn now in the same way if not drawn yet, and running tasks); if one comes within the device's minimum
  time the step is skipped, for patterns and routines alike. Minimum times [assume]: window / balcony door 10 min,
  heating / cooling 30, TV / purifier / humidifier 20; lights, lamps, stove not limited. Result [ours, 063 + appliance
  rules, one year]: on and then off by a check sooner than the minimum 19 -> 0; 132 steps skipped (heating 72, TV 27,
  cooling 13, window 17, pattern p63_a 3).
- Event rules: once the event has happened and its delay is drawn, that time is used too (`eventCheck` items in
  `scheduled`, 2026-11-03); departures and sleep from events that have not happened yet cannot be known. Rerun
  [ours, same test profile, one year, 2026-11-03]: 0 short on->off by a check. The one case of the run before
  (12-25 23:29 heating -> 23:48 bedtime check; sleep from the arrive-home event rule `r_bedtime_late`) did not recur
  because the day went differently; not checked whether `eventCheck` would have stopped it.
- Fixed 2026-11-04: planned rules were counted without their conditions [ours, 063, one year: all 10 skips of p63_a
  were wrong]: 6 were "back home from the library / outside" rules (`r_library_home`, `r_weekend_back`) counted as a
  departure while the person was at home, 4 were `r_bedtime_late` (condition 23:30-03:00) counted as sleep at 22:xx.
  Now a planned rule's conditions are judged at its minute (place, devices etc. as now) and travel home is not a
  departure. p63_a skips 10 -> 0; the test profile still has 0 short on->off by a check. Left: a planned rule with
  `probability` < 1 still counts as certain.
- Wrong-skip check (2026-11-04): every skip is recorded and checked: did the person leave home (the trip's start) or
  fall asleep (seen up to a minute late, so one minute of grace) within the device's minimum time? `plan_skips.jsonl`
  (one skip a line, `wrong`) and `planSkips` in the summary (by kind of source). Result [ours, one year]: 063 2 wrong of
  11, test profile 5 wrong of 87; all wrong ones came from daily rules with probability < 1 (`r_to_campus` 0.92,
  `r_weekend_out`, `r_sunday_run`).
- Fixed 2026-11-04 (agreed (a)): daily rules and delayed event rules draw whether they will be followed
  (`probability`) when their minute is drawn, and use that decision when they run; plans leave out rules decided "not
  followed". Result [ours, one year]: wrong skips 063 0 of 13, test profile 0 of 69; follow rates match the
  probabilities (`r_to_campus` 0.92 -> 0.91, `r_weekend_out` 0.55 -> 0.52 / 0.61, `r_sunday_run` 0.4 -> 0.39 / 0.47);
  still 0 short on->off by a check in the test profile. The random order changed: the same seed gives a different year.
- **keepOn** (2026-11-03): a switch-on meant to stay on while away or asleep (e.g. cooling before leaving on a hot day)
  carries `"keepOn": true`. Engine: not skipped by the rule above; the leaving and bedtime checks leave that device on
  (the morning check does not); cleared on arriving home or waking. Prompt: so that keepOn is not a hint for patterns,
  when a pattern uses keepOn one routine must use it too (decoy rule). `check_profile.py` warns when a rule switches on
  without keepOn and a departure or sleep follows in the same rule, or the rule starts on a depart / fall-asleep event.
  Test [ours, July, 2 weeks]: without keepOn, cooling just before leaving skipped 9 times; with it, cooling stayed on
  (keptOn 10) and the bedtime check switched it off after the return.
- Ground truth: a run of a pattern whose actions were all skipped by this rule (nothing in the log) is counted as not
  followed (`notFollowed`, of these `notFollowedPlan`).
- Very short uses made by the profile's own distributions (left tail of cooking time): almost none in 063 (shortest
  cooking 2.6 min). No engine rule; to be measured over many LLM-written profiles (on hold).

## 7. Steps before an operation

Two criteria (agreed): (1) make a preceding step only if it leaves a log line; (2) if there is only one way to do it,
the engine adds it automatically (no probability); if there are several ways, the profile chooses with a probability.

| Operation | Preceding step (log line) | Ways | Decision |
|---|---|---|---|
| home device from the app | SmartThings in front | one | automatic, **done** (section 11, app tasks) |
| calendar add / change / delete | Calendar in front | one (other apps not considered) | automatic, **done** |
| outgoing call / SMS / photo | Phone / Messages / Camera in front | one | automatic, **done** |
| health entry, exercise, music play/pause | app in front or none (device, watch, earbuds, notification) | several | probability (not built) |
| screenshot, clipboard | some app in front | | the app in front, else a random installed one, **done** |
| install / uninstall | | | left out (not in any pattern) |
| hand operation at home | person in that room (occupancy) | one | done (`go_to`) |
| leaving / arriving | front door, lock | one | done |

Found before this rule existed [ours]: in 063 the app control of the air purifier by routines (25) and the leaving
check (3) had no SmartThings app line, while the pattern opened the app: a log no real phone can make, and a cue
that only patterns produce.

## 8. Benchmark validity

Expected reviewer points [assume, predicted]: circularity (the method finds what the generator encoded), generator
artifacts usable as shortcuts, hand-set probabilities without real data, independence of rules, no change over the
year, little diversity of LLM-written profiles, no transfer to real logs. The related work AgentSense (AAAI) showed
usefulness by training on generated data and testing on 5 real HAR data sets [src].

Checked so far [ours, `tools/pattern_only_lines.py`]:
- line kinds made only by the pattern in 063: purifier 60% by app, purifier 0% by device timer, SmartThings app opened;
- the pattern's action always came within the same minute as its last condition turned true (26 of 26 evenings:
  21:00 window start 19, PM2.5 crossing 3, window closed 1, arriving home 3) because `time_window` fires on the edge.
After app tasks [ours, 063, one year, run before 2026-11-03]: all 58 app controls happen inside SmartThings (0
outside); SmartThings foreground lines are pattern 25 / other 33, so no longer pattern-only. Still pattern-only:
purifier 60% by app, purifier 0% by device timer, the sequence kind "bedtime, purifier on for 10-30 min" (2 cases).
Agreed to be problems; not fixed yet: immediate response timing, pattern-only values.

### Ground truth file `ground_truth.jsonl` (agreed 2026-11-03)
- The answer is what the engine recorded while running, not the LLM-written pattern JSON: the engine does not run
  the pattern's actions as written (app steps merged, `wait` dropped, switch-on skipped before leaving or sleep, no
  opening of an app already in front), and the LLM may write steps the source text does not have (063's `wait 0-1 min`).
- One line per run of a `kind: pattern` behaviour whose conditions were true: `outcome` followed / not_followed
  (probability) / not_followed_plan (leaving or sleep soon) / unfinished (running at the end of the year); `if`: the
  trigger and each condition with the value seen then (`observed`; the engine judges conditions as written, so `if`
  equals the JSON); `then`: the steps the person did (result done / no_change) with time and arguments: app opening
  included (absent when the app was already in front), app closing, screen and `wait` left out. A person revert
  belongs to the same line (2026-11-04): the line is written when the revert ran or was dropped; `reverts` holds the
  planned time and result (done / not_followed with a reason: `off_check:bedtime` when the check switched it off first,
  or a refusal), and the app opening and switch-off it did are added to `then`.
- Device timers (`byDevice`) were not used from 2026-11-04 to 2026-12-28 (off reservations, section 12): no device had a timer with a SmartThings definition yet. p63_a
  "for 30 minutes": the person switches it off from the phone 25-35 minutes later (uniform [assume]). Prompts, schema
  and `check_profile.py` (warning) updated. Person reverts now run at their planned second (before: next minute, 0 s).
- Check [ours, 063, one year, 2026-11-04]: 31 lines (followed 28, not_followed 3); all 28 followed runs have then =
  open app -> 60% -> open app -> 0%, 26.2-35.3 min from on to off. A test (063 with window 23:00-23:30, 120 days) showed
  a bedtime check switching it off first, recorded as not_followed, `off_check:bedtime` (1 case, run before the
  condition fix).
- Check [ours, 063, one year]: 31 lines (followed 23, not_followed 4, not_followed_plan 4), as in the summary; all 46
  `then` steps match a log line at the same time (SmartThings FOREGROUND, purifier line); SmartThings was never already
  in front that year. Log line count unchanged by the recording (431,761).

## 9. Android Emulator (decided: not used)

See `docs/android_emulator_review.md`. In short: the agent still has to open apps (it moves complexity, not removes
it); more than half of the log (home copies, health, activity, Wi-Fi per place) would still be ours; no clock setter in
the console; real time; runs not reproducible; KVM needed; real apps need accounts.

## 10. Apps

- Base apps (every persona, 16): KakaoTalk, Chrome, YouTube, Spotify (music, podcasts), Instagram, Google Maps,
  SmartThings (home devices, laundry), Calendar, Phone, Messages, Camera, Samsung Health, Samsung Notes, Clock,
  Reminder (tasks), Weather. Preinstalled Samsung/Google apps on a Korean Galaxy (Z Fold7 list) [src Samsung];
  most used apps in Korea: KakaoTalk, YouTube, Naver, Coupang, Naver Map, Instagram by monthly users [src WiseApp 2024].
- Extra apps (only if the profile uses them): Coupang, Coupang Eats, NAVER (news), Millie (e-books), Kakao T.
- App kinds needed by the raw patterns (user's list): commute, e-book, laundry, music, note, podcast, news, shopping,
  task, video. Music: Spotify (YouTube Music has the largest share in Korea, 42%, Spotify 14% [src WiseApp 2025-04]).
- Fixed uid and data rate per app; new data rates are estimates [assume]. Package names checked where marked in the
  commit history (sysapps, Apptopia, WebCatalog); Coupang's main package inferred from Coupang Eats'.

## 11. Phone use and screen model

Engine:
- `phone.useApps`: first app from `first`, then with probability `continue` another app from `next`, each for a
  lognormal number of seconds (cut at 3600 s); with probability `check.share` the use is one app for a few seconds.
- Screen: on when a phone use starts (apps, app control, calendar, outgoing calls/SMS, photos, ...); after the use it
  goes off by hand within 1-3 s (probability `manualScreenOff`) or after `screenTimeoutSeconds`; an app in front goes
  to the background when the screen goes off.
- Glances: screen on without apps, off after a lognormal time (median 56 s, mean 88 s [src Hintze 2014]); the rate
  uses yesterday's idle waking minutes so that `glancesPerDay` is the real count.
- Day-to-day: each day the rate of the phone-use rules is multiplied by a lognormal factor (mean 1, `dailySigma`).
- App tasks (2026-11-03; user decision (1): the agent, not the simulator, opens and closes apps): an operation that
  needs an app (home device from the app, calendar, outgoing call, SMS, photo, `phone.appNotice`) is open app -> task
  -> close app, with one distribution for patterns and routines alike (agreed (a)). Written open (+wait) / task /
  (wait) / close steps in a profile are merged into the task at load (`merge_app_steps`). Time in the app (lognormal,
  cut at 600 s):

| Kind | Apps | Median | sigma | Min | Source |
|---|---|---|---|---|---|
| tap | SmartThings, Camera, others | 12 s | 1.56 | 3 s | weather-app use 33% / 67% quantiles 6 s / 23 s [src Tian 2021]; borrowed, no home-app data [assume] |
| input | Notes, Reminder, Calendar, Messages, KakaoTalk | 30 s | 0.7 | 5 s | PDA appointment entry 37.7 s [src Starner 2004]; phone typing 36.2 wpm [src Palin 2019] |

  The tap distribution has a long tail (sigma 1.56): 90% under about 88 s, 99% under about 450 s [computed]. SmartThings
  times seen in the year run: 4 s, 112 s, 599 s [ours].

Per person (`pipeline/sample_phone_person.py`): the LLM chooses `phoneUseLevel` (light / medium / heavy = lower,
middle, upper third) and the relative rules; the script draws the numbers and rescales the rules.

| Value | Distribution | Source |
|---|---|---|
| unlocks per hour | lognormal median 1.71, IQR 1.10-2.49 (sigma 0.606); day = x24 | [src Winbush 2025] |
| app minutes per hour | lognormal median 15.16, IQR 10.8-20.6 (sigma 0.479) | [src Winbush 2025] |
| share of quick checks | uniform 0.25-0.55; check time lognormal median 10 s, sigma 0.8 | [assume]; 41% of sessions under 40 s [src arXiv 2609.24477] |
| apps per use | `continue` 0.32 -> 68 / 22 / 7 % | [src Bohmer 2011: 68.2 / 19.5 / 6.6 %] |
| first app | messenger in about half of uses | [src Bohmer 2011: communication 49.6%] |
| manual screen-off | beta(4.5, 0.5), mean 0.9 | [assume]; people differ [src Hintze 2014] |
| glances per day | lognormal median 22, sigma 0.90 | [src Hintze 2014: median 22, mean 33] |
| screen time-out | 15 s 10%, 30 s 50%, 60 s 20%, 120 s 10%, 300 s 7%, 600 s 3% | [assume]; default 30 s [src Samsung] |
| day-to-day sigma | uniform 0.15-0.55 | [src Appiah 2026: within-person CV 16-60%, mostly > 25%] |

Checks against Korea [src]: app time 5.2 h a day (data.ai, Q1 2022); KakaoTalk about 52 opens and 22 min a day,
YouTube about 80 min a day per user (WiseApp 2025; our division of totals by monthly users).

Results [ours, after commit a1d0c42; target in brackets]:

| Level | Uses a day | App minutes a day | Uses under 40 s | Day-to-day CV of uses | KakaoTalk opens |
|---|---|---|---|---|---|
| light | 16.3 (17) | 146 (155) | 47.7% | 0.30 | 10.7 |
| medium | 33.9 (35) | 298 (311) | 46.6% | 0.22 | 22.8 |
| heavy (063) | 57.6 (60) | 453 (468) | 46.8% | 0.19 | 38.7 |

Known gaps: one-app uses about 83% (Bohmer 68.2%; left as is, agreed); uses under 5 s about 9% (Bohmer 49.8% of
chains, 2011); app time 94-97% of target.

Log size [ours, background lines fixed at 500 a day]: phone log 359,464 lines a year before the screen model; 063 heavy
437,281 (+22%, about 80,000 phone-use lines); light 361,495; medium 394,979. File 151.8 MB -> 185.2 MB (heavy).

## 12. Environment checks (simulator side)

- House and room areas (2026-11-04) [src: MOLIT statistics (stat.molit.go.kr) housing survey, ranges given by the user,
  original not checked]: 2room living+kitchen 18-22, master 11-13, small 7-9, other 8-10 m2; 3room 25-35, 12-14, 9-11,
  7-9, other 10-15; 4room 35-45, 14-16, 10-12, 9-11, 6-8, other 15-22. Each house takes the same position in every range
  (where its floor area lies in the range sum); the house area becomes that sum: 2room 54 / 49 / 54, 3room 84 / 84 / 74,
  4room 114 / 101 / 114 m2. Living / kitchen / dining split as before. Bathrooms: 3room and 4room have two (`bathroom`,
  `master_bathroom`), 4.3 / 2.6 m2 at 84 m2 scaled with the house area; 2room one. Both bathrooms have the same devices.
  Laundry, closet, hallway, entryway share the rest of "other" as before.
- Air conditioning (2026-11-04): system units in the living room and every room, kitchen only in 4room; none in the
  dining room, hallway or 2room / 3room kitchen (open to the living room, cooled by its unit).
- Speaker device removed (2026-11-04).
- Air between rooms (2026-11-04, house.py `CONNECTIONS`, `exchange`): before, each room mixed toward the house mean
  at 4% / 0.5% a minute (open plan / other), temperature not mixed (no source). Now joined rooms swap air in m3/min, the
  same air carrying heat, moisture, PM2.5 and CO2; no heat through walls (agreed). Joins [assume, flat-type layout]:
  see CONNECTIONS. Flow: open door and open plan Q = Cd/3 W H sqrt(g H dT/T) [src Brown & Solvason 1962] with
  Cd = 0.0835 (dT/T)^-0.313 [src Riffat 1989, measured through a doorway between floors], dT held at 0.5-13 K [src
  Lidwell 1977: no fall to zero]; door 0.9 x 2.1 m; open widths [assume] living-kitchen / living-dining 3 m,
  kitchen-dining 2 m, living-hallway / hallway-entryway / living-entryway 1.2 m, height 2.3 m; closed door 0.1 m3/h
  [src NIST 2017: undercut, yearly mean 0.12 m3/h]. Each pair is solved with an exact exponential decay (no overshoot).
  Door rule (agreed): a room's unit switched on at home closes its door (stays closed when the person leaves); switched on
  from outside by the app leaves it open; switched off opens it. Bathrooms, closet, laundry: always closed.
  Check [ours, Aug, 3room-A, 4 h]: only room1 cooled to 24 C, door closed -> room1 24.0 C, living room / room2 / kitchen
  stay 27.4 C. Switched on from outside (door open) -> living 25.5, room2 26.3 C. Living room cooled -> kitchen / dining
  24.2 C, open room1 24.9 C. Year (test profile): kitchen / dining median 25.1 / 25.2 C while the living room cools.
  RH while cooling is still high (living median 74%, max 90%): the unit's dehumidifying (next step).
- Cooling (2026-11-04/05): Korean home system air conditioning specs; see house.py AC_* comments (2.3 kW rooms and 4room
  kitchen, living 3.2 / 7.2 / 7.2 kW; airflow proportional to 2.3 kW [assume]; inverter 0.34-1.61 [assume, from a 2.3 kW
  single unit]; fan follows output [assume]; ideal coil, saturated outlet below the dew point).
- Room heat (2026-11-05): ISO 13790 5R1C per room instead of the relaxation to a "free indoor temperature" (no source;
  room1 1.0 W/K to outside). Values and sources in house.py PHYS["envelope"]: wall 0.170, window 1.0 W/m2K [src design
  standard, central 2], ACH50 3.51 [src Yoon 2013] / 20 [src Persily; Sherman N ~ 20], heavy 260 kJ/m2K, mass area 3x
  [src ISO 13790 via Modelica]. [assume]: window share 40/25/15%, wall length sqrt(area), SHGC 0.5, 110 lux per W/m2,
  curtain shading as for light, internal gains (person 65 W and light 10 W/m2 [src Kim & Byun 2008], TV 100, stove 2000,
  oven 2000, dryer 300, washer 150, dishwasher 300 W). No heat to the neighbours. The 15 C floor is gone. Heat mode is a
  stand-in until floor heating (rated kW into the air, no source).
  Check [ours]: Aug 3room-A 4 h at 24 C: living 71 -> 40%, room1 -> 52% (no rise at start); 16 C living 26%. Year (test
  profile): RH while cooling living median 49% (p10-p90 35-69), room1 53%; living room with the unit off median Jan 18.0,
  May 26.5, Aug 27.4, Oct 24.7 C; stove on for 240 min: kitchen 35.7 C in Aug (gains to check); Jan room1 with nothing on
  15.0 -> 10.5 C in 72 h. Wrong skips 14 of 166, all daily bedtime / departures that came late (deferred; not a problem).
- Physics test: compared with the Python simulator's own output (`tests/fixtures/physics_ref.json`), no longer the
  browser version; rewrite it after an intended physics change with `python3 tests/test_port.py --write-reference`.
  The browser version is not maintained until the user asks.

- Device definitions moved to SmartThings standard capabilities (2026-11-04). Checked against the 328 standard
  capabilities in Flobul/smartthings-capabilities (definitions fetched from the SmartThings API with the CLI, 2026-05),
  names only. Before: 37 of 48 standard names, 11 not in any definition, no Samsung extension.
  - Washer, dryer, dishwasher: `cycleState`, `remainingTime` -> `washerOperatingState` / `dryerOperatingState` /
    `dishwasherOperatingState` (live): `machineState` stop / run / pause, job state wash -> finish (dryer drying ->
    finished; agreed: these two only), `completionTime` set at start. Start = `mode.setMode(course)` then
    `setMachineState ["run"]`. The remaining-time lines every 5 min are gone.
  - Dropped (no standard definition): dryer `errorCode` and its alert, dryer timeDry course, dishwasher `startHeatedDry`.
  - Dryer time: delicate 80 + 0-20 min uniform [assume, no data]; normal course by the person's load shares (profile
    `dryerLoad`, chosen by the LLM from the persona, no data): small 60-100 min uniform [assume] / standard 100 min /
    large 100 + 16-50 min triangular, mode 16 [src Samsung service: 9 kg dryer standard 1 h 40 min for 4 kg, shorter when
    small, +16-50 min near the end when large].
  - Oven: `preheat` -> `ovenOperatingState` (`machineState` ready / running, `ovenJobState` ready / preheat / cooking);
    the preheat alert fires on preheat -> cooking.
  - Still without a real definition: speaker `connection`, router `connectedDevices` (humidifier: done 2026-12-28)
    (closest `wifiMeshRouter`, deprecated).
  - Check [ours, one year]: 063 dishwasher 36 runs, all run -> wash -> finish -> stop, 119-120 min, 36 alerts. Dryer test
    (test profile + dry-after-wash rule, `dryerLoad` 0.3 / 0.4 / 0.3): dryer 45 runs 71-142 min, washer 50 runs 29-90 min.
    `tests/test_port.py` passes (the JS dryer used the old 60-minute command, so the test pins the dryer to 60 min).
  - Not changed: the browser JS simulator and `tools/physics_script.json`. `vocabulary.json` (normally extracted from the
    JS) was edited from the Python device spec.

- Heating energy vs measured (2026-11-18). Lee et al. 2014 (104.6-107.7 kWh/m2 a) is heating plus hot water ("not
  separated") in flats built 1991-2008. Seoul end-use metering (Jin et al. 2019): heating 83.5, hot water 24.8 kWh/m2 a,
  so heating alone in Lee's figure is about 81. 063 with older U-values (wall 0.47, window 3.84): 72.9; plus 0.5 air
  changes/h: 79.5 [ours, one year]. So the gap is mostly the envelope standard and the hot water. Neighbours at 22 C are
  not the cause: 063 heats above 23 C and loses heat to them (-5.0); without them 21.7. (2026-11-26: the neighbours are now 20.0 C in winter, measured; see
  "Neighbours above and below".) No measured figure found for flats
  built to the 2018+ standard. Heating-season balance (063, kWh/m2): windows -17.6, ventilation/infiltration -10.9,
  floor heating downwards -5.2, neighbours -5.0, walls -4.1, sun +9.8, internal +4.5, floor heating 29.2.
- Sun on windows (2026-11-20). Before: daylight (clear noon 25,000 lux x sin altitude) / 110 x an azimuth factor
  (0.35-1); horizontal irradiation was 26% of Seoul measurements (0.87 vs 3.33 kWh/m2 a day) and the sun height was
  ignored (south windows got too much in summer, too little in winter). Now `weather.solar_at`: sun position (Spencer
  1971), Haurwitz (1945) clear sky x weather factor (clear 1, cloudy 0.4, rain 0.15, snow 0.2) x monthly calibration
  (`SOLAR_CAL` 0.77-1.06, `tools/calibrate_solar.py`, years 2024-2028 fitted to Seoul 1982-2009 monthly means, Jo et al.
  2011), Erbs (1982) beam/diffuse split, vertical window = beam x cos(incidence) + diffuse x 0.5 + horizontal x 0.2 x 0.5
  [assume isotropic sky, albedo 0.2]. Daylight lux and indoor illuminance unchanged (heat only).
  - Check [ours, one year, 063]: heating 45.2 -> 17.5 kWh/m2 a; January living room hourly median 23.5 C. Jul-Aug living
    room 39.2 C (10-90%: 37.2-41.5): no cooling, windows nearly always shut, no balcony shade (the balcony is only an
    outdoor space). Balconies: all expanded (agreed 2026-11-20: no shade; summer sun is handled by window,
    curtain and cooling habits; no figure found for the share of expanded flats). Next: window and cooling habits.
- Cooling and window habits (agreed 2026-11-20, per person like heating and ventilation). The LLM writes `coolingRanges`
  (uses, switch-on temperature, setpoint, bedtime / leaving keep or off, unused rooms) and `windowRanges` (opens hot rooms,
  opening temperature, sleeps with it open, airings a day 0/1/2, airing minutes, winter airing minutes);
  `pipeline/sample_cooling_person.py` / `sample_window_person.py` draw them. Engine (`cooling_*`, `window_*`, `airing_*`):
  awake at home, the room the person is in is cooled once it reaches the switch-on temperature (its window closed first;
  kitchen / dining / hallway / entryway use the living room unit, a 4-room kitchen its own); a hot room's window is opened
  when outdoor air is at least 1 C cooler and closed 2 C below the opening temperature, when outdoor air is hotter or for
  cooling (only windows the habit opened); every window is closed for rain or snow; airing: the living room window at
  9-11 and/or 17-19, usual minutes x 0.7-1.3. At bedtime / leaving the habits decide cooling units and windows (the off
  rules for them are not used); at bedtime a window may stay open on a warm dry night when the room is warmer than
  outdoors. Figures: switch-on 29.8 C, switch-off 27.3 C on average (Chun & Bae 2005, Seoul flats); cooled rooms 25.2 C
  (Yun et al. 2020); airing once a day 49.7%, twice 30.7%, under 20 min 43.0%, 20-40 min 39.6%, mornings 9-11 55.8%,
  evenings 17-19 33.4% (Lee 2010, spring survey of 154 flats); winter: 75% 1-2 times a day under 10 min (Cho & Choi
  2013). No data for bedtime / leaving habits, opening for heat, sleeping with the window open (LLM's choice).
  - Check [ours, one year]: 063 (drew no cooling, opens at 26 C, sleeps with it open, airs twice a day): Jul-Aug living
    room hourly median 33.5 C (10-90%: 31.5-35.8), its window open 860 of 1488 h, heating 20.8 kWh/m2. Same person with
    a cooling habit (on at 30 C to 27 C, kept on at night, off when leaving): 28.3 C (26.7-30.2), 121 switch-ons. Outdoor
    hourly median 25.6 C. Measured (Yun et al. 2020): summer indoor 26.6 vs outdoor 23.6, cooling off 26.9 vs 23.3. That
    063 stays +7.9 C with the window open 58% of the time looks due to the open-window airflow (`windowOpen` large 0.04
    per min = 2.4/h, no source) and windows shut while the flat is empty in the day; to check.
- Open windows (2026-11-20). Before: fixed rates (large 0.04 per min = 2.4/h, medium 1.8, small 1.2; no source) x a wind
  factor. Now single-sided flow, De Gids & Phaff (1982), the basis of EN 16798-7: Q = 1/2 A sqrt(0.001 U10^2 + 0.0035 h dT
  + 0.01); A = half the glass (one sash of a sliding pair; "half the window", Cho & Choi 2013), h = 2.1 / 1.5 / 1.0 m for
  large / medium / small [assume]; the balcony door counts as the living room's large window; capped at 0.8 of the room
  air a minute. PM2.5 and CO2 exchange use the same rate (CO2 was a fixed 0.05 per min). Example: living room, half
  open, 2.3 m/s, 5 C difference -> about 36/h. Measured: Beijing bedroom, windows open more than 3 cm, 0.89-2.31/h
  seasonal means (Liu et al. 2022; opening width not recorded).
  - A window opened for heat stays open at least 60 min and closes 4 C below the opening temperature (with 2 C the 063
    living room window opened 5,575 times a year, every few minutes; no data, chosen to stop that).
  - Check [ours, one year, 063: no cooling, opens at 26 C]: Jul-Aug living room hourly median 26.6 C (10-90%: 24.1-28.9),
    room1 27.3, room3 28.2; outdoor 25.6. Living room window opened 98 times in Jul-Aug (1.6 a day), open 792 of 1488 h.
    January living room 23.8 C; heating 29.5 kWh/m2 (more airing loss). Measured (Yun et al. 2020, whole summer):
    indoor 26.6, outdoor 23.6.
- Stove and range hood (2026-11-21; the gas range was replaced by an induction hob on 2026-12-31). While the stove is on: one large burner at full flame [assume], 4.07 kW (Rinnai
  RBR-S3000, city gas, seller's table; Danawa gives 8.84 kW in all, not resolved) x 0.30 sensible = 1.22 kW, x 0.20
  latent = 0.81 kW as water vapour (about 1.2 kg/h) (Building America gas range fractions). Before: 2000 W sensible, no
  vapour. The range hood has no SmartThings capability (effect only): each cooking it runs with the person's share
  (`hoodRanges.useShare`, `pipeline/sample_hood_person.py`; no usage survey found, LLM's choice), until the stove is off:
  0.018 m3/s exhaust (stage 1, one Korean flat measured, Lee, Jeong & Kang 2017) made up by outdoor air, 85% of the
  cooking PM2.5 removed (80-90%, Lee 2016).
  - Check: Aug 5 18:00, closed flat starting 30.8 C, 240 min: kitchen 34.0 at 10 min, 35.3 C at 180 min, RH 62 -> 88%;
    with the hood 34.6 C, 85%. Before (2000 W, start 28.9 C): +5.0 K at 10 min, 36.1 C at 180 min. 063 one year (share
    0.55): hood on 131 of 244 cookings; kitchen temperature report lines max 35.1 -> 33.0 C, median 23.9 C.
- Indoor moisture (2026-11-21). The fixed +3 hPa over outdoor air (`moistureOffset`, no source) is gone; physical sources:
  a person 52 g/h (family of 4: 0.44 pint/h, Minnesota 1988 table; 1.25 L a day, Quirouette, NRC Canada; was about
  2.5 g/h for a 10 m2 room), a shower 0.24 kg per 5 min = 48 g/min (same table), indoor laundry drying 2.2-2.9 kg a load
  (same table) released evenly over 8-12 h [assume the hours]. Shower habit: the LLM's `showerRanges` (0/1/2 a day,
  morning / evening, minutes) -> `pipeline/sample_shower_person.py` -> engine-made routines (bathroom, light on,
  `person.shower`, light off; morning 3-20 min after waking, evening 21-23). Laundry (revised 2026-11-21, agreed: a per-person
  share): 5-40 min after a wash ends [assume], once home and awake, the person starts the dryer by hand (logged) with
  the share `laundryRanges.dryerShare` (`pipeline/sample_laundry_person.py`; 0 without a dryer), else hangs it on a rack in
  the laundry room (else the living room); a dryer a rule started meanwhile counts as the dryer. Washing itself is a habit too (agreed
  2026-11-21): from `laundryRanges.washesPerWeek` (whole) and `weekendShare` the engine makes two routines (weekend 09-12
  with probability n x share / 2, weekday 19-22 with n x (1 - share) / 5; to the laundry room, washer on by hand). More
  than half of 20-50 year olds wash once every two days (Laundrygo "2022 Korean Laundry Report", Aju News 2022-08-18; a
  laundry service's survey). Times of day: no data.
  - Check [ours, one year, 063: 2 a week, weekend 0.55, dryer 0.65]: 57 washes (about 1.1 a week; skipped when not home
    then), 36 dryer, 21 rack. January living room 13% (11-16). Rack and shower write
  no line of their own (seen in the humidity sensors). Korean dryer ownership 12% (2020) -> 35% (2023) (Gallup Korea,
  Herald Economy 2025-11-18).
  - Check [ours, one year, 063]: January living room hourly median 21% -> 13% (10-90%: 10-18), bathroom 18% (up to 56%
    in showers), July living room 69%. 364 showers. No washes: the 063 profile has no laundry behaviour. With the
    ventilation unit off: 16%. Measured winter means: 36.6% (households 19.5-58.5%, Choi & Jung 2008), 40-60% (Kim et
    al. 2014, 68 flats). 063 is low because it is one person in 84 m2, ventilation unit always on, airing twice a day,
    no laundry.
- Outdoor daylight and saturated air (2026-11-21). Outdoor daylight lux = calibrated global irradiance x 110 (before:
  clear noon 25,000 lux x sin altitude, about a quarter of real). The indoor window factors (living room 3%, rooms 2%,
  small 1.2%, none 0.2%) are of the size of simulated daylight factors in Seoul flats (living room 2-5%, bedrooms
  0.5-1.5%, kitchen 0.2%; Lim et al. 2012) and stay. 063: midday living room 151 -> 768 lux (Jan), 277 -> 1,019 lux (Jul),
  room1 about 710, entryway about 90; light switch-ons living room 278 -> 259, entryway 282 -> 249. The browser parity
  test skips daylight. Racks: laundry dries only as fast as the room air takes the water, the rest stays in the clothes
  (before: dropped above saturation); 063, 90 days: about 96 h per rack in the closed laundry room (4 racks).
- Ventilation habits (2026-11-18; agreed: a per-person habit, effect only when SmartThings has no device for it). Flats of
  30+ households since 2006-02 must be able to ventilate 0.5/h (Rules on Building Equipment Standards art. 11, annex 1-5;
  checked through commentary pages, not the statute text). No ventilator / ERV capability among the 328 standard and 182
  extension capabilities (Flobul), so there is no device and no line: `house.py` `envelope.ventilator` 0.5/h, heat and moisture
  recovery 46% when outdoor air is colder than the room and 27% when warmer (field means for winter and summer, Kim, Park &
  Sohn 2005; agreed 2026-11-19: chosen each minute, so spring and autumn switch within a day; using them between seasons
  and for moisture is [assume]; certified lab ratings are higher, Shin et al. 2014), 60% outdoor-air filter on PM2.5 (annex 1-5, KS B 6141),
  the same in every room [assume]. The LLM writes `ventilationRanges` (uses yes/no, when always/home/awake, winter run/off);
  `pipeline/sample_ventilation_person.py` draws `ventilationHabits`. 47.5% of households use the unit (Gallup 2011 for
  Samsung C&T, cited by Lee 2016; reasons for not using it: bill, noise, cold draught). No data on hours of use.
  - Check [ours, one year, 063 with the habit varied]: heating 29.2 (not used) -> 29.7 (always, off in winter) / 35.7
    (awake) / 40.4 (home) / 45.2 (always) kWh/m2 a. Winter room1 CO2 (median of report lines) 903 -> 611 ppm (always),
    PM2.5 21 -> 15. Winter humidity 23-24% either way (looks low; to check). 063 drew always, running in winter. With 27% added (2026-11-19) the run is unchanged:
    in Jul-Aug the 063 living room is always warmer than outdoors (hourly median 32.2 C vs 25.6 C), so 46% applies.
- Balcony and laundry drying (agreed 2026-11-22). The laundry room has no window any more (it was never opened). The five
  plans of 84 m2 and more (3room-A/B, 4room-A/B/C) have a real front balcony, not expanded: 1.5 m deep (balconies within
  1.5 m are left out of the floor-area ratio; Economist 2018-01-28) x living room width taken as sqrt(living area)
  [assume], outer glass 2.2 m high [assume], clear double glazing U 2.4 (integrated 2.407, Yoon, An & Kim 2007), SHGC 0.7,
  0.7 of the sun passing on into the living room, 1.0 air change an hour through its frames [all assume], no heating. The
  living room's windows face the balcony instead of outdoors; the balcony door exchanges air with the living room. Smaller
  plans keep the old balcony (outdoor values copied) -> fixed 2026-11-25, see "No balcony in the small plans". Racks stand on the balcony, else in the living room. The person checks
  a rack 6 h after hanging and every 4 h after that when home and awake (the check writes no line); dry = water left at
  most 5% [assume: stands for touching the clothes]. Not dry: outdoor air between `dryingHabits.airMinC` and `airMaxC`
  and no rain -> the window of the rack's room is opened (balcony outer window: no sensor, no line; living room: logged);
  otherwise a balcony rack is moved into the living room (agreed: option (나)), a living room rack gets heating (colder)
  or cooling (warmer). Windows opened for drying are closed at bedtime, when leaving, in rain and when the rack is taken in.
  The LLM writes `dryingRanges`; `pipeline/sample_drying_person.py` draws `dryingHabits` (no data).
  - Check [ours, one year, 063 in 3room-A, airMinC 11, airMaxC 27]: 29 racks, all taken in, 10-25 h after hanging
    (median 19.6; the spread comes from the check times, sleep and work); 14 moved inside (Nov-Mar, and Jul-Aug above
    27 C); balcony window opened 10 times. Before (closed laundry room, 90 days): about 96 h per rack. Hourly medians:
    January balcony 15.6 C (4.7-33.6) at outdoor -1.1 C, balcony RH 18%; July balcony 33.8 C (29.0-44.7) at outdoor
    25.4 C. Heating 29.5 -> 17.0 kWh/m2 a. Living room Jul 32.8 C, Aug 34.0 C (before the balcony: Jul-Aug 26.6 C): the
    window habit opens the living room window onto the balcony, whose outer window stays closed (open task). No measured
    Korean balcony temperatures found to compare with.
- Balcony outer window (agreed 2026-11-23). SHGC 0.5 over glass and frames, as the room windows (0.7 was glass-only:
  double glazing shading coefficient 0.83, Kim, Moon & Yu 2013, x 0.87; 063 January balcony max 33.9 -> 19.6 C). The outer
  window has an open/closed sensor only, `balcony.window_contact`, in flats with a real balcony (no motor: no Korean home
  network rule, builder article or SmartThings capability for window openers found). For everyone: whenever the living
  room window (onto the balcony) is opened, by the window habit, airing or a rule, the person also opens the outer
  window, and closes it with the living room window (unless laundry on the balcony still needs it); rain closes both.
  The window habit does not handle the outer window itself. Check [ours, 063, one year]: minutes with the inner side open
  and the outer window closed 0 (was 932 before pairing rules too); Jul / Aug living room 26.6 / 27.3 C (before the
  balcony 26.6, with the balcony and a closed outer window 30.3 / 31.0). Not done yet: closing the inner side when the AC
  is switched on (the existing closedForCooling covers the living room window), laundry inside while the AC runs (a
  personal habit), bringing laundry in during heating, opening the outer window when leaving in summer (personal).
- No balcony door (agreed 2026-11-23): doors people walk through carry no sensor (room doors never had one); the
  balcony door is merged with the living room window, the one sliding glass door between living room and balcony in a
  flat with a real balcony. Open, living room and balcony swap air both ways through a door-height opening of half its
  glass (opening_flow, buoyancy only); smaller flats: the living room window opens to outdoors as before.
- Window sensors per household (agreed 2026-11-23). Only the entrance door has a sensor in every flat (home security
  services start there: ADT Caps "캡스홈" base package, Seoul "도어지킴이"; window sensors are an add-on). The profile's
  `windowSensors.rooms` (LLM, from the persona, with a reason; no data on how common) lists the windows with a sensor;
  the other windows keep their state for the physics but write no line and are not counted in wifi connectedDevices.
  check_profile: a PATTERN may only use listed windows. 063: living room only (p63_a checks it). Check [ours, 063, one
  year]: window lines balcony 1,008 / room1 288 / room2 72 -> 0, living room 1,004 unchanged; connectedDevices
  124-125 -> 120-121; temperatures and window combinations unchanged.
- Walking between rooms (agreed 2026-11-23). The person walks the shortest route through the rooms between
  (House.path over CONNECTIONS, plus living room - balcony), each room on the way sensed, 2-4 s and 4-10 steps a room
  [assume], the engine's second moving on with it (then still capped at :59; fixed below); going out walks to the entryway first.
  tools/check_order.py counts order violations in a log. Check [ours, 063, one year]: rooms skipped (M1) 2,888 -> 0,
  two rooms at once (M4) 21 -> 0; steps a day median 3,310 -> 3,124. Left: 0 s stays piling up at :59 when a minute is
  full (820 of 821 at :59: an error of the time handling, not short visits; fixed below), the balcony entered through a closed living room window (M3), lines written
  ahead of the clock (front door on arrival; app tasks outside rules).
- No actions piled up at :59 (agreed 2026-11-23). The engine's second counter within a minute was capped at 59, so when
  a minute held more than 60 s of actions the rest were all stamped :59 (063: 972 minutes a year; e.g. 01-06 07:54:59
  hallway, living room, dining room, living room and floor heating on in one second). Now a new action starts only if
  it fits (15 s plus 4 s a room to walk to its device; rules resume, scheduled reverts and habits wait a minute); an
  action that still runs past :59 goes on into the next minute, which starts after it, its physics lines too
  (Simulator.not_before). Check [ours, 063, one year]: 0 s stays (M2) 821 -> 0; 181 minutes start after an action
  that ran on (median 7 s); no heating / cooling operating state logged before the mode that causes it.
- Sliding door onto the balcony (agreed 2026-11-23). Walking onto the balcony through a closed living room window (the
  sliding glass door) the person opens it and closes it again on the way back in (no pairing with the outer window
  for that); closing both, the outer window is closed first, through the still open door; rain closes the outer
  window first. Check [ours, 063, one year]: balcony crossed through a closed door (M3) 1,108 -> 0. Found with it:
  the person stays where an errand left them (balcony up to 8.7 h after a laundry check, 25 stays over 1 h; laundry
  room 56), so the door opened to go out stays open meanwhile (inner open / outer closed 0 -> 2,584 min); falling
  asleep without walking to a bedroom (laundry room on 12-24). Not fixed yet.
- Layer A, home base (agreed 2026-11-24; blueprint smarthome_llm_blueprint.md, layer A only). The engine had no idea
  where the person is between rules and habits: they stayed where the last action left them. Now the LLM writes
  `homeBaseRanges` (room weights per band: morning 05-09, day 09-18, evening 18-23, night 23-05, weekdays / weekends;
  stayMinutes, errandMinutes, sofaSleepShare) and pipeline/sample_home_base_person.py draws `homeBaseHabits` (no data).
  Each minute (home, awake, no task that put them in a room, minute not full): outside the band's rooms they go back
  after a lognormal stay around errandMinutes; in a home-base room they choose again after one around stayMinutes; a
  stove on in the kitchen or a TV on holds them. Phone use alone does not hold them. A task step after something else
  moved the person walks back to the task's room first; sleep only in a bedroom or on the sofa (a bedtime that starts
  in the living room stays there with sofaSleepShare). On arrival the person's next action starts after the front
  door lines (written up to +10 s). Check [ours, 063, one year, before -> after]: laundry room 179 -> 10 h, balcony 106
  -> 3 h; stays over 1 h laundry 56 -> 1, balcony 25 -> 0; longest balcony 8.7 -> 0.1 h, laundry 9.9 -> 1.7 h (phone
  use there before the fix: 1 h); fell asleep: room1 362 / living 2 / laundry 1 -> room1 352 / living 13 (sofa); order
  checks M1-M9 and P1 all 0; left: app / screen order (F3, F4) and steps in the first minute of an hour (M10).
- Idle-time activities (agreed 2026-11-24). Layer A only chose rooms, so between rules nothing happened in the log
  for hours (four profiles: gaps of 4 h and more with no device action while home and awake 62 / 82 / 192 / 189 a
  year). Now the engine has a pool of 18 activities from the time-use survey's activity classes (Statistics Korea
  2009 middle classes, Kim et al. 2013 appendix 2-3): tv, reading, study, snack, toilet, dishes, cleaning, music,
  video, game, shopping, call, workout, nap, plants, folding, tidying, rest, each with rooms and device / phone
  actions (agent.py IDLE_POOL). The LLM writes `idleActivityRanges` for the ones the persona does (weights per band,
  median minutes, rooms, apps / kinds / dishwasherShare / robotShare); pipeline/sample_idle_person.py draws
  `idleActivityHabits` (no data). One activity at a time, picked by band weight, the one just done x 0.3 [assume]; a
  rule or habit moving the person ends it with its end actions. New extra apps (Netflix, Brawl Stars, KB Star
  Banking) and home workouts (Health Connect EXERCISE_TYPE_YOGA 83, STRENGTH_TRAINING 70, STRETCHING 71). Three TEST
  profiles (tools/make_test_profiles.py: office worker 2room-A, remote worker 3room-B, retiree 4room-B; no patterns).
  Check [ours, one year each, layer A only -> activities; 063 / office / remote / retiree]: gaps >= 4 h 62 / 82 / 192
  / 189 -> 13 / 8 / 70 / 2; awake living-room stays >= 4 h 23 / 46 / 52 / 107 -> 3 / 32 / 7 / 34; order checks
  M1-M9 still 0. Left: a lognormal tail makes some long goes (office TV 5.3 h on 11-04); the office persona does
  most things in the living room; the remote worker's study room is the work routine.
- One app in front at a time; none after the screen is off (agreed 2026-11-24). An app task outside a rule (off checks,
  reverts, heating/cooling from the app) ran all its events at once: the close, up to 10 min ahead, was written with its
  later time while the phone already had no app in front, so the next app came to the foreground with SmartThings never
  sent back (F4) and SmartThings went back after the screen was off (F3). The log's FOREGROUND/BACKGROUND are Android
  ACTIVITY_RESUMED/ACTIVITY_PAUSED (moved to / from the front), not starting or quitting the app. Now open + the task run
  at once (the caller needs the result; the person's next action waits for it), the close runs in time order with what
  the person does next (due_loose: before each action, walk step and chain event); a task in the app still open from such
  a task keeps it open and closes it after itself. Check [measured, 1 year each, 063 / office / remote / retiree]: F4
  37/39/24/6 -> 0, F3 22/26/19/23 -> 0, F2 0/0/1/0 -> 0; SmartThings in front median 11/13/11/11 s -> 12/12/10/15 s
  (retiree: fewer, longer opens, 604 -> 517, as several commands share one open).
- Steps in the first minute of an hour (agreed 2026-11-24). A walk at hh:00-hh:01 went into the past hour's sum (the
  minute step uses t - 1 min) after that hour's HOURLY line was written, and the sum was dropped (no samples): steps lost,
  an hour with moves and 0 steps. Now a walk counts in its own hour. Check [measured, 1 year each]: M10 9/18/18/29 -> 0.
- No balcony in the small plans (agreed 2026-11-25). The four plans under 84 m2 (2room-A/B/C, 3room-C) are expanded and
  have no balcony space (agreed 2026-11-20: "all expanded"). The room list came from the house type alone, so they still
  had a 'balcony' nobody could reach, whose sensors (temperature, humidity, air quality, noise, occupancy) and light wrote
  the outdoor values (office 2room-A: 21,356 lines a year, never occupied). Writing "smaller plans keep the old balcony" on
  2026-11-22 I did not check it against the 11-20 agreement. Now a balcony exists only where room_profiles.json gives it
  glass (glassM2); elsewhere no room, no devices, no way to it from the living room. vocabulary.json: balcony out of the
  2room rooms, a note on 3room-C. check_profile: an error when such a plan's rules use the balcony, a warning when its
  room weights or activities name it.
- One-minute step with a window open (2026-11-25). The room air was one explicit step a minute. With a window open the
  air's time constant is under a minute (office living room 53 s), so the step overshot: 10 min airing at 0.6 C outdoors
  gave 6.0 C after 1 min where the converged answer (600 steps a minute) is 16.3 C. Now the air node is solved exactly over
  the step (surface node eliminated, mass and gains held), the mass uses the step's mean air temperature, air swaps use
  1 - exp(-k dt) (was k dt), and the minute is split into 6 while any window is open. Same airing: 15.7 / 12.4 / 11.0 C
  after 1 / 3 / 10 min vs converged 16.3 / 12.8 / 11.3. Other parts checked by time constant (mass 2.6 h, floor layer
  74 min, air conditioner already in 10 s steps, room-to-room swaps already exact): no change needed. The open-window
  cap (0.8 of the room air a minute) is kept. Check [ours, 1 year each, before -> after; 10-min samples]: office (no
  balcony) living room with the window open at under 5 C outdoors, median 7.2 -> 12.2 C (10.1 K above outdoors); the
  flats with a balcony (window onto the balcony) 20.2 -> 20.2 / 20.4 -> 20.5 / 21.2 -> 21.2 C; lowest room temperature
  of the year 063 -0.3 -> 3.8 C, retiree 0.3 -> 4.0 C. January humidity, cooling humidity, August temperatures within
  0.5 %p / 1.9 %p / 0.5 K of before. Order checks all 0. Run time: office 30 days 15.9 -> 17.1 s.
  Still faster than measured: the temperature difference halves in about 3 min vs about 7 min (Fitzner & Finke 2012).
  -> checked 2026-11-26: not like for like (our 14 m2 room with 2.8 m2 open vs their 180 m3 office with 6.3 m2). Our
  physics on their room: CO2 halves in 4 min (3 measured), air change 15 -> 7 /h (10-14), temperature difference not
  halved in 14 min (7 min measured). No change; see open_tasks 3.
- January balcony (checked 2026-11-26, not an error). Ours +10.0-11.5 K above outdoors (Jan median), so "too warm" next
  to Shanghai / Nanjing +5.7 / +6.1 K; but kelvin depends on the climate and the room temperature. As a position between
  room and outdoors, (balcony - outdoor) / (room - outdoor): ours 0.43-0.49 (21-10 h 0.42-0.47); Seo et al. 2007
  (KJACR 19(5); Uiwang, January 2005, one night, bedroom heated to 24 C, outdoor -2 to 2 C; balcony air about 8-10 C
  read from fig. 6, MRT 12.1 C) about 0.35-0.5; Shanghai 0.46. One flat each, so a loose check. Room temperature
  differences within a room are not modelled (one air node; agreed 2026-11-26 not to add them).
- Weather: day-to-day temperature (agreed 2026-11-26). The generator gave the monthly normals shaped by the day's weather
  only: 2026 had no day at 33 C or above, no tropical night, January lowest -6.2 C, SD of January daily means 0.38 K.
  Seoul 1991-2020 normals (KMA 2021): 8.7 heat-wave days, 12.5 tropical nights. Now weather.TEMP_ANOM: AR(1) 0.74 from
  day to day (Kim, Do & Kim 2013), SD 4.5 K late January to 2.8 K late July, set over 30 drawn years (9.7 heat-wave days,
  10.0 tropical nights, January below -10 C in 70% of years); draw 205 chosen for 2026 (9 / 12 days, January low
  -13.1 C, monthly mean max / min 1.2 K RMS from the normals). The browser parity test now skips temperature. Re-run
  [ours, 1 year each, before -> after; 063 / office / remote / retiree]: Jan outdoor median -1.1 -> -2.9 C; Jan living
  room RH 14.5 -> 12.8 / 17.3 -> 17.5 / 17.0 -> 16.2 / 15.9 -> 15.7%; heating kWh/m2 23.0 -> 25.0 / 14.9 -> 16.2 / 15.3
  -> 16.9 / 20.6 -> 21.5; cooling hours office 1,357 -> 1,571, retiree 256 -> 366; living RH while cooling office 62.3
  -> 63.8, retiree 54.9 -> 62.0%; summer rooms over outdoors +2.0 -> +1.8 / +2.5 -> +2.1 / +5.2 -> +4.9 / +3.3 -> +2.9 K;
  on the 10 days at 33 C living room minus outdoor mean -0.8 / -3.8 / +0.5 / -3.4 K (Ham, Lee & Kim 2024, heat-wave days,
  post-2010 flats -0.6 to -1.1 K, AC use not stated); January balcony position 0.47 / - / 0.43 / 0.42 (unchanged), its
  lowest -2.2 / - / -2.1 / -1.4 C. Order checks all 0.
- Laundry room, dryer, closed doors (2026-11-27). The laundry room's jumps (+4 K in 10 min) all came with the dryer
  running (remote, January replay: 13 of 13). Dryer heat 300 -> 600 W (Korea Consumer Agency 2019: heat-pump 9-10 kg,
  full load 1.576-2.442 kWh in about 3-3.5 h, 0.53-0.69 kW; a heat-pump dryer vents nothing), dryer moisture 0.035 hPa/min
  -> 0 (condensed and drained). Closed doors 0.1 m3/h [assume] -> buoyancy through the gaps, ELA 97 cm2 (BSC CP-0909
  table A-5 median), 3-15 m3/h at 0.5-10 K. Check [ours, 1 year, before -> after, 063 / office / remote / retiree]:
  winter laundry median 14.9 -> 18.1 / 15.8 -> 18.4 / 15.7 -> 18.1 / 16.3 -> 18.7 C, winter max 26.9 -> 35.1 / 27.1 ->
  35.9 / 28.5 -> 37.4 / 25.6 -> 33.3 C, year max 39.2 -> 43.9 / 38.0 -> 43.7 / 41.4 -> 48.4 / 37.7 -> 41.4 C; bathroom
  at >= 99% RH 1.9 -> 1.3% / 2.3 -> 1.2% / 2.1 -> 1.4% / 1.8 -> 1.3% of the year, longest spell 310-440 min; heating
  kWh/m2 25.0 -> 27.7 / 16.2 -> 18.1 / 16.9 -> 17.8 / 21.5 -> 23.0. Order checks all 0. Open: our laundry room is a
  sealed, windowless 2.3-3.1 m2 room with one insulated outer wall; in Korean flats it is often the rear balcony with a
  window (not checked) -> the 41-48 C maxima with the dryer.
  - Laundry room as the unheated rear utility balcony (agreed 2026-11-27): outer window on the kitchen's side, glass
    sqrt(area) x 1.5 m [assume], no slab exchange with the neighbours, then (same day) the front balcony's glass U 2.4 and
    frames 1.0 /h [same assumptions], no ventilation unit air. The window has no sensor and stays closed. Check [ours, 1
    year, closed windowless room -> window -> leakier, 063 / office / remote / retiree]: January median 18.1 -> 16.4 ->
    10.6 / 18.4 -> 16.1 -> 10.6 / 18.1 -> 16.2 -> 10.3 / 18.7 -> 17.0 -> 10.5 C (position between kitchen and outdoors at
    21-10 h 0.55-0.59; front balcony 0.42-0.47); July median 27.9 -> 37.3 -> 33.9 / - -> 36.9 -> 33.3 / 28.9 -> 41.0 -> 36.0
    / - -> 38.7 -> 34.7 C, 03-06 h 31-34 C; year max 43.9 -> 53.2 -> 53.0 / 43.7 -> 54.8 -> 47.5 / 48.4 -> 60.3 -> 52.4 /
    41.4 -> 54.6 -> 50.5 C (the dryer's 600 W). Order checks all 0. Open: summer still hot with the window always shut.
  - Laundry window opened by the person (agreed 2026-11-27, everyone): on going into the laundry room, above
    windowHabits.laundryOpenAboveC (optional range in windowRanges; else the persona's openAboveC), the outer window is
    opened, the kitchen door stays shut. Closed [assume] for rain or snow while home and awake, or on a later visit after
    60 min when 4 K below the threshold or outdoor air is hotter. No sensor, no line. Check [ours, 1 year, before ->
    after, 063 / office / remote / retiree]: opened 25 / 34 / 37 / 29 times a year; July median 33.9 -> 32.6 / 33.3 ->
    30.9 / 36.0 -> 32.0 / 34.7 -> 30.8 C, year max 53.0 -> 45.5 / 47.5 -> 43.1 / 52.4 -> 44.6 / 50.5 -> 43.8 C; January
    unchanged (10.3-10.6 C). Order checks all 0. Why so few: the person goes into the laundry room only to wash and dry
    (and rain shuts the window until the next visit).
- Bathroom humidity, outdoor humidity under the anomaly, bathroom fan (2026-12-01). Spells of >= 90% RH in the bathroom
  up to 4-39 h were not showers (9-17 min): all on hot rainy summer days, because the weather anomaly warmed the day but
  kept 92% RH (July dew point up to 34 C). Now the humidity keeps the vapour pressure of the day without the anomaly
  (July / August dew point max 26.1 / 26.8 C). Bathroom exhaust fan (agreed: every bathroom has one): 80 m3/h (Himpel
  JV-201S rated, the seller's "most used" bathroom fan; installed flow not measured), made up by outdoor air, during the
  shower and showerHabits.fanMinutesAfter after it (optional showerRanges range; else 15 min, a newspaper's advice).
  Check [ours, 1 year, before -> after, 063 / office / remote / retiree]: bathroom spells >= 90% median 30 -> 10 min,
  10% longest 50-70 -> 20 min, longest 820-2,350 -> 220-300 min (now rainy August afternoons at 26-27 C, 91-92% outdoors,
  living room 80-89%); >= 99% at most 20 min; share of the year >= 90% 2.8-3.6 -> 0.8-1.2%; Jul-Aug living / room1 RH
  median 66.9 -> 65.1 / 64.8 -> 64.0 / 58.6 -> 57.1 / 63.5 -> 62.9%. Order checks all 0. No measured bathroom decay times
  found (Hafnor et al. 2022: bathroom peaks up to 20 g/m3 over outdoors "for brief periods").
- Laundry onto a rack via the washer (agreed 2026-12-02). Before, the person went straight from wherever they were to the
  balcony or living room and hung the laundry, never passing the laundry room. Now they go to the washer first, stay
  LAUNDRY_UNLOAD_MIN 1-3 min [assume] (held there: home base and activities wait), then hang it. Check [ours, 120 days
  each]: 40 racks, all taken out in the laundry room, 37 hung straight from there (3 after a rule or shower took the
  person away first, up to 37 min). 1 year: order checks all 0; laundry window opens 22 / 28 / 42 / 28 -> 31 / 34 / 38 /
  31 (063 / office / remote / retiree).
- Background sensor lines off (2026-12-02). The stored log added exactly 500 sensor lines a day, spread over the
  sensors, repeating each one's last value (reason "background"; from the browser simulator, origin not recorded); about
  65,000 a year repeated an unchanged value. The reconstructed format (pipeline/event-formats-v3.json, from Samsung
  Research) shows only reason "initial"; SmartThings history keeps an unchanged value only when the driver forces
  state_change. Now DEFAULT_BACKGROUND_PER_DAY = 0 (kept as a setting). Check [ours, 1 year, 063 / office / remote /
  retiree, with -> without]: all lines 659,286 -> 482,867 / 562,122 -> 386,280 / 686,505 -> 509,825 / 679,658 ->
  502,512; big_change lines 27,594 -> 33,675 / 22,328 -> 28,986 / 24,694 -> 30,514 / 28,378 -> 33,732 (the last saved value
  is no longer refreshed); longest silence per sensor, median 3.4 -> 49.4 / 2.4 -> 43.9 / 3.4 -> 27.7 / 3.4 -> 47.2 h,
  longest 1,144-1,979 h (063: master bathroom temperature 1,223 h, closet 765 h, room3, laundry); sensors silent over
  24 h 7 -> 49 / 6 -> 40 / 7 -> 48 / 10 -> 68. Order checks all 0. Still open: action_window lines are kept even with
  an unchanged value (20,772-47,015 a year), and outside action windows only big changes are kept, while a Zigbee
  temperature sensor in SmartThings reports every 0.1 C (min 30 s, max 300 s; SmartThings Zigbee defaults).
- Stored log as a device would (2026-12-02). LOG_POLICY = "device" (simulator.py): every sensor report whose value
  differs from the last stored one is kept (reason "initial" / "change"); same values are not kept, action_window lines
  included. The earlier choice stays as LOG_POLICY = "thinned". Report thresholds: temperature 0.1 C and humidity 1%
  (SmartThings Zigbee defaults; before 0.5 C / 2% [assume]); illuminance, PM2.5, CO2, noise unchanged [assume: no
  published default]. Size [ours, January only, 31 days, 063]: 448,464 lines (182 MB), against 482,867 lines a year
  before; scaled to a year about 5.3 million lines, 2.1 GB (other months not run). 71% of the temperature lines and 89%
  of the humidity lines go back to the value two lines before (A-B-A), driven by the reading noise PHYS["jitter"]
  (temperature SD 0.05 C, humidity 0.3% [assume]); with the noise set to 0, 81,850 lines. For comparison, Sensirion
  SHT4x repeatability (3 SD) is 0.04-0.1 C and 0.08-0.25 %RH (datasheet V7.3, tables 1-2), so SD 0.013-0.033 C and
  0.027-0.083 %RH; which chip SmartThings sensors use is not checked. Open: the noise level.
- Lines per day by threshold (2026-12-03). Fix: report_sensors compared rounded floats, so 21.4 - 21.3 = 0.0999...
  counted below a 0.1 threshold; about half of all 0.1 steps (236 of 500 between -10 and 40 C) and of 0.3 steps went
  unreported; now `>= th - 1e-9`. Count [ours, 1 year, 4 profiles; each sensor's true value recorded every minute, the
  device rule replayed offline with fresh noise; check: January of 063 replayed with the old float rule gives 181,611 /
  181,345 temperature / humidity lines against 180,427 / 181,339 in the real run]. All lines per day, median, range over
  063 / office / remote / retiree, other sensors at their current thresholds: 0.1 C / 1%: 12,831-19,692 (noise as now),
  6,564-9,664 (SHT4x medium noise), 3,132-4,317 (no noise); 0.2 C / 2%: 3,527-5,006 / 2,812-3,837 / 2,797-3,786;
  0.3 C / 3%: 2,795-3,835 / 2,712-3,681 / 2,707-3,649; 0.5 C / 5%: 2,705-3,723 / 2,645-3,597 / 2,631-3,571. The part
  that does not change with these thresholds: noise sensors 782-1,208, CO2 326-516, illuminance 289-402, PM2.5 199-314,
  other lines (actions, phone, presence) 396-562 a day. At 0.5 C without noise 82% of 063's temperature lines (90% of
  humidity lines at 5%) are 30-minute heartbeat reports (heartbeatMin 30 [assume]) whose value moved less than the
  threshold. Scripts in the session scratchpad (sweep/), not in the repository.
- Report intervals per sensor type, noise sensor averaged (2026-12-04). PHYS["report"][type]["maxMin"]: temperature 5 min,
  humidity 60 min (SmartThings Zigbee defaults, maximum_interval 300 s / 3600 s; the temperature page gives
  reportable_change 16, labelled ".1 C", in 0.01 C units); illuminance, PM2.5, CO2 keep heartbeatMin 30 [assume]: the
  SmartThings illuminance defaults page lists no configuration, and CO2, PM2.5 and sound pressure have no defaults
  page. Noise: every 10 minutes the mean of the last 5 one-minute readings, whole dB, no threshold (Netatmo help
  centre: average sound level over 5 minutes; data sent to the server every 10 minutes). Count [ours, offline replay of
  the 2026-12-03 year runs, 4 profiles, median per day]: noise lines 782-1,208 -> 482-753; at 0.5 C temperature lines
  rise (heartbeat 30 -> 5 min) 364-468 -> 580-822 without noise; humidity at 5% 190-248 -> 145-192. All lines per day,
  thresholds temperature / humidity: 0.1 / 1: 12,529-19,213 (noise as now), 6,265-9,220 (SHT4x medium), 2,828-3,869
  (none); 0.2 / 2: 4,025-5,778 / 2,993-4,161 / 2,624-3,544; 0.3 / 3: 3,469-4,931 / 2,911-4,078 / 2,554-3,467;
  0.5 / 5: 3,405-4,855 / 2,865-4,008 / 2,492-3,406. Part that does not depend on these thresholds: 1,772-2,392 a day.
  Check [ours, 063, January, real run vs replay]: temperature 301,157 / 301,857, humidity 181,339 / 182,117, noise
  21,266 / 21,534; order checks 0. Still open: 72.6% of the noise lines go back to the value two lines before (the
  5-minute mean flips between two whole dB); temperature / humidity thresholds and reading noise not chosen yet.
- Thresholds 0.5 C / 5% (2026-12-04, user's choice). Expected [ours, replay of the year runs, 4 profiles, median a day]:
  all lines 3,405-4,855 with the current reading noise; temperature 1,472-2,247, humidity 155-212.
- Reading noise from a sensor chip (2026-12-04, user's choice): temperature SD 0.023 C, humidity SD 0.05 %RH (Sensirion
  SHT4x medium repeatability, 3 SD, datasheet V7.3); before 0.05 C / 0.3% [assume]. Expected [ours, replay, 4 profiles,
  median a day]: all lines 2,865-4,008; temperature 944-1,432.
- Stored log keeps threshold-sized changes only (2026-12-04, user's choice). LOG_POLICY "device" keeps a sensor report
  when it moved at least th (temperature 0.5 C, humidity 5%, illuminance 30 lux or 10%, PM2.5 3, CO2 50) from the last
  kept value; noise (no th) any change. Reports sent only because maxMin ran out are no longer kept unless they moved that
  far; whether SmartThings history keeps such reports is not checked, so real logs may be denser. Check [ours, 1 year,
  063 / office / remote / retiree]: all lines per day, median 1,703 / 1,400 / 1,645 / 1,686 (year 620,693 / 536,621 /
  597,630 / 627,830); temperature 154 / 150 / 127 / 165, humidity 38 / 45 / 39 / 41, noise 687 / 482 / 688 / 754,
  illuminance 188 / 152 / 175 / 194; order checks all 0; longest silence per sensor, median 58.3 / 26.5 / 45.5 / 53.2 h.
  Found: busiest temperature days 1,968 (office, 2026-06-07, room1 740) and 1,586 (retiree); room1 runs cooling at
  setpoint 26 and its air swings about 24.5-26 C every ~5 minutes (off at -1.5 K, restart after 3 min); 64 office days and
  21 retiree days have over 400 temperature lines. Not compared with measured on/off cycles yet.
- Room air stays an empty room (2026-12-08, user's decision): c_air is the air only (1206 J/m3K x volume), no furniture or
  contents. Found while tracing test_office room1 on 2026-06-07 [ours]: door and window closed; the compressor started 133
  times in 901 minutes of cooling (on 363 min, about 0.32 kW on average against its 0.79 kW minimum); a minute on drops the
  air about 1 K, off it rises 0.3-1.1 K a minute back to the setpoint in 4-6 min (air-to-surface 135 W/K, 36 kJ/K, time
  constant about 4.5 min). The mass was 30.3 C when cooling started: south window without a curtain (about 600 W of sun at
  noon, 4.5 kWh on 06-06), no window opened. Rooms can only be aired or shaded where the profile has a window_contact or
  curtain device: test_office has no window_contact at all, the four profiles have a curtain in the living room only.
- Room name: laundry -> utility_room (2026-12-09, user's decision). The room id "laundry" (다용도실) read like washing
  clothes and was mixed up with laundry in that sense (laundryHabits, laundry_tick...), and the room's window flag
  laundry_open read like an open washer. Renamed: room id and device ids (utility_room.washer, utility_room.dryer...),
  label "Utility room", Environment.utility_window_open, agent.utility_window_visit, windowHabits.utilityRoomOpenAboveC,
  summary windows.utilityWindowOpen / utilityWindowClosed. Kept: laundry for washing clothes (laundryHabits,
  laundryRanges, sample_laundry_person.py, laundry_tick). DIFFERS FROM the Samsung Research format on purpose:
  pipeline/event-formats-v3.json (left as received) has "roomId": "laundry" and "laundry.washer"; ours is utility_room.
  Earlier entries in this file still say laundry room. Not changed: browser/ (not maintained) and tools/physics_script.json
  (browser side).
- Kitchen and utility room windows are window devices (2026-12-09, agreed). Before, the kitchen had no window device
  (its window could not open) and the utility room's window was a flag of its own (no sensor possible). Now
  device_spec.jsonl gives window_contact to kitchen and utility_room too; whether it writes a line follows the persona's
  windowSensors (schema enum and vocabulary widened; the four test profiles list neither, so no lines). The utility room
  window keeps its own rule (utility_window_visit: opened on going in above utilityRoomOpenAboveC, closed for rain or on a
  later visit) and is left out of the heat habit and of the bedtime / leaving closing (UTILITY_WINDOW). The kitchen window
  follows the heat habit like the other rooms (opened while the person is in the kitchen). summary windows.openedByRoom
  counts every opening by room, sensor or not. Check [ours, 1 year, 063 / office / remote / retiree, before -> after]:
  kitchen openings 135 / - / - / 160 (office and remote: summerOpen false); utility room 31 -> 23 / 34 -> 28 / 38 -> 41 /
  31 -> 27; hotOpen 413 -> 560 / 0 / 0 / 438 -> 547; lines 620,693 -> 624,060 / 536,621 -> 536,697 / 597,630 -> 600,414 /
  627,830 -> 621,673; order checks all 0.
- Kitchen / utility room window combinations (2026-12-09). Sources: no share of flats with or without these windows
  found; kitchens without an outer window are common in "flat" units on the corner of L-shaped blocks (Hankyung
  2017-11-15), mid units of tower blocks (LH 2013 press) and mixed-use towers (Hankyung 2018-11-28); building forms in
  Daegu 2000s complexes: flat 42.3%, modified flat 25.5%, modified tower 28.0%, tower 4.2% (blocks, not units). Kitchen
  window now 0.72 m2 (1200 x 600, a common size per a community comment; before 0.15 x area = 1.0-1.4 m2); utility room
  window size unchanged [assume]; a utility room without one keeps the plain envelope. Year runs [ours, 4 profiles x 4
  combinations, one seed each]: the kitchen window changes kitchen and living room means by 0.5 K and 1 %RH or less,
  cooking peaks without a consistent direction; the utility room window sets the utility room: winter 11.8-12.4 C with,
  18.9-19.4 C without, lowest 3.6-5.0 vs 13.5-14.2 C, winter RH 28.6-33.4 vs 19.1-23.3%; heating with it +100-230 kWh a
  year (k1u1 vs k1u0: +5% / +12% / +7% / +9%). Living room within 0.3 K in every case. Unchanged by any combination:
  utility room year maximum 43-51 C, winter living room RH 15.7-19.9%.
- Utility room heat (2026-12-10). Year maximum 43-51 C traced [ours, 063, year runs, one change each]: summer mean when
  the dryer had not run for 6 h 30.1 C (kitchen +3.2 K); dryer heat off 30.0 (+3.0); slabs to the neighbours 29.5 (+2.6);
  door to the kitchen open 27.4 (+0.4), max 35.2. The door is kept closed in real flats (user), so the room holds the heat
  from its glass and the outdoor air; the dryer adds 7-12 K while it runs (US laundry rooms with heat-pump dryers: about
  8-9 K, ACEEE 2016, Slipstream). Glass and leakage set from data: SHGC 0.63 (clear double glazing 0.7 x frame factor
  0.9), leakage 0.1 /h (apartments with outer windows shut 0.07-0.1 /h); before 0.7 and 1.0 /h. Tested: SHGC 0.45 ->
  +2.4 K, leakage 0.1 -> +3.6 K, both -> +3.6 K. No measured utility-room temperature found (one resident: near 50 C with
  the air-conditioner's outdoor unit inside, Hankyung apt. news). Closed here (user, 2026-12-10).
- Kitchen windows by plan (2026-12-10, agreed): flat plans (2room-A/B, 3room-A/C, 4room-A/C) keep a 0.72 m2 kitchen
  window; tower plans (2room-C, 3room-B, 4room-B) have none (window None, size none; no window_contact there: House
  skips a window device where the plan has no outer window). Three of nine plans, close to the tower share of Daegu
  blocks (modified tower 28.0% + tower 4.2%). Every utility room keeps its window (no data on ones without).
  check_profile.py: windowSensors on a window the plan lacks is an error; the prompt states the rule.
- Bedroom smart curtains (2026-12-10, agreed). SmartThings has a Window Shade capability (open / close / presetPosition;
  states open, closed, opening, closing, partially open, unknown) with a Zigbee default driver, and Samsung's Korean
  SmartThings shop sells curtain motors (Somfy IoT, Aqara). Every bedroom (room1-4) now has a curtain device like the
  living room's (logged); the person moves it by profile curtainHabits [common sense, the persona's, no data]:
  bedroomCloseAt dark / bedtime / never, bedroomOpenAt wake / never, hotDayKeepClosed (outdoor daily mean >= 25 C),
  balconyGlass (a curtain on the balcony glass drawn with the living room's; house.py). The living room curtain keeps the
  profile's routines. Bedrooms start open (closed if bedroomOpenAt is never). Schema, prompt, check_profile and the four
  test profiles updated. Check [ours, 1 year, 063 / office / remote / retiree, before -> after]: curtain lines 491 -> 1,200
  / 464 -> 987 / 446 -> 1,297 / 448 -> 1,200 a year; summer bedroom means within 0.1-0.8 K (remote -0.8 K); cooling hours
  0 / 1,039 -> 837 / 0 / 291 -> 209; days with more than 400 temperature lines 0 / 79 -> 57 / 0 / 19 -> 17. Order checks 0
  except 063 F3 = 2 (2026-11-06 20:20: the SmartThings app still in the foreground when the screen went off; no curtain
  action then; fixed 2026-12-10: due_loose ran leftover app-task steps chain by chain, so a later close of one chain
  ran before an earlier step of another, which then planned the screen-off before the close; now in time order across
  chains. Recheck [ours, 1 year, 4 profiles]: every order check 0, line counts unchanged).
- Neighbours above and below, all year from measurement (agreed 2026-11-26). Before (2026-11-05): 22 C [our assumption]
  while the outdoor daily mean was below 15 C, otherwise no heat flow at all (the old "same temperature as this flat"
  assumption left over, never decided for summer), so a closed flat kept all its summer heat. Now Yun et al. 2020 table 3
  (8 Seoul apartments, Mar 2016 - Mar 2017, hourly, all hours): winter 20.0 +- 2.1, spring / autumn 23.0 +- 2.5, summer
  26.6 +- 2.0 C (house.py NEIGHBOUR). Joined between seasons by a line through one point per season, set so that each
  season keeps the measured mean [our assumption]; each flat drifts by its own day-to-day AR(1) (0.7) within one SD
  (mean + SD x tanh(0.5 z)) [our assumption], drawn, not simulated. Drawn year: season means 19.8-20.0 / 22.9-23.2 /
  26.6-26.7 C over three seeds. Check [ours, 1 year each, before -> after; living room, kitchen, bedrooms, all hours]:
  remote (closed in summer, no cooling) summer 39.3 -> 30.0 C, 14.6 -> 5.2 K above outdoors (measured 26.6 C, +3.0 K),
  Aug living room max 43.0 -> 33.0 C, spring / autumn 29.0 +- 7.3 (max 45.4) -> 25.2 +- 3.0 C (measured 23.0 +- 2.5);
  063 / office / retiree summer 26.8 / 27.6 / 28.0 C (+2.1 / +2.9 / +3.3 K); winter all hours 22.1 / 21.8 / 20.6 /
  21.7 C (was 0.4-0.7 K warmer; measured 20.0). Heating energy up: 19.3 -> 23.3, 11.0 -> 14.8, 10.1 -> 15.3, 14.3 -> 20.1
  kWh/m2 (063 / office / remote / retiree). Cooling hours down: office 2,687 -> 1,468, retiree 556 -> 259. Order checks
  all 0. Still above the measured summer: remote +5.2 K vs +3.0 (sun, envelope: see the closed-flat variants).
- Cooling coil from the catalogue (agreed 2026-11-26: the problem is "the coil does not match real units", not "too dry";
  measured RH while cooling disagrees: Yun et al. 2020 68.3% (8 Seoul flats, AC-on hours, range 66.5-69.4), Ryu & Kim
  2021 45-46% (Daegu high-rise with ERV, mean over the monitoring period)). Before: an ideal coil (sensible to the dew
  point, then saturated). Now the apparatus dew point / bypass factor method of EnergyPlus's DX coil (eqs. 460-466),
  A0 from the Samsung WindFree 1Way cassette AC026RN1DKG (2.6 kW, 1.9 sensible, 7.3 m3/min at 27 / 19 C wet bulb):
  0.0803 kg/s per kW, in proportion to capacity [assume]. Check: the same A0 gives AC035RN1DKG SHR 0.714 = catalogue
  2.5 / 3.5. Our 2.3 kW unit at rated: 0.92 kg/h water, SHR 0.72 (was 0.66 kg/h, 0.80). Check [ours, 1 year each,
  before -> after]: RH while cooling office living room 48.3 -> 47.8%, room1 56.4 -> 56.8%, retiree living room 45.6 ->
  43.1%; water a running hour office 0.61 -> 0.71 (3.2 kW), retiree 2.14 -> 2.22 (7.2 kW); outlet at or below 9 C 17.2
  -> 14.3% (office), 12.2 -> 10.3% (retiree) of coil steps; order checks all 0. So the coil was not what set the room
  humidity: the room dew point while cooling stays 4-8 K below outdoors because little outdoor air comes in (0.18 /h
  frames, ventilation unit 0.5 /h with 27% recovery) [interpretation]. Still open: output above rated at the high fan
  (6 m3/min for up to 3.7 kW) gives outlets of 5-9 C, no data on airflow or outlet at maximum; the unit stops at the
  setpoint (real inverters keep running at low output; no data found yet). -> both done 2026-11-26, below.
- Air conditioner airflow and range from one model, compressor below the setpoint (agreed 2026-11-26). (1) The 2.3 kW unit
  took its airflow (6.0 / 5.0 / 4.0 m3/min) from AJ023MB1PBC1 and its range (0.79-3.70 kW) from AC023CN1PBH1, so the
  maximum went through 6.0 m3/min and left at 5-9 C (no measured outlet temperature found). Now all from AC023CN1PBH1:
  airflow 7.2 / 6.6 / 6.3 m3/min, sensible 1.8 kW (our coil gives 1.72 at 7.2 m3/min, rated point). Low fan 6.3 at the
  minimum output, high 7.2 at the maximum. (2) It stopped at the setpoint. LG support: at the setpoint "the compressor
  and outdoor fan slow down and stay on at low speed"; "the outdoor unit goes OFF when the room is 1.5-2 C or more below
  the setpoint". Samsung support: the outdoor unit may take about 3 min to start. Now it keeps the minimum output at and
  below the setpoint, stops 1.5 K below, restarts above the setpoint [assume; not stated] after at least 3 min. Nothing
  passes the coil while stopped (fan and water left on the coil not modelled). Check [ours, 1 year, office / retiree,
  while cooling; before -> (1) -> (2)]: living room RH 47.8 -> 49.6 -> 62.1% / 43.1 -> 45.4 -> 61.1%; bedroom (room1 /
  room2) 56.8 -> 59.1 -> 66.1% / 45.4 -> 56.7 -> 64.1%; living room temperature 25.9 -> 25.9 -> 24.8 C / 24.8 -> 24.8 ->
  23.5 C (now below the setpoint while at the minimum); outlet at or below 9 C 14.3 -> 4.5 -> 0.1% / 10.3 -> 2.6 -> 0.3%
  of coil steps; water a running hour (3.2 / 7.2 kW living unit) 0.71 -> 0.57 -> 0.24 / 2.22 -> 2.09 -> 2.21 kg. Order
  checks all 0. Why RH rose [interpretation]: at the minimum (0.79 kW of 2.3) through 6.3 m3/min the coil is dry below
  about 55% RH, so the unit holds the temperature without taking water out (as Mitsubishi and Daikin describe for steady
  running; NREL/DOE 2017: a mini-split at low load in standard mode above 60% RH 65% of the hours). Now near Yun et al.
  2020 (68.3% AC on) and above Ryu & Kim 2021 (45-46%).
- Winter humidity (2026-11-26). Ours Jan living room 14-17% vs measured 35-50% (families of 2-5; Cho & Choi 2013: 20
  flats, mean 35.4%, 23-54%). January moisture budget [ours, 31 days, g/day, 063 / office]: person 838 / 749, shower 508 /
  530, stove 234 / 175, laundry racks 143 / 318 (about 1.7 kg/day in all; BS 5250:2011 table D.4 one person "low" 3-4 kg);
  out through the ventilation unit and hood 766 / 670, frames 433 / 576, bathroom saturation clip 404 / 464, windows and
  balcony 112 / 75. Per event our cooking (about 300 g) and the shower's net gain to the air (about 100 g a day) are near
  Choi et al. 2020's measurements (290 g a meal; 125 g a 20-min shower). January what-ifs [ours, living room RH, 063 /
  office]: now 14.0 / 16.5; ventilation unit off 16.8 / 21.8; frames 0.10 /h 14.6 / 17.5; person moisture x3 19.2 /
  24.8. So most of the gap is one person and a ventilation unit that runs long (persona), not physics [interpretation].
  Changed: the unit's moisture recovery while outdoors is colder, 59% (Choi & Song 2017 field means 55.1 / 57.4 / 65.8%),
  was the heat factor 46%. Check [ours, 1 year, Jan living room RH, before -> after]: 063 14.0 -> 14.5, office 16.5 ->
  17.3, remote 16.3 -> 17.0, retiree 15.4 -> 15.9%; order checks all 0. Not changed, no measured basis found yet: a
  person's moisture by activity (BS 5250 table D.6 asleep 40 / seated 70 / housework 90 g/h; physiology: insensible loss
  about 800 ml a day at rest, Brandis), hand dishwashing and floor mopping (BS 5250 400 / 200 g a day; ASHRAE 1979 via
  NRC CBD-231: 0.45 L / 1.09 L per 7.4 m2, basis not stated).
  - Then (2026-11-26) the interpretation "one person, so drier" was checked and dropped: one-room student flats in
    Cheongju, mostly one person, 54.3% mean (35.2-68.5%; laundry dried indoors; Choi & Kim 2010); Finnish flats: occupant
    number has no effect on the mean moisture excess (Vinha et al. 2018). Ours: living room moisture excess at <= 5 C
    outdoors 0.5-1.2 g/m3 mean, upper 10% 1.1-2.4 (Finnish flats upper 10% 2.4-3.6). Combined what-ifs [ours, January,
    living room]: office 4 kg/day with the unit off 40.8%, 6 kg/day with it 42.5%; 063 6 kg off 40.4%, 9 kg on 34.8%. So
    the physics reaches the measured range; the gap is the moisture sources: cooking 0.7-0.8 times a day, racks 0.14-0.32
    kg/day (dryer share 55-85%) against 871 g/day cooking (Choi et al. 2020) and 1.22 kg/day indoor drying a person
    (Zemitis et al. 2016) -> persona list (open_tasks 14).
- Python port equals the JS simulator: outdoor values within 1e-12, physics within 1e-15 (`tests/test_port.py`).
- 2026 weather vs climate normals [ours]: monthly max/min temperature within 0.9 C, PM within 1.2 ug/m3, 86 wet days
  vs 79.3, 1,509 mm vs 1,418 mm.
- Cooling and heating work in the physics: Aug living room 30.2 -> 24.0 C in 20 min (cool, setpoint 24);
  Jan 15.0 -> 22.0 C in 30 min (heat, setpoint 22) [ours].
- Phone log only (no separate home log); SMARTTHINGS copies stored without derivable fields, `expand()` restores them
  byte-exact.
- Furniture heat capacity (agreed 2026-12-16): `cFurniturePerFloor` 24,964 J/K per m2 of floor (air + furniture = 10 x the
  air, 27.7 kJ/K m2). Tests before choosing: With the empty room (air only, 2.8 kJ/K per m2 of floor) the
  air conditioner's compressor cycled 4.2 starts per hour of cooling (median room-day, test_office; p90 8.8) and 57 days
  had over 400 temperature lines. `envelope.cFurniturePerFloor` (J/K per m2 of floor, added to the air node, not the
  balcony; default 0 = unchanged) follows EnergyPlus's zone air capacitance multiplier; the AC's cooling of the air and
  the air swapped between rooms (`_swap`, by heat capacity) are shared with it. Literature: 10-100 kg/m2, 17-45 kJ/K m2
  in total (Johra & Heiselberg 2017; LBNL multiplier 8 for a typical office). First runs raised heating 5-21%: `_swap`
  mixed temperature by air volume, which lost heat between a furnished room and the unfurnished balcony; fixed. Physics
  only (2room-A, Jan 11-31, nobody home, multiplier 1 vs 10): always on +1.1%, 1 h on / 2 h off -0.7%, evenings +0.8%
  (before the fix +9.6 / +6.2 / +3.0%). test_office year [ours], total multiplier 1 / 3 / 6 / 10 / 16: starts per hour
  4.2 / 0.9 / 0.5 / 0.3 / 0.2 (p90 8.8 / 2.4 / 1.1 / 0.8 / 0.5), compressor on 60 / 75 / 73 / 82 / 78%, summer
  temperature lines a day median 333 / 144 / 113 / 94 / 86 (max 2153 / 588 / 244 / 216 / 181), days over 400:
  57 / 4 / 0 / 0 / 0, heating kWh 1155 / 1165 / 1197 / 1173 / 1201 (agent switched heating on 692 / 743 / 757 / 698 / 654
  times). Chosen: 10.
- Noise sensor removed (2026-12-17, user's choice). It was in every room (9-14 per flat, since the first commit; no
  source recorded) and wrote 484-740 lines a day, 51-56% of SmartThings lines [ours, 2026-12-16 year runs]; 87-89% of
  its changes were 1 dB and 84-87% of its lines stayed at or below 35 dB, under the 35-120 dB range of the Netatmo
  indoor module we copied, i.e. reading jitter around a quiet room's 28 dB. SmartThings has the Sound Pressure Level
  capability, but the only devices found were Netatmo stations through an integration users called unreliable, and a
  discontinued iHome sensor; Samsung Research's event-formats-v3.json has no sound entry. Removed: the device
  (device_spec, vocabulary, simulator_capabilities), the room's sound level and its report settings (averaging every
  10 minutes); the outdoor noise in weather.py too (2026-12-23: nothing used it after the room's sound level went; the rain sound,
  RAIN_NOISE, FACADE_DB and db_sum with it; test_outdoor_matches_js skips noise).
- Neighbour slab U, 0.810 vs 0.624 (2026-12-10 and 2026-12-23; 0.624 agreed 2026-12-23 and set). 0.810 is the design standard's maximum for
  a floor-heated floor between storeys (energy-saving design standard, notice 2025-738; same for every region). The
  MOLIT energy-saving plan guide 2017 (p.135) computes 0.624 for a floor of mortar 40 mm, foamed concrete 40 mm, EPS
  board 30 mm, concrete 210 mm (the standard floor's order of layers). Looked at first as a cause of the AC cycling
  (2026-12-08: room1 exchanged 21 W/K with the flats above and below, 2-3.5 x its loss outdoors); it was not one
  (2026-12-10, before the furniture: days over 400 temperature lines 57 -> 62 / 17 -> 18; heating -12 / -16%,
  test_office / test_retiree). Re-run with the furniture [ours, 1 year, 0.810 -> 0.624]: heating kWh 063 2229 -> 2160
  (-3%), office 1176 -> 1043 (-11%), remote 1667 -> 1595 (-4%), retiree 2774 -> 2623 (-5%); winter mean of living room,
  kitchen and bedrooms +0.0-0.3 K; summer mean -0.1 to +0.1 K except remote (no AC, windows shut) 29.05 -> 29.59 C;
  compressor on 716 -> 746 h (office), 227 -> 304 h (retiree); days over 400 temperature lines 0 for all; order checks 0.
  Not checked: U of real floors by building year; the guide page could not be opened again on 2026-12-23.
- Why p63_a became rare (2026-12-23). Runs with its conditions true / followed [ours, 063, 1 year]: just before the
  ventilation unit (ba5bd92) 31 / 28, just after (045234e) 13 / 12; the code of 7167dce 13 / 10, the same with the unit
  off 29 / 21, with the hood never used 15 / 12. Evenings (21-24 h) with living-room PM2.5 >= 35: 28 -> 11 at that
  commit, 15 now, 28 now with the unit off; outdoors 30 in every run. The unit is on all year in 063 and its filter
  takes 60% of outdoor PM2.5 [assume: the rating is by particle counting].
- Ventilation unit by minutes a day (agreed 2026-12-23). Before: always / while home / while awake, all many hours, with
  the same weights in all four profiles (063 drew always, about 7% likely). Now `ventilationRanges.hoursPerDay`: none 14,
  under 1 h 46, 1-2 h 26, more 14 (a 2019 survey of 300 people in the study for the apartment ventilation manual, codil
  OTKCRK200484, search excerpt only, the PDF did not open; "more" is the remainder). Once a day, from a start drawn in
  18-21 h (the most common hours there), only while home and awake; uniform minutes in a class, 10 min to 8 h, the same
  every day [assume]. Drawn: 13 / 37 / 25 / 47 min (063 / office / remote / retiree). Check [ours, 1 year, before ->
  after]: hours a year 8760 -> 79 / 5175 -> 222 / 8213 -> 152 / 4762 -> 264; p63_a conditions true 13 -> 28, followed
  10 -> 23; heating kWh 2160 -> 1231 / 1043 -> 717 / 1595 -> 733 / 2623 -> 1931; January living-room humidity from the log
  16 -> 18 / 19 -> 23 / 18 -> 23 / 16 -> 19%; summer living room +0.0-0.5 K; order checks 0. The heating is now 8-18
  kWh/m2, far below measured flats (open_tasks 21).
- Why heating is low (2026-12-24) [ours, 1 year, 063 unless said, one change each; kWh per m2 of the 84 m2 flat, year]:
  now 14.7; no solar gain 31.9; leakage 0.18 -> 0.5/h 25.7; insulation of 2013 (wall 0.27, window 1.5) 19.7; of 2001 (0.47,
  3.84) 37.5; no exchange with neighbours 10.6; no internal gains 17.9; no airing 15.1. test_remote: now 8.7, 2001
  insulation 32.5. Nov-Mar balance of the heated rooms (063): floor heating 13.7, sun 27.8, windows -11.8, neighbours -11.2,
  leakage -8.6, walls -3.5, downward share -2.8. Every unused room heated, Nov-Mar: 29.0 (now 13.7).
  Compared with metered 84 m2 flats in Seongnam (district heating, Nov-Mar, 70 flats; Energies 2022, 15(11), 3909): 51.0 /
  39.6 (two winters), all sizes on middle floors about 50 / 41; that paper models wall 0.58, window 3.84, 0.7/h. Ours with 2001
  insulation, Nov-Mar: 34.9 (063), 32.0 (remote). So with old insulation we come near the measured flats; the gap is mainly
  that all our flats have the 2018 standard (wall 0.170, window 1.0). Seoul apartments at the end of 2024: over 30 years
  27.1%, over 20 years 60.3%, under 10 years 19% (Seoul city statistics, Chosun Ilbo). Not checked: the sun has no shading by
  buildings or balcony slabs above, and SHGC 0.5 with a U 1.0 window; both would raise heating.
  Found on the way: nothing switches the heating off when the season ends. A person who keeps it on asleep, away and in
  unused rooms heats all summer (063 so changed: 1,817 kWh in Apr-Oct); none of the four profiles has all three.
- Building age (agreed 2026-12-24; the drawn years were replaced on 2026-12-31: 2020 or later). `building.completedYear`, drawn by pipeline/sample_building.py from Seoul's apartments at
  the end of 2024 (over 30 years 27.1%, 20-30 33.2, 10-20 20.7, under 10 19; uniform inside a class, oldest 1983 [assume]).
  house.py `building_envelope`: wall and window U of the standard at the permit, 3 years before completion [assume]
  (0.58 / 3.49 ... 0.17 / 1.0, table and sources there); leakage ACH50 13.3 before 2000, 3.5 in 2000-2009, 2.5 later, / 20
  (JKIAEBS); no ventilation unit before 2009 (permits since 2006). Same for all ages [assume]: SHGC, balcony and utility
  glass, floor between flats. No `building`: the 2018 standard as before.
  Floor heating water 60 C where windows are U >= 2.1: at 40 C the living room stayed 3.3 / 0.5 / 2.2 K (median, office /
  remote / retiree) under the setpoint after 3 h of heating in Jan-Feb, at 60 C 0.4 under / 0.3 over / 0.1 over. Usual
  water 50-60 C (sources in house.py); newer flats keep 40 C [assume].
  Drawn: 063 2023, office 2007, remote 1995, retiree 1992. Check [ours, 1 year, before -> after]: heating kWh/m2 of the
  nominal area 14.7 -> 12.4 / 13.3 -> 62.5 / 8.7 -> 58.6 / 19.1 -> 75.4; Nov-Mar 11.7 / 58.9 / 56.6 / 71.8, metered flats
  40-51 (84 m2, Seongnam) and 83.5 (71 flats, year, Jin et al. 2019); p63_a conditions true 26 times (28 if built in 1999);
  order checks 0.
- Heating off at the end of the season (2026-12-24): after 3 days in a row with a daily mean of 15 C or more [assume] the
  person switches off what is still on, one room a minute (`heating_season_end`, heating.seasonOff). It was the agent's gap,
  not a profile's: heating was only switched off at bedtime, leaving or in unused rooms. 063 changed to keep it on in all
  three: Apr-Oct heating 1,817 -> 401 kWh.
- Finding missing habits (agreed 2026-12-24). Habits are written one by one, so some are always missing (heating never
  switched off after the season). Three layers: (1) tools/check_habits.py, the same limits for every device: LONG, AWAY,
  ASLEEP, SEASON, NEVER, BEAR, FLAP, CLOCK (all limits [assume]); a line is a question, not an error, repeated ones first.
  With heating kept on everywhere it reports 2,772 h without a break. (2) a common rule "is it still needed?" instead of one
  rule per device; (3) an LLM reading sampled days.
  First run [ours, 4 profiles, 1 year]: the TV switched off and on again within 5 min, 270 times in test_retiree (median 11 s:
  the same idle activity drawn again) -> a repeated activity goes on (IDLE_GOES_ON), 110 left; the living-room window
  closed and opened again when an airing ends in hot weather, 78 -> 19 in 063 (airing_end leaves it open), 56 -> 48 in
  retiree. What is left comes mostly from short walks (to a window, the laundry) ending the activity. Order checks 0.
  Left for layer 2: awake in a dark living room on 244-292 days a year, 70-152 h (call, music, workout, tidying, folding, video,
  game, shopping, rest have no light in IDLE_POOL); short errands switching the TV off. Left for the profiles: humidifier and
  oven never used by any of the four, purifier by one; none says which optional appliances it owns.
- TV off and on again, finished (2026-12-24; 110 a year was still too many, user). A rule or habit that takes the person
  away no longer ends an activity with a device of its room (TV, reading or desk lamp): it waits with the device on and goes on
  when they are free (`leave_act`, `resume_act`); a TV just switched off is not chosen for 30 min [assume]; a TV forgotten
  at bedtime is watched a while and switched off instead of holding the person (24 h once). Check [ours, 1 year, retiree /
  office / 063 / remote]: on again within 5 min 270 / 74 / 30 / 10 -> 24 / 7 / 4 / 3; within 30 min 688 / 179 / 64 / 42 -> 85 /
  12 / 9 / 13; on 6.4 -> 4.7 times a day in retiree, 6.0 h a day; on at falling asleep 8 / 7 / 5 / 3 nights; order checks 0.
- Light in the rooms from the light on the window (2026-12-26). Found while listing what is left of the simulator: the heat used
  the sun on the vertical window (2026-11-20), the light still used horizontal daylight x 0.35-1 by azimuth, so a south room was
  brighter in July than in January although its window gets 720 W/m2 on a clear January noon and 397 in July. Now both use
  `vertical_irradiance`: room mean = daylight factor x window light / 0.6 (`window_light`; 0.6 = window light per horizontal
  light under an even overcast sky, so the daylight factors keep their meaning). Rooms without a window: 0.2% of the living
  room's window. Lux per W/m2 110 (no source) -> 126, measured in Seoul (Yoon, Yun & Kim 2011: global 126, 110-129; diffuse 127,
  115-133; abstract only). Daylight factors kept: living room 3%, rooms 2% (Lim et al. 2012; An 2022, 84 m2 LH flat: living area
  1.2%, bedrooms 2.2-2.3% with glass of transmittance 0.34); kitchen 1.2% with its 0.72 m2 of glass is of the size the average
  daylight factor formula gives (0.6-1.3%), the 0.2% of Lim et al. 2012 probably without a window [interpretation].
  Check [ours]: south living room behind a balcony, noon, monthly median Jan 1,076 -> 2,941, Jun 778 -> 880 lux; north bedroom
  Jan 509, Jul 785. Simulated Korean flats, noon, partly cloudy: 300-1,800 lux on 21 December, 130-190 on 21 June (Lim, Lim & Kim
  2013, search excerpt only: PDF not reachable), so winter > summer now agrees and our summer stays too bright: no shade by the balcony slab
  above (open_tasks 21). All other physics values unchanged (reference run). 1 year, 4 profiles, before -> after: lights
  switched on 2,770 -> 2,766 / 2,444 -> 2,439 / 3,541 -> 3,476 / 3,076 -> 3,054; p63_a true 29 -> 28, followed 20 -> 24; log lines
  +7% / +7 / +7 / +9 (light sensors +36-48%), busiest day 1,678; order checks 0. A room mean: a patch of sun on the sensor itself is
  not modelled. check_habits DARK 5 -> 30 lux: the sensor reports only changes of 30 lux, so 5 undercounted.
- Winter humidity and CO2: one air exchange for all, gas and breath (2026-12-27). Found: CO2 left at a fixed 0.18 an hour whatever the
  building's age while heat and moisture left at ACH50 / 20 (0.13-0.67), and not at all through the hood and the bathroom fan;
  a gas burner at full flame gave 6.9 L CO2 an hour, its gas gives 404 (4.07 kW); a person 13.8 L/h asleep or awake. Now CO2 uses
  the same air as heat and moisture; person 12 L/h asleep, 18 awake (Persily & de Jonge 2017: basal rate x met x 0.000484
  L/s) and 40 / 70 g/h of water (BS 5250); the hood catches 35% of burner CO2 and steam (Lunden et al. 2014).
  - Leakage: ACH50 / 20 -> / 30 (`LEAK_N`; 0.67 / 0.18 / 0.13 -> 0.44 / 0.12 / 0.08 an hour for flats before 2000 / 2000-2009 /
    later). 20 is a US rule for houses. Korea: a flat with blower door and EnergyPlus 30 with Seoul's weather, 39 in Sejong
    (Kim et al. 2021); tracer gas in closed rooms of 1987-2007 0.09-0.3 an hour, ratio 40-117 (Shim & Hong 2023, not homes); flats
    with windows shut 0.07-0.1 (JAKO201654942433481). Against it: SF6 in new flats above 0.6 in winter, 0.2 in summer and autumn (Chung
    et al. 2006, abstract, conditions unknown).
  - Why the RH is low: compared per person, not per home. Water per CO2 (excess over outdoors, free of the air change) measured
    4.6 g/L (Yun et al. 2020, 8 Seoul flats), 2.4-7.2 in 7 one-person student rooms, mean 5.1 (Choi & Kim 2010); ours 4.4-5.3
    (living room, Jan-Feb; before 1.4-6.4). Check [ours, Jan-Feb, our 4 flats with 3 people's breath, cooking and laundry, mean of
    living room and room1]: RH 39 / 52 / 28 / 23%, mean 35.5; CO2 1,932 / 2,286 / 1,072 / 906 ppm, mean 1,550. Measured winter means of
    family flats: RH 45.3 (Yun 2020), 35.4 (Cho & Choi 2013), 36.6 (Choi & Jung 2008); CO2 1,429 +- 642, 1,056 (673-2,729), 1,019 (24
    homes, living room, KIEAE J. 17(3)). LEAK_N 40: 40.1% and 1,843 ppm. So with a family the house gives the measured air; one
    person in 54-101 m2 leaves it drier. No measurement of one person in a large flat was found.
  - Check [ours, 1 year, before -> after, 063 / office / remote / retiree]: winter median living room RH 19 -> 20 / 24 -> 28 / 18 -> 19 /
    16 -> 17%; CO2 692 -> 951 / 778 -> 1,035 / 823 -> 620 / 761 -> 611 ppm; days with CO2 at 1,000 or more in the living room 0 -> 189 / 103 ->
    354 / 0 -> 141 / 0 -> 137 (five patterns ask for 950-1,100 ppm); heating kWh/m2 a year 12.7 -> 11.0 / 61.7 -> 59.6 / 59.2 -> 49.9 / 74.3 -> 66.7; p63_a true 28 -> 29, followed
    24 -> 26; log lines +6 / +7 / +6 / +7% (CO2 lines about twice), busiest day 1,895; order checks 0.
  - Not done: every stove is a gas one at full flame [assume]; the 18 L/s hood may catch less than 35%; 13.3 at 50 Pa before 2000 is for
    flats with their old windows (18.1 in a flat of 1993, 3.8 of 2020; Energy & Buildings 2022, highlights only).
- PM2.5 in the rooms (2026-12-27). Before: outdoor dust came in at a fixed 0.6 an hour whatever the building's age, nothing settled, and
  cooking gave 0.014 mg/min, so every room had the outdoor mean (18.3-18.5 against 18.5 ug/m3) and no kitchen ever reached 100.
  Now it comes with the outdoor air of the frames, windows and fans and settles at 0.11 an hour (`pm.depositH`), set from one
  closed Korean flat (84.9 m2, 2004, leakage 2.41 at 50 Pa): 42% of outdoors in calm air, 72% at 4.2 m/s (Particle and Aerosol Research 2019, JAKO201911563200458). Ours closed:
  43 / 51 / 80% for flats after 2010 / 2000-2009 / before 2000. Homes abroad settle faster (median 0.6, Wallace et al. 2013), which
  with our air change would leave 12%, against that flat. Each cooking is drawn: frying or grilling 20% [assume], 0.39-4 mg/min, else
  boiling 0.06; mean about 0.35 (field 0.3 as cited in J. Asian Arch. Build. Eng. 2025; 30 Korean homes 0.39-20.45, Kang et al.
  2019). The hood takes 60% (was 85): about 60% (KCL test 2016), 80-90% (Lee 2016), 3-11% at the low setting (Lunden et al. 2014).
  Reported at 3 ug/m3 or 10% (was 3): steps of 3 gave up to 1,103 dust lines on a day of frying.
  Check [ours, 1 year, before -> after, 063 / office / remote / retiree]: living room mean 18.3 -> 12.9 / 18.5 -> 13.2 / 18.5 -> 15.4 / 18.5 ->
  15.8; winter 14.1 / 15.9 / 19.3 / 19.9, summer 12.3 / 10.8 / 12.6 / 12.6; indoor / outdoor means 0.70-0.85. Measured: Seoul homes, 5 days a
  season, mean 14.9, winter 20.2, summer 11.2, outdoors 20.4 (Environ. Health 2026, abstract); K-IOP medians 5.9-7.5 (ours 10-13). Days with
  the kitchen at 100 or more 0 -> 24-37 (measured frying peaks 200-1,400). p63_a true 29 -> 23, followed 26 -> 17 (one run each: 063's
  evenings take another course once the purifier starts at other times; its heating moved 922 -> 1,032 kWh the same way, the other
  three not at all). Log lines +2-3%, busiest day 1,965; order checks 0.
  Not done: air purifier efficiency 0.4 was tuned to 30-74% less dust with the old inflow; run all day it now takes 61 / 76 / 85% at
  30 / 60 / 100% fan (063's flat, closed).
- Sun through the windows: shade and glass (2026-12-27). Before: a flat in an open field, SHGC 0.5 for every age, and a balcony that
  passed 0.7 of the sun to the living room although its own window lets in 0.5. Now `sun_on_window`:
  - The block opposite hides the sun while it is below its roof. Roof height as seen from the flat = (1 - floor share) / spacing;
    `building` now has storeys, floor, spacing (sample_building.py: storeys by completion from 3,164 Seoul complexes; floor uniform
    [assume]; spacing 1.0, since 2009 permits 0.8, the ordinance's least [assume]). Blocks leave gaps: `cover` 0.67 of the horizon, fitted so that
    a 1.5 times larger distance gives +17% winter sun, as in a simulation of a slab block (KIEAE J. 17(6), abstract; heating
    there -15%, not compared).
  - The balcony's own ceiling (depth 1.5 m) keeps the high sun and the upper sky off the living room window. Slanting sun passes less
    (1 - 0.1 (1 / cos - 1)).
  - Glass by window U: SHGC of glass and frame 0.49 / 0.37 / 0.29 (U 2.8 and worse / 2.1 / 1.5 and better) from the shading
    coefficients of 58 certified complexes (0.8 / 0.6 / 0.48) x 0.87 x frame 0.7 [assume]; An 2022: 0.289. Daylight x 1 / 0.94 / 0.73.
    Balcony to living room 0.49 of the sun, 0.55 of the light.
  Drawn: 063 floor 8 of 26 (spacing 0.8: 52% of the open winter sun), office 13 of 18 (95%), remote 16 of 16, retiree 6 of 7 (94%).
  Check [ours, 1 year, before -> after, 063 / office / remote / retiree]: heating kWh/m2 12.3 -> 25.1 / 59.6 -> 63.5 / 49.9 -> 51.7 / 66.7 -> 70.3
  (measured 40-51 in 84 m2 flats, 83.5 in 71 flats); sun November-March 2,378 -> 532 / 1,619 -> 1,495 / 1,635 -> 1,110 / 1,774 -> 1,146 kWh; living
  room light at 11-14 h in summer, median 844 -> 229 / 1,185 -> 1,041 / 860 -> 497 / 847 -> 438 lux; air conditioner switched on
  44 -> 28 (office), 102 -> 58 (retiree); lights switched on by day (9-17 h) 484 -> 454 / 288 -> 328 / 1,129 -> 1,426 / 1,140 -> 1,500; p63_a true 23 -> 22,
  followed 17 -> 18; log lines -3 to -9%; order checks 0 but one F2 in remote (open_tasks 25, not from the sun).
  Not done: office without a balcony still 1,041 lux in summer (no reveal of the wall round the window); balcony hotter, up to 43 C in summer
  and 28 C in winter, since less of its sun goes on into the living room (open_tasks 4); ground and top floor lose no extra heat (done 2026-12-29).
- Balcony against measured Korean balconies (2026-12-28). Found: 189 flats, 48 h each, 27 January - 5 March 2003 (CODIL
  OTKNRK011175): the front balcony stands at 0.33 (night, sd 0.12) and 0.38 (day, 0.17) of the way from outdoors to indoors, mean 9.8 C, 62%
  RH. Ours in the same weeks [ours, 063 / remote / retiree]: 0.53 / 0.74 / 0.70 at night, mean 12.2 / 16.0 / 15.9 C: too warm, because the
  outer window was double glazing in flats of 1992 and 1995 too. Now `BALCONY_GLASS`: completed before 2000 single glass in a metal frame, U
  6.6 (design standard, table 4) [assume: age limit, never replaced]; later double glazing U 2.8 (58 certified complexes). Result 0.48 / 0.46
  / 0.43 at night, 0.43 / 0.48 / 0.41 by day, mean 11.0 / 10.0 / 9.7 C. Still a little above the measured ratio; its sensors stood in the corner of the outer
  wall, colder than the middle of the air [interpretation]. Another survey (39 flats of 3 complexes, December - March; CODIL OTKCRK150066): -4 to
  24 C, commonest 6-8, 85% below 17.3; ours 85% below 15.8 / 14.9 / 13.4. Air change 1.0 kept: a heating model of a flat of 2002 took 1.1 and
  met the measured heat within 6%. RH ours 30-33% against 62%: families, and laundry on the balcony [interpretation]; our balcony air has the
  moisture of outdoors. Summer not compared: no Korean measurement of a closed balcony found (abroad above 50 C); ours up to 42 / 38 / 37 C.
  Check [ours, 1 year, before -> after, 063 / office / remote / retiree]: winter median 10.3 -> 9.2 / - / 14.5 -> 8.8 / 14.3 -> 8.9 C;
  heating kWh/m2 25.1 -> 26.4 / 63.5 -> 67.6 / 51.7 -> 64.6 / 70.3 -> 83.0 (measured 40-51 in 84 m2 flats, 83.5 in 71 flats); busiest day 2,010;
  order checks 0. p63_a true 22 -> 19: chance. Five years that differ only in the seed (63-67): 19, 24, 18, 20, 22, mean 20.6;
  followed 16, 22, 13, 20, 18. So single runs of 063 vary by about 3, and p63_a sits on the agreed limit of 20.
- Humidifier with four steps (2026-12-28, agreed: steps only, no target humidity). SmartThings has a live capability `humidifierMode` (auto /
  low / medium / high, `setHumidifierMode`; definition read) and no humidity setpoint. Before: our own `humiditySetpoint` in percent and 41 g
  of water an hour in a 10 m2 room, no source. Now `PHYS["humidifier"]`: low / medium / high 100 / 200 / 300 mL/h, the three steps of a 4 L
  ultrasonic humidifier (Bokuk 2019); another one has 126 / 160 / 190 (Airmade AMH-7000), and the highest step of 13 products measured
  182-606 (Korea Consumer Agency 2025). auto: stops at 50% RH (factory setting of LG HydroTower and Philips HU5710; Airmade 60%), high while
  more than 10 points below, medium up to it (Levoit 6000S; one maker's rule taken for all [assume]). New: evaporating the water cools the room
  (2450 J/g, 204 W at 300 mL/h). Not modelled: the tank (done 2026-12-29), the unit's own 20-35 W, the over-humidity stop some have.
  Switched on without a mode it is on auto [assume].
  Patterns: the 5 of the 235 that set a target percent for a humidifier (p38_b, p56_a, p72_a, p86_b, p95_a) get a step when they are rewritten, from how far the target is
  above the pattern's humidity condition: up to 4 points low, 5-8 medium, above 8 high [ours, from the 35-minute rises with
  stored water, next entry; at first 5 / 6-10 / 10]. The 3
  dehumidifier patterns are not touched (cooling or a window, as before).
  Check [ours, 28 days from 5 January, bedroom 13-15 m2, humidifier 22:00-07:00 every night, switched by the script]: rise in the first 35
  minutes, low / medium / high: 063 5 / 9 / 16 points, remote 5 / 10 / 16 (old device in 063: 3). Mean RH 0-7 h, off / low / medium /
  high / auto: 063 (2023) 26 / 49 / 68 / 85 / 50; remote (1995) 19 / 32 / 45 / 57 / 46; medium and auto: office (2007) 81 and 52 (off 31), retiree
  (1992) 35 and 39 (off 16). In the airtight flats of 063 and office medium reaches 100% on some nights (90th percentile 100): too humid. Reason: walls,
  wallpaper, bedding and clothes store no water in the model (known limit since 2026-12-16). Scratch test, not in the code: with stores of
  10 times the room air (literature 10-25) the 90th percentile falls to 73% (063) and 80% (office), the mean to 58 and 67; without a humidifier the 063 mean
  moves 26 -> 24. Decided the same day: next entry.
  Nobody in the 4 profiles owns or uses one, so their logs do not change (063 and retiree, 30 days: identical). Tests pass (reference rewritten; the
  script now also sets high). No measurement of a bedroom with a known humidifier output read: Park 2007 (Korean flats) only says that one ultrasonic
  humidifier in the living room brought a 32-pyeong flat above 40%; Myatt 2010 is a model (160 g/h, +11-19% in sleeping hours).
- Water held by walls, furniture, bedding and clothes (2026-12-28, agreed; replaces the known limit of 2026-12-16). One store per room
  that follows the room's relative humidity (`PHYS["moistureStore"]`): 0.69 g per m3 of room and 1% RH, time constant 2 h, 3.6 times what the
  room's air holds. Source: a student room (35 m3, coated plaster, linoleum) measured with a humidifier: 0.72 / 0.64 g/(m3 %RH) taken up after
  8 h and 0.18 / 0.38 after 1 h by two evaluations (Vereecken et al. 2011); fitted to the means 0.68 and 0.28 (the store alone gives 0.676 and
  0.268). The factor 10 of the scratch test above was too large; the 10-25 of the literature is called empirical by its users. None in the
  bathrooms, the balcony and the utility room [assume]. Not modelled: the heat of taking up and giving off water; more store in a closet full
  of clothes; no Korean room with wallpaper and bedding found [assume: the same].
  Checks [ours]: closed box keeps its water (1386.210313 g before and after); order checks 0; tests pass (reference rewritten).
  Bedroom with the humidifier every night in January, mean RH 0-7 h, off / low / medium / high / auto: 063 25 / 40 / 60 / 72 / 48, remote 20 / 28 /
  36 / 44 / 40; medium 90th percentile 100 -> 79 (063), 100 -> 80 (office). High in 063 still reaches 100 on some nights: 300 mL/h in a
  closed 14 m2 room of a new flat; water condensing on cold window glass, which would hold it lower, is not modelled (open_tasks 27).
  Rise in 35 minutes low / medium / high 4 / 7 / 11 points (063), 4 / 7 / 10 (remote).
  Year without a humidifier, before -> after, 063 / office / remote / retiree: winter median living room 24 -> 25 / 27 -> 28 / 19 -> 20 / 18 -> 19%, heating
  +0 / -1 / +0 / -0%, humidity lines 17,742 -> 12,114 / 19,646 -> 12,143 / 19,278 -> 13,426 / 21,510 -> 14,906; p63_a 19 true, 16 followed, both unchanged. AC switched on 28 -> 32 (office), 71 -> 79 (retiree): one run each, not separated from chance.
  Daily range of RH 09-24 h in January, median, living room: 10.6 -> 5.3 / 13.7 -> 6.3 / 4.5 -> 2.3 / 7.0 -> 4.8 points; July in 063 11.5 -> 6.3, highest 100
  -> 90%. Measured: ten one-room homes 9.4-36.2, median 15.8 (Korean students, 19-33 m2, one day each; koreascience JAKO201031559292283); their cooking,
  washing and drying go into a third to half of the air of our flats [interpretation], so the range cannot be checked against them directly.
- Air conditioner as SmartThings reports it (2026-12-28, agreed). Two records of real Samsung wall units (models of 2021 and 2025, attached to
  pysmartthings issue 871, given by the user) have `switch` on / off and `airConditionerMode` apart: the mode stays cool while the unit is off. Before, ours had one
  `thermostatMode` off / cool. Now `switch` + `airConditionerMode` (only cool: the one mode simulated; it never changes, so it writes no line of
  its own and stands in the `status` of each line) + `thermostatCoolingSetpoint`. The device type keeps our name `heating_cooling_unit`. Floor heating keeps
  `thermostatMode` (a thermostat). Prompts, examples, off rules and tools changed with it. Check [ours]: four profiles, one year each, 1,527,027 phone-log lines: 237 air
  conditioner lines (office 73, retiree 164) carry the new names, every other line and the ground truth are identical; order checks 0.
- Off reservations (2026-12-28, agreed): the person sets a running device to switch itself off after some minutes; `Simulator.reserve_off`, person action
  `home.reserveOff`, or `byDevice: true` in the `revert` of a switch-on (set 3-8 s later in the same visit to the app, or by hand as the next action).
  Air conditioner: writes `samsungce.airConditionerReservation.reservations`; name, empty list and limit of 10 as in the two records; the entry (id,
  startTime, operations = switch off, enabled, oneTimeSchedule; REPLACED 2026-12-29 by the form of a real wall unit, see Schedules below) as in the public definition of the system units (`samsungce.systemAirConditionerReservation`, status
  proposed) [assume: wall units the same; startTime = when it runs; a one-time entry leaves the list when it has run]. Its command name is not public: `command` null.
  Purifier and TV: no such attribute in the records read (two purifiers, one TV of 2017), so setting it writes nothing. TV: on the TV itself, up to 180 min (Samsung support).
  All three: at the minute a line `switch` off (purifier `percent` 0) by actor `device`; `reason` "reservation" is our addition to the format, as for floor heating.
  Switched off by hand before: the timer of TV and purifier ends, the air conditioner's entry stays until its time [assume]. One off time counted from now a device; on-reservations and
  weekly ones: built 2026-12-29, see Schedules below. Whoever has set one does not switch the device off at bedtime or because a room is unused;
  at leaving home it is checked as usual. A switch-on with byDevice is allowed just before sleep but not just before leaving, unless keepOn is given too.
  Check [ours]: tests/test_port.py TestReservation; 063 with a bedtime rule "bedroom 25 C or more -> 23 C for 40 minutes", 14 days in July: on by hand, reservation 3-10 s later,
  off after 40 min 6 of 6 times, 4 of them asleep; ground truth `done_by_device`. No profile uses it yet: when a person takes the timer instead of switching off (cooling at bedtime, TV on the
  sofa) belongs to the agent (open_tasks 28). p63_a stays switched off by the person.

- Switching on just before leaving or sleep: the habit decides (2026-12-28, found through the user's question). The minimum-time
  rule (30 min for heating) also stopped people whose habit is to keep the heating on while away or asleep. Now a planned
  departure or sleep only counts if the habit switches the device off at that moment: heating (keep / lower, or keep below
  keepWhenOutdoorBelowC), cooling (keep), and a window opened for heat by someone who sleeps with it open. One year, before -> after:
  heating switch-ons skipped 063 262 -> 0, office 315 -> 129, remote 182 -> 26, retiree 83 -> 63; heating kWh/m2 063 26.4 -> 28.6,
  office 66.9 -> 69.8, remote 64.6 -> 67.5, retiree 82.6 -> 82.7. The 30 minutes stay an assumption. Not there yet: switching
  the heating on from the phone on the way home; deciding on the spot (agent stage).

- Calls, texts and notifications from outside: the mechanism (2026-12-28, agreed: they come from outside like the weather, the
  agent decides what to do). `smarthome_sim/incoming.py` with its own random numbers; amounts only in
  `smarthome_sim/incoming_events.json`, all PLACEHOLDERS (evidence: phone_events_evidence.md; nothing decided). Off by default;
  `--incoming [file]` switches it on, and the summary and the console say that the log is not for the benchmark while `placeholder` is true.
  - Notifications and texts: written at their own second whatever the person does; rules can react from the next minute on.
  - Calls: RINGING -> OFFHOOK -> IDLE, or RINGING -> IDLE if not picked up. Not possible while asleep, driving or in the shower; otherwise with
    probability `answering.answer`. A second call finds the line busy (no line in the log). The screen lights up. In a call the Phone app is in front, the
    app used before waits and comes back; falling asleep, another call and new phone use wait until the call is over.
  - Rain or snow notice of the weather app 10-60 min [placeholder] before a spell of the simulator's own weather begins; always right.
  - Not modelled: no missed-call notification, no second waiting call, do-not-disturb, clear-weather notice, parcels, opening an app because of a
    notification (needs the amounts), and a ringing phone does not wake anyone.
  - Checks: tests/test_incoming.py (7 tests); check_order.py rule C1. Off: logs identical to before (063, retiree, 30 days).
- Nights without sleep (2026-12-28). test_retiree had 34 nights a year without sleep. Cause: the market is 10.5 km away and was
  walked to (132 min); the way home was a fixed clock time, drawn before the arrival, so it had passed and the person stood at the
  market until the next day (34 outings of 24-29 h). Now: the way home starts from the arrival (event arrive + delayMinutes), the
  market is reached by bus, near errands (grocery, clinic, bank) on foot, and there is a later bedtime rule. Stays, shares and
  places are ours [assume]. check_profile.py (check_trips) now rejects a place with no way onward, an arrival after the way home was
  due and a missing or too late late-bedtime rule, and warns of walks over 60 min; check_habits.py lists NIGHT (noon to noon without
  2 h of sleep) and OUT (out over 18 h). [ours, 1 year] retiree: nights without sleep 34 -> 0, longest outing 29.1 -> 3.2 h, median
  outing 121 -> 93 min, outings 351 -> 374, heating 82.7 -> 85.4 kWh/m2 (probably the added nights at home); 0 order errors. The later bedtime
  rule was never needed in that year. test_remote got a later bedtime rule too (log unchanged); 063 and test_office unchanged.
  make_test_profiles.sh had fallen behind the profiles (building and curtain habits missing) and now rebuilds them exactly.
- A home and places of one's own (2026-12-28, agreed). Until now everybody lived at one coordinate and used one place of each kind
  (phone.py PLACES), and every log line carries the coordinates. Now `places` in the profile, written by pipeline/sample_places.py from
  Seoul open data (pipeline/input/seoul_places.csv.gz, made by build_place_data.py; no shop names): home = an apartment complex by its
  households, completed in the drawn year of the building; office = a dong by its workers times a weight per 10 minutes of travel, so
  that the times follow the 2023 survey; campus the same without student numbers [assume]; food shop = kind by the 2026 food survey, then
  the nearest, a large mart by exp(-km / 2.18) (mean of Suwon 2012); friend's and parents' home another flat [assume]; the rest the
  nearest of its kind [assume]. pipeline/input/person_places.json holds 100 people, one complex each. Without `places` nothing changes.
  Check, 100 people: under 20 / 20-40 / 40-60 / over 60 min to the office 13 / 49 / 25 / 13% (survey 13.9 / 46.9 / 25.6 / 13.5). Not used
  for fitting: straight mean home to work 8.2 km in the trial, 8.5 km in the capital area 2025. Weak: Suwon is not Seoul and 14 years old; our
  subway for the times; building names find only some markets, banks, post offices, cinemas, museums, churches; small parks of Nowon-gu
  missing. No data, so refused by check_profile.py: subway_station, bus_stop, parking_lot, hiking_trail, river_park.
  Rules changed to fit: 063 campus to library by subway, home 1-3 h after arriving, run in the park, market -> grocery store;
  test_remote weekend return from 16:45; test_retiree market by bus -> food shop on foot. [ours, 1 year, before -> after] away from home a day
  063 8.48 -> 8.16 h, office 9.61 -> 9.93, remote 1.52 -> 1.64, retiree 1.63 -> 0.90; heating 28.6 -> 28.8, 69.8 -> 68.0, 67.5 -> 67.4, 85.4 -> 86.0
  kWh/m2; p63_a true 21 -> 25 times, followed 16 -> 23 (one seed); no night without sleep; order errors 0 but one same-second case (32).
  Seen: the mode of travel is still written in the rule, so rides of under 1 km by road happen: 063 129 of 625, office 119 of 659, remote 96
  of 138, retiree 70 of 70 (open task 30).
- The phone's calendar (2026-12-28, agreed). 66 of the 235 patterns need a calendar event, and no log had one: only a clock time of today could
  be added. Built into phone.py: a repeating event is one event with one eventId and many occurrences, as in Android's calendar provider; it is
  logged once when added and gives a REMINDER at every start; one occurrence can be moved or deleted (an UPDATE / DELETE line with that
  occurrence's begin [assume]). An event that comes in by itself (a meeting the office puts in) gives an ADD line without the calendar app and
  without the screen going on. agent.py: phone.calendarAdd takes a date, "in n days" or "Tuesday next week" (weeks from Monday) and `repeat`;
  Update / Delete take the next occurrence, with series: true the whole. Conditions: also tomorrow's first event, place, a number in the title,
  length, several words, negate. Profile key `calendar`: what stands there without being typed in. Guests, kind, online or in person stand in the
  title or location: the received format has no field for them and is not changed. check_profile.py refuses a calendar condition without an
  event. Tests: tests/test_calendar.py. [ours] profiles without a calendar: logs identical (063, retiree, 30 days). test_office with five repeating
  events, 1 year, conditions of real patterns: 001a true 261 times, 002a 104, 013b 52, 017a 33; 0 order errors.
  Not modelled: whole-day events of the person's own, a second reminder some minutes before. Which events a
  person has comes with the personas.
- Public holidays (2026-12-28, agreed). The phone's calendar holds the 22 public holidays of 2026 as whole-day events of their own calendar
  (smarthome_sim/holidays.py; 16 fall on Monday to Friday). They give no log line: they were there before the log and have no start reminder. The agent
  counts a holiday as a weekend day: rules and patterns "on weekdays" do not run, "on weekends" run, also for laundry and the home base; rules that
  name days (mon, tue, ...) are not touched. Repeating calendar events on weekdays or in the Work calendar leave holidays out [assume: no data], `onHolidays`
  changes one of them, `worksOnHolidays` in the profile is for people who work then. [ours, 1 year, before -> after] days to campus / office / of
  work at home: 063 235 -> 225, office 255 -> 237, remote 251 -> 233; hours away on the 16 holidays a day: 063 10.8 -> 3.1, office 12.3 -> 2.9, remote 0.9 ->
  4.5; heating 28.8 -> 28.6, 68.0 -> 70.4, 67.4 -> 67.5, 86.0 -> 84.9 kWh/m2; p63_a true 25 -> 21, followed 23 -> 19 (one seed); 0 order errors, no night without
  sleep. Seen: no days of leave, and 063, a student, goes to campus all year without a vacation (open task 33).
- Air purifier (2026-12-29, agreed). Before: rated CADR 8.4 m3/min x fan percent x 0.4; the 0.4 was tuned to "30-74% less dust in 10 homes" (Wheeler et al.
  2024). That study's cut comes from 4 homes with smoke outdoors, leakage 10-23 at 50 Pa (Korean flats below: 1.7-4.8), CADR not given [read through an automatic
  summary, its table garbled]. Now the rated CADR is used as it is: dust coming in and moving to other rooms is what a home takes from it, and the rooms do
  that already. The step is exact (exp) instead of k dt; the cap of 0.5 a minute is gone.
  Same test as in the Korean flats of Toxics 2022, 10, 616 (living room + kitchen 85 m3, doors and windows shut, 300 ug/m3, 20 min, full fan; decay with minus without the purifier, share of
  rated CADR): measured 59-73% (flat of 2007), 89-92% (2018); ours 32% -> 74-75% (4room-A; 75-76% in 2room-A and 3room-A) [ours].
  [ours, 063, 1 year, 5 seeds, before -> after] 30 min at 60% in the evening takes the living room down by 41-44% -> 63-68% (median of each year); yearly mean
  11.4-12.1 -> 11.2-11.8 ug/m3; p63_a true 21 / 20 / 23 / 14 / 16 and followed 19 / 17 / 20 / 12 / 14 both before and after. The other three never use a purifier.
  Lived-in homes, not used for tuning (device, home and use mixed): Incheon 26 homes, daily medians 15.3 -> 8.8 (43%, Kim et al. 2020); US 26 homes 79% in the room, 58%
  in another (Aerosol Air Qual. Res. 2024, 230202); 41 trials 6-83% (Mendell et al. 2026, abstract). Ours on all day, shut, no cooking: 74 / 85 / 91% at 30 / 60 / 100% (4room-A).
  Assumed: fan percent = share of the rated CADR (the measured steps were 16 / 41 / 57 / 100% of it; which percent a device reports for them is not known); 8.4
  m3/min (65 m2 on the label) for everyone, while 8 models tested by the Consumer Agency in 2021 were 34-47 m2. Not reproduced: in the leaky flat with dirty air outdoors the lowest
  step kept only 27%. Seen: with the purifier off our dust falls 24-31% in those 20 minutes, the flat of 2018 about 10%, of 2007 20-40%; cause not looked for.
- Laundry drying indoors and water on cold glass (2026-12-29, agreed). Before: 2.2-2.9 kg of water left the laundry evenly over 8-12 h, on a cold balcony as in a warm
  room, until the air was at 100% RH; it took no heat; and vapour was lost to surfaces only from air at 100%.
  Now (house.py `PHYS["laundry"]`, `PHYS["glassWater"]`):
  - Speed: rate x dry kg x (g/kg the air holds at 100% - what it holds) x (share of the water left). Form and rate (18.4) from tests with a family's laundry in a climate chamber in Osaka
    (AIJ Kinki 2010): not dry in 18 h with outdoor air of 5 C, 18 h with indoor air of 20 C, 10.5 h with fans too. Its printed area "1280 m2/g" is read as 1.28 m2 per kg: at the
    room's start (15 C, 70%) that gives 59 g/kg h, the paper quotes 60. Its 18 h could not be repeated exactly, the room temperature is only in a figure.
    Other tests [ours, the same equation in their rooms]: closed 40 m3 room in France, 4 kg of towels, gone at 4 / 25 h: measured about 500 / under 1,500 g, ours 587 / 1,731, before 633 /
    2,128; aired home in Glasgow, 3.76 kg, 7 h: measured 2,000 g, ours 1,704. Rates that would fit them: about 10 and 28. No test in a Korean home was found.
  - Heat: 2,450 J per g from the room's air (the French room fell by 0.5-3.8 C).
  - Water: 3.6 kg of laundry (a usual load, Korea Consumer Agency test) x 0.53 = 1.9 kg; the tests gave 0.50-0.53 kg per kg. The old figure was a US table of 1988.
  - Glass: 0.094 x U x (inside - outside) colder than the room, vapour above its saturation goes there with 3 W/m2K (Lewis) and is wiped off. A single pane in Scotland, 1.22 m2, 5 h,
    22 / 2 C: measured 33 g at 60% RH and about a ninth at 50%; ours with the pane's measured 12 C 54 and 0 g. Every room with an outer window, also balcony and utility room. No frames.
  [ours, 1 year, before -> after, 063 / office / remote / retiree] hours until dry (median): summer 10.9 -> 15.9 / 9.0 -> 13.5 / 14.1 -> 18.2 / 10.9 -> 16.8, winter 13.1 -> 15.2 / 8.8 -> 9.8 /
  14.9 -> 17.1 / 12.0 -> 11.5; share of the drying time with the room at 99% RH or more in winter 58 -> 0 / 0 -> 0 / 60 -> 0 / 40 -> 0%; highest winter RH on the balcony 100 -> 84 / none / 98 -> 79 /
  100 -> 79, in the office living room 59 -> 51; winter median of the living rooms the same within 1%; heating 2,404 -> 2,379 / 3,803 -> 3,875 / 5,667 -> 5,695 / 8,570 -> 8,582 kWh.
  p63_a true, 5 seeds: 21 / 20 / 23 / 14 / 16 -> 24 / 16 / 19 / 19 / 20 (mean 18.8 -> 19.6): the person's days take another course, no trend. 0 order errors. tests/test_drying.py.
  Assumed: one load size for everyone; no effect of sun, fan or how the laundry is hung; in damp air laundry really stops short of dry (the cloth holds more water), not modelled.
- Top floor, first floor and the water of the floor heating (2026-12-29, agreed). Before: every flat had a warm neighbour above and below, whatever its floor; the water was always 60 C
  in flats permitted up to 2015 and 40 C after. Now (house.py):
  - Top floor (`building.floor` = `storeys`): the roof instead of the flat above, at the standard's maximum U for the year of the permit (`ROOF_FLOOR`; 1987 0.41, 2001 0.29, 2016 0.15). First floor: the
    basement instead of the flat below, floor U of the standard for parts not facing outdoors directly (1987 0.58, 2001 0.52, 2018 0.24) x 0.7, the standard's factor for them: 6.6 C below at
    0 C outdoors. Car parks under Korean flats in winter: 8.4 C (ramp type, 61% of 149 estates), -1.2 C (open pilotis, 18%) (KIEAE J. 25(6), 2025).
  - Water by the outdoor temperature: -10 C 60, 0 C 50, 20 C 40 (`WATER_C`, what KDHC advises; a builder -10 C 55, 10 C 45). For flats with their own boiler too [assume; the energy agency's advice about 55].
  Check [ours, January - March, the same four people put on a middle, top and first floor, trial of the same equations] more heating than on a middle floor: top +22 / +22 / +35 / +30%, first +27 / +28 / +34 /
  +29% (2023 / 2007 / 1995 / 1992). Others' calculations: top +15 and +6%, first +47 and +29%. Metered in one estate, two winters: middle 50 and 41 kWh/m2, first 96 and 68, top
  103 and 75 (Kim & Park 2022, search excerpt only, the page did not open): +66 to +106%. 71 Seoul flats: middle 5,521 kWh a year less than the first floor, 4,399 less than the top (regression, Lee et al. 2019). Ours is
  smaller than the meters; not tuned, they hold each home's habits too.
  [ours, 1 year, before -> after, 063 / office / remote / retiree] heating 2,379 -> 2,511 / 3,875 -> 3,738 / 5,695 -> 7,660 / 8,582 -> 8,551 kWh. test_remote lives on 16 of 16 (1995): +35%, winter living room
  20.3 -> 19.2 C, heating switched on 1,499 -> 2,040 times. The others change by the water alone: winter living room 22.5 -> 22.9 / 20.4 -> 20.0 / 21.9 -> 21.6 C. p63_a true, 5 seeds, 24 / 16 / 19 / 19 / 20 ->
  22 / 22 / 28 / 16 / 17 (mean 19.6 -> 21.0, no trend to be read). Order checks 0. tests/test_floors.py. Of the 100 drawn homes 4 are on the first and 2 on the top floor.
  Not done: sun on the roof (a top floor in summer is likely hotter than ours) and the night sky; which homes have a boiler of their own and what they set it to.
- One app in front (2026-12-29; found by the user: a flaw of the phone, not only of the agent). Before: the phone took a calendar event, a sent text, a photo, a call or a SmartThings command whatever
  app was in front, and "close the app" closed whichever app that was. So the end of one phone use closed the app of another: 299 / 100 / 235 / 35 times a year (063 / office / remote / retiree, 0.5-1.5% of the
  closings), a game or a film for the most part; the calendar case of test_office 2026-01-14 was one of them. Now (phone.py):
  - `IN_APP`: these actions are refused unless their app (`APP_FOR`) is in front. What comes by itself (texts and calls received, the other side hanging up, invitations) needs no app. Setting a device's off time in
    the phone app goes through the phone too (`reserve_home`).
  - `close_app(package)` closes only that app, and only if it is in front. `phone.closeApp` has an optional `package`; without it, the app the rule itself opened.
  - Agent (`app_went_back`): if another app came to the front between opening an app and doing the task in it, the person goes back to it first (2-5 s). In eight runs of a year (two versions of the four people) it was needed once (test_remote, the case of open_tasks 25).
  Check [ours, 1 year]: order checks 0, with a new one, F5 (texts sent and calls made only in their app). Screen on 8.41 -> 8.25 / 6.30 -> 6.10 / 6.12 -> 5.90 / 4.56 -> 4.52 h a day, apps in front 7.40 -> 7.57 / 5.37 -> 5.43 /
  4.90 -> 4.97 h: the screen no longer stays on with no app after a phone use whose app had already been left. tests/test_apps.py; the calendar test asks for the calendar in front again.
  Left for the agent (open_tasks 30): it still starts two things at once (a phone use begins during a game).
- Sun on the roof of a top floor and shade of the wall round a window (2026-12-29, agreed). Now (house.py):
  - `roof_air`: the roof feels the outdoor air + 0.04 x (0.7 x horizontal sun - 4.5 x 11 K), ISO 13790 11.3: warmer in the sun, 2 C colder at night. 0.7: weathered grey concrete reflects 0.23-0.36 (Levinson & Akbari 2001,
    table read in a search excerpt); all roofs bare concrete [assume; green waterproof paint reflects 0.11, a Korean thesis]. Roof surface on our hot days 55 C at 36 C outdoors; measured concrete 53 C at 35 C (Korea, 30 July 2023).
    Trial [ours, July, windows shut, nobody home], living room of the top floor against a middle floor: -0.1 -> +0.2 C (1995), +0.5 -> +0.8 C (2023); with green paint +0.4 / +0.9; windows open about 0.1 C less apart. Measured with the
    openings shut: +1.2 to +2.2 C (Choi 2004, abstract only; days and homes not known). Ours is smaller; not tuned.
  - `revealM` 0.10: the glass stands 0.10 m behind the face of the wall [assume; walls 150-200 mm with 100-150 mm of the frame on them]. The wall above and beside it cuts the direct sun at the edges and the view of the sky
    (`recess_view`, two parallel rectangles), its sides give back 0.3. Not for the glass front of a balcony [assume] nor the living room window behind it. Office living room at noon -6% in June, -4% in January (0.20 m: -11 / -8%).
    So the missing shade was NOT why the office is bright in summer, as open_tasks 21 supposed; whether 1,000 lux is too bright is open: the simulated flats it was compared with may all have balconies.
  Check [ours, 1 year, phone change -> with sun and shade]: test_remote (top floor, 1995) mean of May - September +0.4 C in the living room and both bedrooms (time-weighted, one run each, so chance is in it; the same flat empty in July: roof +0.35, window shade -0.1 C; the median of log lines shows nothing, it counts changes,
  not time). Heating before the three changes -> after: 2,511 -> 2,549 / 3,738 -> 3,742 / 7,660 -> 7,557 / 8,551 -> 8,563 kWh. p63_a true, 5 seeds: 22 / 22 / 28 / 16 / 17 -> 20 / 18 / 27 / 18 / 17 (mean 21.0 -> 20.0, within chance). Order checks 0.
  tests/test_sun.py.
- Water left in the bathroom after a shower and the bathroom door (2026-12-29, agreed). Before: vapour the air could not hold disappeared, nothing stayed on the tiles, and the bathroom door was always closed: 90% RH after a
  shower fell to 31% in 15 min (January). A Norwegian thesis found the same fault in its model: steady after 40 min, 2-2.5 h in its own showers (NTNU 2018, abstract). Now (`PHYS["bathWater"]`):
  - 385 g stay behind after every shower: 310 g on 3.7 m2 of wall and 2.3 m2 of floor, 75 g in the towel (Newell; not said how it was measured; the same in every bathroom [assume]; a British damp guide says 200 + 100 g). They
    dry as laundry does: 3 W/m2K / cp x area x what the air lacks x the share still wet; the heat comes from the tiles.
  - The door is closed during the shower and then stands as the person leaves it: `showerHabits.doorAfter` closed / ajar (5 cm) / open, drawn from the optional weights `showerRanges.doorAfter`. Without it ajar: 2-10 cm is what fan makers and
    newspapers advise; what people do was not found [assume].
  Trial [ours, January, empty home, 11 min shower, fan 15 min longer], hours until the bathroom is within 5 points of its RH before, 063 / office: before 1.7 / 0.8; closed 14 / 14, ajar 7 / 11, open 2.6 / 4.8. The door decides more than the
  grams (310 g ajar: 5.7 / 8.1). Against the LH test flat in Sejong (bathroom 2.85 m2, 15 min of hot water, door opened after it; back in over 3 h without fan, within 45 min with a fan above 70% RH; bedroom up to 80%), a copy of it with
  assumed bedroom sizes and air changes: without fan bedroom up to 81-96% with the water, 66-69% without it: the water is needed. With the fan 166-219 min with the water, 26-43 without: ours is too slow there, the reason is not known; not tuned.
  Check [ours, 1 year, before -> after, 063 / office / remote / retiree]: bathroom winter mean 30 -> 39 / 33 -> 46 / 33 -> 39 / 26 -> 32% RH, share of winter at 70% or more 1 -> 7 / 1 -> 12 / 1 -> 7 / 1 -> 2%; living room winter mean
  23.9 -> 26.6 / 28.4 -> 34.9 / 20.9 -> 21.8 / 18.2 -> 18.8% (measured Korean flats 35%, families); heating 2,549 -> 2,578 / 3,742 -> 3,689 / 7,557 -> 7,582 / 8,563 -> 8,596 kWh. Days with 70% or more in the bathroom before
  07:30 (the condition of pattern p59_a) 43 -> 54 / 223 -> 228 / 15 -> 17 / 365 -> 365: the shower itself reached it already. p63_a true, 5 seeds: 20 / 18 / 27 / 18 / 17 -> 21 / 17 / 26 / 22 / 16 (mean 20.0 -> 20.4). Order checks 0. tests/test_bathroom.py.
- Humidifier: tank and timer (2026-12-29, agreed). There are humidifiers in SmartThings: Miro SmartHome is on the list of supported devices, and Samsung's shop sells one of them (4.5 L).
  - Tank 4 L (3.8-4.4 L in the four ultrasonic ones the Korea Consumer Agency tested; all 13 stop without water): 13 h on high. Empty, the humidifier switches itself off (Miro manual MPH5000: power off 30 min after; here at once) and the log
    shows `off`, source device, reason `no_water` [assume: no line for the empty tank itself; none found for SmartThings, though Miro's own app shows it]. Switched on empty it stops again within a minute.
  - Filling: `person.fillHumidifier`, at the humidifier, no line. Nothing calls it yet: when to fill (fresh water every day, as the KDCA advises, or on seeing it stopped, only from the same room) belongs to the agent. Until then
    nobody may own a humidifier in a profile: it would stay empty after 13 h (open_tasks 2).
  - `home.reserveOff` for the humidifier: 60, 240 or 480 minutes (Miro's timer, as in an unofficial SmartThings driver for it), by hand or in the app. The five humidifier patterns run 25-40 min, so there the person switches it off.
  The physics reference changed for this reason: its script runs a humidifier on high for longer than the tank lasts.
- Schedules (2026-12-29, agreed): a device switches itself on or off at a set time, once or every week on chosen days (`smarthome_sim/schedules.py`). Air conditioner,
  floor heating, purifier, humidifier, light, lamp and TV: on and off; robot vacuum: start. An "on" may bring settings (setpoint, fan speed ...). Set, changed, paused
  or deleted only in the SmartThings app (`Phone.schedule_home`, `reschedule_home`, `unschedule_home`; engine actions `home.schedule`, `home.changeSchedule`, `home.cancelSchedule`).
  When due, nobody has to be home or awake; it also runs on public holidays (a device knows the weekday only) [assume]. A device already in that state writes nothing.
  - In the log: the device's own line, actor `device`, `reason` "reservation", in home log and phone log, the same as off reservations. The mark is OUR choice (user, 2026-12-29:
    not to be asked of Samsung Research now): event-formats-v3.json has none, and what a real log shows when a SmartThings routine switches a device is not known to us.
  - Air conditioner: the list `reservations` is now written as a real wall unit has it. Source: a record of two schedules made in the SmartThings app, in the test of an open
    program (fursonek/smooth, pull request 1546): `id` from "0", `enabled`, `operations` [`triggerTime` in UTC, `commands` in the order switch, mode, fan, setpoint], no
    `startTime`, no `oneTimeSchedule` (what we had guessed from the system units on 2026-12-28 was wrong). Weekly: `daysOfWeek` ["Mon", ...] and the commands `addReservation`,
    `updateReservation`, `deleteReservations`, `enableReservations`, `disableReservations` are from that program's code, not from the record. Up to 10; the off time counted from now is one
    of them. [assume: a one-time entry leaves the list when it has run; a free id is used again.] We have no fan mode, so none is written.
  - Other devices: SmartThings keeps the schedule, the device has no attribute for it, so setting one writes no line. "Heat in n hours" (`sim.heatingTimer`) stays as it was.
  Check [ours]: tests/test_schedules.py; nobody uses one yet, and four profiles, 45 days from January 1 and from July 1 each, give the same phone log (384,263 lines) and ground truth as before, byte for byte. Who sets one, for what and how many people do: the agent stage (open_tasks 28); not in the vocabulary until then.
- Phone battery (2026-12-31, agreed). Before: 0.25% a minute with the screen on, 0.03% off, 1% a minute on the charger, the same for everyone and without a source; at 1% it simply went on.
  - Per model (`PHONES`, profile `phone.model`, drawn by pipeline/sample_phone.py, every model equally likely [assume]): endurance at 2.5 / 4 / 7 h of use a day and minutes to 80 and 100%
    (DXOMARK): S24 68 / 49 / 31 h, S24 Ultra 81 / 56 / 34, A55 (here Galaxy Quantum5) 83 / 57 / 35, A35 72 / 49 / 30, S22 50 / 35 / 22. `rates()` solves them for two rates by least squares and gives
    every measured endurance back within 4% [ours]. Screen off is a laboratory value; real use may be higher (Guo 2017: 3% an hour, older phones). Music 3% an hour on top [assume]. Age of the battery: left out.
  - Runs out: what is running ends with its lines (music, Bluetooth, app, screen, WiFi) [assume: closed in order]; the format has no line for "off". While off: no line of the phone, no steps, no use of
    apps, no calls; devices by hand work and stay in the home log. An alarm would not ring: agent stage.
  - On again only when somebody presses the button: a Galaxy does not start by itself on the charger (Samsung Members td-p/29993465). The agent does it right after plugging in.
    Then: all home lines of the time it was off, `timestamp` = when it happened, `collectedAt` and `context` = when the phone got them; messages arrive now; missed calls leave nothing.
    SmartThings keeps the lines on its server, about 7 days by what its users write (2015-2023, no statement by Samsung found); older ones are lost. That our collector asks for them is OUR choice.
    No POWER_CONNECTED line when it was off at plugging in [assume].
  - `elapsedRealtimeNanos` counts from the last start of the phone, 3 days before the log [assume]; until now from the first of the month, which gave lines of different months the same `dedupeKey`.
  Check [ours, 4 profiles, 1 year, before -> after; 063 / office / remote / retiree]: time at 1% 17.2 / 7.2 / 5.2 / 2.4% -> 0.2 / 0 / 0 / 0; days that reach 1% 357 / 234 / 202 / 89 -> 29 / 1 / 1 / 4;
  level when plugged in at night, median 1 / 1 / 1 / 15 -> 22 / 43 / 40 / 53; ran out 26 / 0 / 1 / 4 times, longest wait of a line 2.2 h; same key twice 232 / 208 / 16 / 98 -> 0; order checks 0; the home log of
  office is the same byte for byte. 063 has the screen on 8.2 h a day and charges only at night. tests/test_battery.py.
- Robot vacuum (2026-12-31, agreed). Its battery falls 1% a minute while cleaning and is written every 5%. `previousValue` and the `status` of its lines showed the value of a minute ago, which
  no line had told (99 written, then 95 -> 94); now the last value written (99 -> 94). Same for the state the rules and the app see. A paused robot goes back to its station after 20 min
  (Samsung's 2026 Bespoke AI Steam: about 20 min; samsungsvc.co.kr/video/4601395), with source device; before it stood there for ever. Started again before that, it goes on with the same cleaning
  (45 min in all) instead of a new one [assume]. Check [ours, test_remote, 1 year]: the same lines at the same times as before (270,979 home lines); battery lines with a wrong previousValue 3,246 -> 0,
  robot lines whose status contradicts the last value told 390 -> 0. No robot was paused in that year, so the pause is checked by the tests only. tests/test_robot.py.
  Charging (same day): 300 min from empty to full instead of 50 (no source): Samsung's own figure, 240-300 min by model (VR7MD977xx) and 300 for the 2026 one. Test_remote, 1 year: a cleaning of 45 min
  is charged again in 140 min on average, 24 before. Running time stays 100 min (Samsung 70-180 by setting). Fixed: told to start while running, it no longer begins a new 45 min.
- New flats and the induction hob (2026-12-31, the user's decision: a home with everything connected is a new one). Replaces the ages of 2026-12-24 and the gas range of 2026-11-21.
  - Year: 2020-2025, drawn by the households completed in Seoul in each year (seoul_places.csv.gz: 36,573 / 36,374 / 23,979 / 25,434 / 25,011 / 11,995). 100 people: 21 / 23 / 14 / 11 / 22 / 9, 100 different
    complexes. Profiles: 063 2023 -> 2025, office 2007 -> 2023, remote 1995 -> 2021, retiree 1992 -> 2020; homes and places drawn again. All have a ventilation unit. check_profile.py: before 2020 is an error.
    House.py keeps the older standards, unused.
  - Hob: 4.07 kW of gas x 32% / 85% reaching the pot (ENERGY STAR) = 1.53 kW; 40% to the air, 30% to moisture (Building America, electric range): 0.61 kW and 0.46 kW (0.68 kg/h), before 1.22 and
    0.81; no CO2. PM2.5 of the food as before.
  - Switches itself off after 90 min. Samsung: 6 / 5 / 4 / 1.5 h without a touch at level 1-3 / 4-6 / 7-9 / 10-15. Our hob has no level; taken as 10-15 since cookings are short (year logs: median 7-11
    min, longest 87) [assume], counted from switching on [assume].
  - Cannot be switched on from the app, only by hand; off from the app works (Samsung's hobs with smart control; Korean rules bar remote starting) [assume: every home has such a hob].
  - Check [ours, 4 profiles, 1 year, before -> after; 063 / office / remote / retiree]: heating kWh/m2 30.4 / 68.3 / 91.0 / 85.0 -> 31.4 / 25.6 / 17.3 / 27.1; highest kitchen CO2 3,050 / 3,317 / 5,434 / 3,552 ->
    1,296 / 1,733 / 1,438 / 1,312 ppm; living room Dec-Feb 23.2 / 20.8 / 18.9 / 21.6 -> 23.3 / 22.3 / 21.2 / 22.7 C, CO2 1,019 / 993 / 679 / 700 -> 907 / 1,058 / 1,172 / 1,021 ppm (tighter flats); hob forgotten
    when going out, remote: 240 -> 90 min; p63_a conditions true 22 -> 25 times; order checks 0. tests/test_hob.py.
  - Heating against others: no measured use of flats of 2020 or later found. A calculated block (kieae.kr/xml/17626) needs 32 kWh/m2 in its middle flats; ours 17-31, so on the low side. All of Seoul, metered,
    median 87-101 in 2014-2019 (jkiaebs N8Nx, mostly older flats).

## 13. Open tasks

See `docs/open_tasks.md` (rewritten 2026-12-23).

## References


| Short name | Reference | Used for | Read |
|---|---|---|---|
| De Gids & Phaff 1982 | de Gids W., Phaff H. Ventilation rates and energy consumption due to open windows. Air Infiltration Review 4(1), 1982; equation as quoted in "Calculation methods for single sided natural ventilation - now and ahead" (Aalborg Univ.). https://vbn.aau.dk/ws/files/284948171/Calculation_methods_for_single_sided_natural_ventilation_now_and_ahead.pdf | open-window airflow | review paper |
| Liu 2022 | Liu S. et al. Study on the Dynamic Natural Ventilation Rates of Occupied Residence. E3S Web Conf. 356 (ROOMVENT 2022). https://www.e3s-conferences.org/articles/e3sconf/pdf/2022/23/e3sconf_roomvent2022_03058.pdf | measured airflow with windows open | web summary |
| Lee 2016 (hood) | Lee Y.-G. Characteristics and Management of Particulate Matter from Kitchen Cooking in Apartment Buildings. Air Cleaning Technology 29(1), 2016. https://koreascience.kr/article/JAKO201654942433477.pdf | hood removes 80-90% of cooking PM2.5 | web summary |
| Lee 2017 (hood) | Lee M., Jeong M., Kang M. Characteristics and Management of PM2.5 Emission on Cooking Condition. JCCT 4(1), 2017. https://koreascience.kr/article/JAKO201810256456089.pdf | hood airflow stage 1 0.018 m3/s | web summary |
| Lim 2012 | Lim T. S., Lim H. S., Koo J.-O., Kim G. Assessment of the Daylighting Performance in Residential Building Units of South Korea through RADIANCE simulation. KIEAE J. 12(2), 2012. https://koreascience.kr/article/JAKO201230360544423.pdf | daylight factors per room | web summary |
| Chun & Bae 2005 | Chun C.-Y., Bae N.-R. A Study on Acceptable Thermal Comfort Zone and Resident Behavior of Operating Cooling Devices in Apartments. KJACR 17(5) 477-486, 2005. https://koreascience.kr/article/JAKO200520828120793.page | switch-on / switch-off room temperature | abstract |
| Yun 2020 | Yun et al. Indoor Thermal Environment Long-Term Data Analytics Using IoT Devices in Korean Apartments. IJERPH 2020. https://pmc.ncbi.nlm.nih.gov/articles/PMC7579249 | cooled / not cooled room temperature, summer indoor vs outdoor | web summary |
| Lee 2010 (airing) | Lee Y.-J. Characteristics of Behavior for Ventilation and Maintenance for Ventilation Equipments by Multi-family Housing Residents. J. Korean Housing Assoc. 21(5), 2010. https://koreascience.or.kr/article/JAKO201011949345964.pdf | airing counts, minutes, times | web summary |
| Cho & Choi 2013 | Cho J.-H., Choi Y.-J. The Indoor Thermal and Air Environment of General Apartment Houses during Winter in Cheongju City. KIEAE J. 13(3), 2013. https://kieae.kr/xml/01166/01166.pdf | winter airing | web summary |
| Yoon 2011 | Yoon K.-C., Yun G., Kim K.-S. Comparison of Measurement and Calculation Model of Solar Luminous Efficacy for All Sky Conditions in Seoul. J. Korean Solar Energy Soc. 31(6) 86-94, 2011. https://koreascience.kr/article/JAKO201111436239621.page | daylight 126 lm/W global, 127 diffuse, measured in Seoul | abstract |
| An 2022 | An S. M. 면역건물 구현을 위한 공동주택 단위세대의 빛 환경 특성 분석. KIEAE J. 22(5) 35-44, 2022. https://doi.org/10.12813/kieae.2022.22.5.035 | average daylight factors of an 84 m2 LH flat | web summary |
| Lim 2013 | Lim T. S., Lim J. H., Kim B. S. Space study on Lighting Performance For Residential Buildings By using Simulation Analysis. KIEAE J. 13(3) 97-104, 2013. https://doi.org/10.12813/kieae.2013.13.3.097 | noon light in March, June, December | search excerpt |
| Kim 2021 | Estimation of Infiltration Rate (ACH Natural) Using Blower Door Test and Simulation. Energies 14(4), 2021 (author list not checked). https://www.researchgate.net/publication/349191535 | leakage / 30 for Seoul flats, 39 Sejong | web summary |
| Shim 2023 | Shim C., Hong G. Airtightness Assessment under Several Low-Pressure Differences in Non-Residential Buildings. Energies 16(19) 6845, 2023. https://www.mdpi.com/1996-1073/16/19/6845 | tracer gas against ACH50 in Korean rooms | web summary, 2/3 of the page |
| Chung 2006 | Chung H.-H. et al. A Study of Natural Infiltration Phenomenon in Apartment Buildings. SAREK Conf., 2006. https://www.koreascience.or.kr/article/CFKO200608505188923.do | SF6 infiltration in new flats | abstract |
| Yun 2020 | Indoor Thermal Environment Long-Term Data Analytics Using IoT Devices in Korean Apartments: A Case Study. IJERPH 17(19) 7334, 2020. https://pmc.ncbi.nlm.nih.gov/articles/PMC7579249/ | T, RH, CO2 of 8 Seoul flats over a year | web summary |
| Persily 2017 | Persily A., de Jonge L. Carbon dioxide generation rates for building occupants. Indoor Air 27, 868-879, 2017. https://pmc.ncbi.nlm.nih.gov/articles/PMC5907511 | a person's CO2 | companion paper |
| Lunden 2014 | Lunden M. M., Delp W. W., Singer B. C. Capture Efficiency of Cooking-Related Fine and Ultrafine Particles by Residential Exhaust Hoods. Indoor Air, 2014. https://www.osti.gov/servlets/purl/1136776 | hood capture of burner CO2 | abstract |
| PAR 2019 | Unscreened indoor to outdoor ratio and screened empirical infiltration factor of fine particle at an apartment (authors and full title not checked). Particle and Aerosol Research, 2019. https://www.koreascience.or.kr/article/JAKO201911563200458.pdf | share of outdoor PM2.5 in a closed Korean flat | web summary |
| Kang 2019 | Characteristics of cooking-generated PM10 and PM2.5 in residential buildings with different cooking and ventilation types. Sci. Total Environ., 2019. https://www.sciencedirect.com/science/article/abs/pii/S0048969719308034 | cooking emission, 30 Korean homes | abstract |
| Seoul homes 2026 | Residential indoor air monitoring to assess long-term exposure to air pollution in susceptible populations. Environ. Health, 2026. https://link.springer.com/article/10.1186/s12940-026-01334-3 | indoor PM2.5 by season | search excerpt |
| K-IOP | Comparison of Personal or Indoor PM2.5 Exposure Level to That of Outdoor (K-IOP Study), 2023. https://www.researchgate.net/publication/373531537 | indoor PM2.5 medians | search excerpt |
| Cooking 2025 | Transport and distribution of cooking-emitted particles in a residential environment. J. Asian Arch. Build. Eng., 2025. https://www.tandfonline.com/doi/full/10.1080/13467581.2025.2602300 | emission by dish, field mean | search excerpt |
| Wallace 2013 | Wallace et al. 2013, PM2.5 in 58 Canadian homes, as cited in https://escholarship.org/content/qt6tj6k06j/qt6tj6k06j.pdf | settling 0.60 (0.34-1.19) an hour | secondary |
| SeoulTech 2017 | Variation of Heating Load and Window Transmitted Solar Radiation Energy According to the Distance between Apartment - Focused on Flat-Type Apartment. KIEAE J. 17(6), 2017 (authors not checked). https://kieae.kr/_PR/view/?aidx=12494&bidx=934 | distance x 1.5: sun +17%, heating -15% | abstract |
| Choi 2009 | Choi D.-S., Do J.-S. Residential environment by arrangement of apartment buildings. KIEAE J., 2009. https://www.koreascience.kr/article/JAKO200930360544993.pdf | distance rules 1.0H and 0.8H in Seoul | search excerpt |
| Windows 2013 | Heating load by window composition (authors and title not checked). J. Korean Solar Energy Soc., 2013. https://koreascience.kr/article/JAKO201303840303691.pdf | shading coefficients of windows in 58 certified complexes | web summary, table garbled |
| Kim 2008 | Kim G., Noh J.-W. Daylight of window systems by layout of apartments. KIEAE J. 8(1), 2008. https://koreascience.or.kr/article/JAKO200830360545375.pdf | visible transmittance 78% clear pair, 73% low-E pair | search excerpt |
| K-apt 2026 | Storeys of 3,164 complexes in Seoul by completion (Next Ground, K-apt data). Sisa Journal e, December 2026. https://www.sisajournal-e.com/news/articleView.html?idxno=425577 | storeys by age | news |
| Balcony 2003 | Condensation in apartments, field survey of 189 flats, January - March 2003 (report, title and authors not checked). https://www.codil.or.kr/KNfile/original/RK/OTKNRK011175/convert//OTKNRK011175.pdf | balcony temperature between indoors and outdoors | web summary |
| Balcony 2015 | Study of measures against condensation in apartments (report, authors not checked). https://www.codil.or.kr/filebank/original/RK/OTKCRK150066/OTKCRK150066.pdf | balcony temperatures of 39 flats | search excerpt |
| Heat 2014 | District-heated flats: measured and simulated heating energy (authors and title not checked). Korean J. Air-Cond. Refrig., 2014. https://koreascience.kr/article/JAKO201405458145708.pdf | balcony air change 1.1 an hour | search excerpt |
| Yoon 2007 | Yoon J.-H., An Y.-S., Kim B.-S. 확장형 발코니 공동주택의 창호종류에 따른 결로 및 온열환경에 관한 연구. KIEAE J. 7(5) 87-92, 2007. https://koreascience.kr/article/JAKO200730360545457.pdf | clear double glazing integrated U 2.407 W/m2K | PDF (section 2.1, table 2) |
| Economist 2018 | The Economist, 2018-01-28, on Korean apartment balconies (URL not kept) | balconies within 1.5 m left out of the floor-area ratio | article, read 2026-11-22 |
| Jo 2011 | Jo D.-K., Yun C.-Y., Kim K.-D., Kang Y.-H. A Detail Survey of Horizontal Global Radiation and Hours of Bright Sunshine for the Installation of Solar Photovoltaic System in Korea. J. Korean Solar Energy Soc. 31(3), 2011. https://koreascience.or.kr/article/JAKO201128451816195.pdf | Seoul monthly horizontal irradiation (table 3) | web summary |
| Lee 2014 | Lee W.-J., Kang E.-C., Lee E.-J., Shin U.-C. A Study on the Calculation of Thermal Consumption Unit of Apartment. KJACR 26(8) 388-393, 2014. https://koreascience.kr/article/JAKO201428854482525.pdf | measured comparison (heating + hot water, built 1991-2008) | web summary |
| Jin 2019 | Jin H. S. et al. Analysis of annual EUIs by end-use in apartment units (2017-2018). E3S Web Conf. 111, 04013 (CLIMA 2019). https://www.e3s-conferences.org/articles/e3sconf/pdf/2019/37/e3sconf_clima2019_04013.pdf | heating / hot water split (71 Seoul flats) | web summary |
| Kim 2005 | Kim S.-M., Park B.-Y., Sohn J.-Y. Evaluation of the Performance and the Energy Consumption Characteristics of Heat Recovery Ventilators in Apartments, 2005. https://koreascience.or.kr/article/JAKO200520828120913.page | ventilator heat recovery 46% | abstract |
| Lee 2016 (vent.) | Lee E.-T. Regulations and Technology Trends of Ventilation Systems in Apartment Housing. Air Cleaning Technology 29(1) 32-42, 2016. https://koreascience.kr/article/JAKO201654942433481.pdf | 47.5% use the unit (Gallup 2011), reasons | web summary |
| Equipment rules art. 11 | Rules on Building Equipment Standards art. 11, annex 1-5 (commentary: nepla.ai, yugacrew.com) | 0.5/h ventilation, 60% filter | commentary pages, not the statute |
| Samsung service dryer | [Samsung dryer] dryer course functions. https://www.samsungsvc.co.kr/solution/1052607 | dryer standard course time (9 kg) | web summary |
| Flobul | Flobul/smartthings-capabilities (GitHub, 2026-05): 548 capability definitions fetched from the SmartThings API (328 standard) | device definition names | repository cloned and read |
| Winbush 2025 | Winbush A., McDuff D., Hernandez J., et al. Smartphone use in a large US adult population: Temporal associations between objective measures of usage and mental well-being. PNAS 122(43) e2427311122, 2025. https://doi.org/10.1073/pnas.2427311122 | unlocks and app time per person | full PDF (user) |
| Appiah 2026 | Appiah K. N., Adu N., Singh D. K. Using Fixed-Effects Panel Models to Assess Within-Person Variation in Smartphone Unlocks from Continuous Sensing. J. Technology in Behavioral Science, 2026. https://doi.org/10.1007/s41347-026-00691-7 | day-to-day variation (StudentLife 2013, 47 students); some internal inconsistencies noted | full PDF (user) |
| arXiv 2609.24477 | Beyond Screen Time: Demonstrating the Value of App Activity Logs to Understand User Behavior Further. arXiv 2609.24477 (2026), https://arxiv.org/html/2609.24477v1 | share of sessions under 40 s (Denmark, 13-17, iOS, 2024) | web page |
| Common Sense 2023 | Common Sense Media. Constant Companion: A Week in the Life of a Young Person's Smartphone Use. 2023. https://www.commonsensemedia.org/sites/default/files/research/report/2023-cs-smartphone-research-report_final-for-web.pdf | pickups (median 51), 4.5 h, notifications (US 11-17, 2022) | web summary |
| Hintze 2014 | Hintze et al., UbiComp 2014 (title and co-authors not checked). https://ins.jku.at/publications/2014/Hintze_2014_UbiComp.pdf | glances (locked use), session lengths | web summary |
| Bohmer 2011 | Bohmer M., Hecht B., Schoning J., Kruger A., Bauer G. Falling Asleep with Angry Birds, Facebook and Kindle. MobileHCI 2011. https://www.brenthecht.com/papers/bhecht_mobilehci2011_sleepbirds.pdf | apps per use, first and next app, app session 71.6 s | web summary |
| Device Analyzer 2017 | How to Measure Sessions of Mobile Device Use? arXiv 1711.09408. https://arxiv.org/pdf/1711.09408 | session definition (unlock to lock), sessions per day | web summary |
| Turner 2019 | Turner L. et al., Royal Society Open Science, 2019 (Cardiff University news): https://www.cardiff.ac.uk/news/view/1462214 | 87 app switches a day (53 people) | news page |
| Rana 2016 | https://www.cl.cam.ac.uk/~acr31/pubs/rana-smartphoneuse.pdf | app starts 38 a day, foreground median 88 min (Norway 2013-14) | web summary |
| Samsung timeout | Samsung UK support: How to stop your Galaxy phone screen going dark or timing out. https://www.samsung.com/uk/support/mobile-devices/how-to-stop-your-galaxy-phone-screen-going-dark-or-timing-out/ | default 30 s, max 10 min | web page |
| Samsung apps | Samsung Korea, preinstalled apps of SM-F966N. https://www.samsung.com/sec/consumer/mobile/Apps/SM-F966NDBEKOD/ | base app list | web page |
| WiseApp 2024-11 | MTN news 2024-12-17. https://news.mtn.co.kr/news-detail/2024121714574174615 | most used apps in Korea by monthly users and time | web page |
| WiseApp 2025 | Electronic Times 2025-12-30. https://m.etnews.com/20251230000083 | KakaoTalk and YouTube per user | web page |
| WiseApp 2025-04 | Newsspace. https://www.newsspace.kr/mobile/article.html?no=6969 | music app shares in Korea | web page |
| WiseApp 2024-05 | Newsis 2024-06-09. https://mobile.newsis.com/view/NISX20240609_0002765600 | app time and launches totals | web page |
| data.ai 2022 | Daum news 2022-05-16. https://v.daum.net/v/20220516134848801 | 5.2 h a day in Korea | web page |
| Bokuk 2019 | Digital Times 2019-12 (news on two Bokuk humidifiers). https://www.dt.co.kr/article/11287688 | 100 / 200 / 300 mL/h, 40 / 20 / 13 h | web page |
| Airmade AMH-7000 | User manual. https://slashpage.com/airmade-amh-7000/5r398nmnjyg6pmvwje7y | 126 / 160 / 190 mL/h; auto stops at 60% | web page |
| KCA humidifiers 2025 | Korea Consumer Agency, comparison of 13 humidifiers, 2025-10-30. https://www.korea.kr/briefing/policyBriefingView.do?newsId=156724174 | highest step 182-606 mL/h | search excerpt |
| LG HydroTower | LG support. https://www.lge.co.kr/support/solutions-20154187210815 | auto 30-70% in 5% steps, factory setting 50% | search excerpt |
| Philips HU5710 | User manual | default 50% | search excerpt |
| Levoit 6000S | User manual. https://manuals.plus/levoit/6000s-superior-smart-evaporative-humidifier-manual | auto: fan step by distance to the target | search excerpt |
| Park 2007 (humidifier) | Effects of Ultrasonic Humidifier on the Change in Relative Humidity of Indoor Apartment during Wintertime. J. Korean Society of Environmental Administration 13(1) 25-34, 2007. https://www.dbpia.co.kr/journal/articleDetail?nodeId=NODE01409693 | one humidifier, 32- and 51-pyeong flats | abstract only |
| Myatt 2010 | Modeling the airborne survival of influenza virus in a residential setting: the impacts of home humidification. Environmental Health 9:55, 2010. https://doi.org/10.1186/1476-069X-9-55 | 160 g/h in a bedroom (model) | abstract only |
| Vereecken 2011 | Vereecken E., Roels S., Janssen H. In situ determination of the moisture buffer potential of room enclosures. Postprint, 2011. https://backend.orbit.dtu.dk/ws/portalfiles/portal/5209758/Postprint%202011-In%20situ%20determination%20of%20the%20moisture%20buffer%20potential%20of%20room%20enclosures.pdf | water taken up by a real room | web summary |
| One-room RH 2010 | Winter thermal and air environment of one-room houses of university students (Korean, 10 homes; authors not checked). https://koreascience.kr/article/JAKO201031559292283.pdf | daily range of RH | web summary |
| Moisture storage | Evaluation of the Effective Moisture Penetration Depth Model for Estimating Moisture Buffering in Buildings. https://www.osti.gov/servlets/purl/1219896 | stores of 10-25 times the room air (a 2001 study) | search excerpt |
| Gallup 2025 | Gallup Korea, kitchen/environment/health appliances ownership 2025. https://www.gallup.co.kr/gallupdb/reportContent.asp?seqNo=1595 | air conditioner 98%, purifier 66%, humidifier 39%, dishwasher 24%, oven 21% | web page |
| Toxics 2022 a | The Actual Efficacy of an Air Purifier at Different Outdoor PM2.5 Concentrations in Residential Houses with Different Airtightness. Toxics 10(10), 616, 2022. https://doi.org/10.3390/toxics10100616 | purifier in Korean flats: share of rated CADR by step and airtightness | full text |
| Kim 2020 | Kim S. et al. Association between Peak Expiratory Flow Rate and Exposure Level to Indoor PM2.5 in Asthmatic Children. IJERPH 17(20), 7667, 2020. https://doi.org/10.3390/ijerph17207667 | 26 homes in Incheon, purifier with / without filter | full text |
| AAQR 2024 | Real-World Effectiveness of Portable Air Cleaners in Reducing Home Particulate Matter Concentrations. Aerosol Air Qual. Res., 2024. https://doi.org/10.4209/aaqr.230202 | 26 US homes, room of the purifier and another room | full text |
| Mendell 2026 | Mendell A. Y., Lee S., Siegel J. A. Contextual Factors That Impact the Performance of Portable Air Cleaners. Environ. Sci. Technol. 60(15), 2026. https://doi.org/10.1021/acs.est.5c12929 | 41 trials, 6.3-82.7% | abstract |
| Wheeler 2024 | Wheeler A. J. et al. Evaluating portable air cleaner effectiveness in residential settings. Public Health Research & Practice 34(1), 2024. https://www.publish.csiro.au/pu/Fulltext/PU19465 | the former tuning target, 30-74% | web summary |
| KCA 2021 | Korea Consumer Agency, air purifiers, 2021-20. https://www.consumer.go.kr/user/ftc/consumer/cnsmrBBS/79/selectInfoRptDetail.do?infoId=A1078784 | label area of 8 models, 34.0-47.2 m2 | web summary |
| Osaka 2010 | Drying time of clothes and hygrothermal environment in room of the indoor drying based on actual measurement. AIJ Kinki branch, 2010. https://kidsdesign.jp/pdf/08_datasheets.pdf | drying equation and rate, six conditions | web summary |
| France 2025 | Indoor laundry drying: Full-scale determination of water emission rate and impact on thermal comfort. Indoor Environments, 2025. https://www.sciencedirect.com/science/article/pii/S2950362025000189 | water given off over 60 h, fall of the room temperature | web summary |
| Porteous 2012 | Porteous C. D. A. et al. Domestic laundering: Environmental audit in Glasgow. https://radar.gsa.ac.uk/2646/1/MEARU_EPSRC_paper_0513p1v9.pdf | 285 g/h over 7 h from 3.76 kg | web summary |
| Baker | Research into the thermal performance of traditional windows (Historic Scotland). https://filetransfer.nashville.gov/portals/0/sitecontent/MHZC/docs/Sustainability%20and%20Preservation/Research%20into%20the%20thermal%20performance%20of%20windows.pdf | water collected from a single pane | web summary |
| KCA 2020 | Korea Consumer Agency, drum washers, as reported by YTN 2020-12-07. https://www.ytn.co.kr/_ln/0102_202012072112076690 | usual load 3.6 kg | news |
| Kim & Park 2022 | Kim S.-J., Park D.-Y. Study on the Variation in Heating Energy Based on Energy Consumption from the District Heating System, Simulations and Pattern Analysis. Energies 15(11), 3909, 2022. https://doi.org/10.3390/en15113909 | metered heating by floor | search excerpt |
| Lee 2019 | Lee S.-J. et al. Residential End-Use Energy Estimation Models in Korean Apartment Units through Multiple Regression Analysis. Energies 12(12), 2327, 2019. https://www.mdpi.com/1996-1073/12/12/2327 | heating by floor, regression, 71 flats | web summary |
| Hong 2003 | https://www.hapt.co.kr/news/articleView.html?idxno=1469 | heating by floor, calculated (Kyung Hee University) | news |
| KDHC water | https://www.hapt.co.kr/news/articleView.html?idxno=159841 | supply water by outdoor temperature | news |
| U history | https://ecoehouse.or.kr/introduce/introduce_6.jsp | roof, floor, wall and window standards 1979-2013 | web summary |
| KIEAE 2025 | KIEAE J. 25(6), 2025. https://www.kieae.kr/_common/do.php?a=current&b=11&bidx=4179&aidx=46162 | winter temperature of car parks | web summary |
| Choi 2004 | Choi D.-H. Top-floor indoor climate in summer with the openings shut. J. Korean Solar Energy Society 24(4), 45-53, 2004. https://www.kci.go.kr/kciportal/landing/journalArticleList.kci?vol_isse_id=VOL000000013&sere_id=000882 | top floor against middle floor, summer | abstract |
| Levinson 2001 | Levinson R., Akbari H. Effects of composition and exposure on the solar reflectance of Portland cement concrete. LBNL-48334, 2001. https://www.osti.gov/biblio/820773 | reflectance of weathered concrete | search excerpt of a table |
| ISO 13790 | ISO/FDIS 13790, 11.3 and 11.3.5. https://www.sysecol2.ethz.ch/OptiControl/LiteratureOC/ISO_07_FDIS_13790_ApprovalDraft.pdf | sun on opaque parts, radiation to the sky | search excerpt |
| Roof surface 2024 | KAIS spring conference 2024, poster 304. https://www.kais99.org/jkais/springNfall/spring2024/poster/2024_spring_304.pdf | measured concrete surface temperature | search excerpt |
| Green roof paint | Doctoral or master's thesis, cool roofs. https://scienceon.kisti.re.kr/srch/selectPORSrchArticle.do?cn=DIKO0014071371 | reflectance of green waterproof paint 0.112 | abstract |
| Window frame | Designjig column on window fitting in flats. https://www.designjig.com/columns | wall thickness and frame on it | web summary |
| NTNU 2018 | Moisture production in buildings, master thesis, NTNU. https://ntnuopen.ntnu.no/ntnu-xmlui/handle/11250/2572905 | humidity after showers, model against experiment | abstract |
| LH Sejong | Evaluation of effects of the humidity level-based auto-controlled centralized exhaust fan systems, Sustainability. https://pdfs.semanticscholar.org/a6ef/7a2debc69ade967fe1af687f7ddf42365b5a.pdf | shower with and without exhaust in an LH test flat | web summary of the full text |
| Newell | A Report on Moisture Control in Homes, part 1. https://buildequinox.com/files/HandlingHumidity_Part1.pdf | water left on walls, floor, towel | web summary |
| KCA 2025-18 | Korea Consumer Agency, humidifiers, 2025-18 (consumer.go.kr) | tank sizes, stop without water | search excerpt |
| smooth PR 1546 | fursonek/smooth, pull request 1546, crates/core/src/ac.rs (github.com/fursonek/smooth/pull/1546, commit 540180b, 2026-12-29) | record of two schedules of a real wall unit; names of days and commands | the code file read; the page itself could not be opened |
| DXOMARK battery | dxomark.com battery tests: samsung-galaxy-s24-battery-test, -s24-ultra-, -a55-5g-, samsung-galaxy-a35-5g, -s22-exynos- (read 2026-12-31) | endurance and charging times of five phones | web summary |
| Samsung service robot vacuum | 2026 Bespoke AI Steam, how to pause. samsungsvc.co.kr/video/4601395 (read 2026-12-31) | a paused robot goes back to its station after about 20 min | web summary |
| Samsung robot vacuum figures | VR7MD977xx: argos.co.uk/product/5790755 and samsungaci.com (300 min), sammobile.com (240-300 min, up to 180 min running); 2026 model VR70F00SGG: shortstar.kr/review/1791029973, a shopping review page (300 min) (read 2026-12-31; samsung.com/sec itself not found) | charging time of the robot | web summary |
| Samsung service induction hob | samsungsvc.co.kr/solution/42374 (read 2026-12-31) | the hob switches itself off by level | web summary |
| Samsung induction, smart control | zdnet.co.kr/view/?no=20240329092203 (2024-03-29); Samsung Members r1_33763395 (2025-06) | remote starting barred, remote switching off on some models | web summary |
| ENERGY STAR induction | energystar.gov, 2021-2022 Residential Induction Cooking Tops | share of the energy that reaches the pot: gas 32%, induction 85% | web summary |
| Guo 2017 | Guo Y. et al., IEEE Access 2017. https://yaoguopku.github.io/papers/Guo-Access-17.pdf | battery life and share of energy in use, 80,000 users | web summary |
| ST history | community.smartthings.com/t/29517, /27473, /249266; r1.community.samsung.com td-p/29993465 | about 7 days of lines on the server; a Galaxy stays off on the charger (users) | web summary |
| Miro manuals | https://gomiro3.dothome.co.kr/pdf/MPH5000.pdf , https://gomiro3.dothome.co.kr/pdf/nr08_manual.pdf | what it does without water | search excerpt |
| Miro driver | Unofficial SmartThings Edge driver. https://github.com/adminkcs/miro-aeb-driver | switch, mode, timer 1 / 4 / 8 h | search excerpt |
| ST devices | https://partners.smartthings.com/supported-devices | humidifier: Miro SmartHome | search excerpt |
| Gallup 2023 | Gallup Korea, Market70 2023 (7). https://www.gallup.co.kr/gallupdb/reportContent.asp?seqNo=1439 | washers, dryer 35%, robot vacuum 15%, TV 99%, AI speaker 18% | web page |
| AgentSense | AgentSense: Virtual Sensor Data Generation Using LLM Agents in Simulated Home Environments. AAAI. https://arxiv.org/abs/2506.11773 | related work: synthetic data validated on real HAR data | abstract |
| Tian 2021 | Tian Y., Zhou K., Pelleg D. What and How long: Prediction of Mobile App Engagement. ACM TOIS, 2021. https://arxiv.org/abs/2106.01490 | tap task time: weather-app use 33% / 67% quantiles 6 s / 23 s (section 3.3) | web summary (first 100k chars) |
| Starner 2004 | Starner T. E., Snoeck C. M., Wong B. A., McGuire R. M. Use of Mobile Appointment Scheduling Devices. CHI 2004 extended abstracts. https://faculty.cc.gatech.edu/~thad/p/030_20_DPP/chi04_use_of_mobile_appointment_scheduling_devices.pdf | input task time: PDA appointment total 37.7 s (Table 2) | web summary |
| Palin 2019 | Palin K., Feit A. M., Kim S., Kristensson P. O., Oulasvirta A. How do People Type on Mobile Devices? Observations from a Study with 37,000 Volunteers. MobileHCI 2019. https://www.repository.cam.ac.uk/items/809c909b-9301-4cad-955d-998bdce7e0e0 | input task time: mean 36.2 wpm | abstract |
| Android docs | Emulator console https://developer.android.com/studio/run/emulator-console ; netsim https://developer.android.com/studio/run/emulator-networking-advanced ; Android 10 privacy (clipboard) https://developer.android.com/about/versions/10/privacy/changes | emulator decision | web pages |

Not read (could not open): Ferreira et al. 2014 micro-usage (41.5%, only as cited in arXiv 2609.24477; its threshold not checked);
PMC11303118 (daily smartphone use and sleep, adolescents); Ohme et al. 2021 (iOS Screen Time data donations, abstract only).

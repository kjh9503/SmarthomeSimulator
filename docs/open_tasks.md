# Open tasks (agreed to come back to)

Rewritten 2026-12-23 against the design notes (section 12) and the commits up to 17023c6. Finished items are removed;
their record is in docs/agent_design_notes*.md, section 12. Numbers changed with this rewrite (old 6 -> 6, old 6b -> 3).

## Waiting for a decision

(none; item 1, the neighbour slab U, was set to 0.624 on 2026-12-23)

## House physics

Agreed 2026-12-26: finish the simulator before the agent. Done means: temperature, humidity, CO2, PM2.5 and light each inside
the range measured in Korean homes, and the missing device functions built. Order: (1) winter light (done 2026-12-26), winter
humidity and CO2 (done 2026-12-27; the rest of 6 stays small); (2) PM2.5 (done 2026-12-27; purifier done 2026-12-29), sun and glass (done 2026-12-27), balcony (done 2026-12-28); (3) humidifier modes and water stored in walls and textiles (done 2026-12-28),
reservations (8, done 2026-12-28), incoming calls and messages (16). Moved to the agent: window opening width (3), balcony behaviour, laundry count (10).

2. Humidifier: steps done 2026-12-28. Tank and timer 2026-12-29. Left: nobody owns or uses one (23); BEFORE a profile gets one, the agent must fill the tank
   (`person.fillHumidifier`: fresh water every day or on seeing it stopped, per person), else it stays off after 13 h on high.
27. Humidity: water on cold window glass, heat and speed of drying laundry done 2026-12-29 (notes section 12). Left: window frames (they get wet before
    the glass); laundry that never gets quite dry in damp air; the size of a load by person; more store in a closet full of clothes.
3. How wide people open windows: we open half the glass every time. Habitual openings measured 0.8-3 air changes an
   hour (Beijing bedrooms over 3 cm, Liu et al. 2022; Finnish rooms, Kayo & Suzuki 2023; Danish bedrooms at night,
   Fan et al. 2022). Open-window cooling itself was checked against Fitzner & Finke 2012 and is not an error (notes,
   2026-11-26).
4. Balcony: behaviour not built: inner side closed when the AC is on (for all); laundry inside while the AC runs
   (personal); laundry brought in during heating; outer window left open when leaving in summer (personal); short airing
   while heating or cooling. Glass and winter temperature checked 2026-12-28 (notes). Left: outer windows replaced in old
   flats, area from sqrt(living area), 35% daylight at its sensor, summer without a Korean measurement.
6. Moisture sources without measured data: hand dishwashing, floor mopping, plants (BS 5250 values only);
   water left after a shower: done 2026-12-29 (notes section 12); left there: why our bathroom dries slower than the LH test flat with a fan,
   how people leave the bathroom door. The rest of winter humidity went to the persona list (14).
7. "Cooling at 100% RH" seen once: not reproduced (85-90% at 16 C on three older commits). Deferred by the user.
8. Off reservations of the air conditioner, purifier and TV: done 2026-12-28 (notes section 12). On-reservations and
   weekly ones for eight kinds of device, and the entry of a real wall unit: done 2026-12-29 (notes section 12, Schedules). Left: what a real
   log shows when a SmartThings routine switches a device (we write actor device, reason reservation, our own choice); the weekly form of an
   entry seen only in a program's code; routines with other conditions than a time.
9. Wifi router `connectedDevices` is our own attribute name: to be marked in the docs (agreed, not done).

31. Places (done 2026-12-28, notes section 12: every person has their own home and places from Seoul open data). Left: small parks of Nowon-gu;
    markets, banks, post offices, cinemas, churches only partly found; student numbers of the campuses; how far people go to a neighbourhood
    supermarket, a cafe or a restaurant (nearest one now); subway stations and bus stops (walking times are the same for all).
32. Once a year (test_office 2026-06-12 23:48:50) the lamp goes off in the same second as the sleep begins (check_order M8).

## Found by the re-run of 2026-12-30 (four profiles, one year each; nothing changed yet, waiting for the user)

34. Phone battery empties too fast and then goes on at 1%: time at 1% 17.2 / 7.2 / 5.2 / 2.4% of the year, days that reach it 357 / 234 / 202 / 89 (063 / office / remote /
    retiree). Screen on 0.25% a minute = empty in 6.7 h, idle 0.03% a minute = 1.8% an hour: no source for either (from the browser simulator). GSMArena's mixed active use for
    a Galaxy S24: 12 h 7 min. The phone never goes off at 0. Patterns with the phone's battery: p3_battery_shift, p30_a, p35_c, p37_b. When people plug in (one full charge
    a day, at 23-01 h, 063 at 0-9%) belongs to the agent.
35. Activity lines: `elapsedRealtimeNanos` (time since the phone was switched on) starts again on the first of every month, so 100 / 208 / 16 / 98 lines a year have the same
    `dedupeKey` as an earlier line of another month; removing doubles by that key would drop them.
36. Robot vacuum battery: `previousValue` is not the last value written (99 written, next line 95 -> 94): 3,354 lines, test_remote only.
37. Start of a run: every room is at 15 C and 18% RH on January 1 at 00:00; the living room reaches its January level after 21-44 h. The battery jumps from 80 to 100 in the first minute.
38. Robot vacuum paused by the person stays paused for ever (seen in the test with random use; nobody pauses it in the four years).
39. The stove switches itself off after 240 min whatever is on it (AUTO_OFF_MIN, our own assumption). A real gas range has no such clock: since 2014 every burner must have a
    sensor that cuts the gas before the pot's bottom reaches 300 C (koreascience JAKO201933248934892, KS B 8114 / KGS AB331). Without the sensor pork caught fire after 2,643 s, beef 2,819 s,
    tuna 6,492 s; fish and chicken not within 5,400 s (same paper). Induction: 1.5 to 6 h by level (samsungsvc.co.kr/solution/42374).
Evidence found for the plan (2026-12-30, proposed to the user, not agreed yet):
- 34: DXOMARK endurance at 2.5 / 4 / 7 h of use a day: Galaxy S24 68 / 49 / 31 h, A55 83 / 57 / 35 h. Solved for two rates [ours]: S24 9.9% an hour screen on, 0.5% off; A55 9.1 and 0.3 (from its
  4 and 7 h). 80,000 users (Guo et al., IEEE Access 2017): lasts 22.6 h, use 20% of the time and 45% of the energy = 10.0 and 3.0% an hour [ours], older phones. Screen on agrees; screen off is
  0.3-0.5 in the laboratory, more in real use. Replaying the four years with the S24 rates [ours]: days at 1% or less 355 / 232 / 200 / 88 -> 45 / 3 / 1 / 1.
  Nobody plugs in because the battery is low: only at bedtime. That is for the agent stage. 5% of sessions of 51 Galaxy S5 users ended at 0 (arXiv 1801.04069).
- 36: the battery really falls 1% a minute while cleaning; only every 5% is written. previousValue must be the last value written, not the value a minute ago.
- 38: Samsung's 2026 robot goes back to its station about 20 min after a pause (samsungsvc.co.kr/video/4601395).
Checked and nothing found: time order, app and screen on / off in pairs, two apps in front, speed of travel, presence in more than one room or with the phone away, device used by hand from
another room, other previousValue / status fields, field names against event-formats-v3.json, impossible values under random use of all devices (4 homes, 70 days).

## Person behaviour

33. AGENT STAGE (user, 2026-12-28): students' vacation. 063, a student, goes to campus 225 days a year, public holidays left out, because nothing
    says when the terms are. The agent has to live a vacation differently from a term. In the same way workers take no days of leave.

10. Laundry happens about half as often as drawn (063: 2 a week drawn, 57 washes a year): a wash slot (weekend morning,
    weekday evening) is skipped when the person is not home, not moved to another day.
11. Music pause, health entry, exercise: the choice "with the app or without" (agreed to be a probability), not built.
12. Phone use differs from the literature: one-app uses about 83% (Bohmer et al. 2011: 68.2%), uses under 5 s about 9%
    (49.8%); app time reaches 94-97% of the drawn target. App tap task time has a long tail (median 12 s, up to the
    600 s cap): check whether it looks right.
13. Idle-time activities: long lognormal tails (TV 5.3 h); activity weights have no data (time-use microdata from MDIS
    would give episode lengths). Layers B-D of the blueprint wait for layer A's results (open: background rules vs
    ground truth, one shared random stream).

## Making the data (LLM steps)

14. Persona list: none yet (`pipeline/personas.csv` notes are empty). Items moved there to be set per persona: the bathroom door after a shower
    (`showerRanges.doorAfter`); cooking
    times (0.7-0.8 a day vs three meals; 871 g a day, Choi et al. 2020); dryer share 55-85%, so racks 0.14-0.32 kg/day
    (indoor drying 1.22 kg/day a person, Zemitis et al. 2016); home size per person: our four live alone in 54-101 m2, so their air is
    drier than measured family flats (2026-12-27); combinations of
    habits such as test_remote's summer (never cools, never opens a window for heat, airs 0 times a day, home 93%:
    +5.2 K over outdoors).
15. Calendar: the phone side is done 2026-12-28 (notes section 12: dates, repeating events, events that come in, tomorrow's first event). Left:
    which events each person has, from the persona (66 patterns need one: 50 "starts within N minutes / before", 13 "now going on", 2 "today's
    begins by HH:MM", 1 "tomorrow's first"; 15 of them need a detail in the title or location: 005a 005b 008b 009b 010a 010b 013b 014a 016b 017b
    021b 027b 030b 047b 048a); the `prerequisites` of structured patterns have to become `calendar` entries of the profile; rare in ordinary life (limit 20
    a year, item 20): 015c and 022b flight, 027b dentist, 039a hospital.
16. Incoming phone events: the simulator can post notifications, ringing calls and SMS, but nothing triggers them.
    Agreed 2026-12-28: they come from outside, like the weather; the agent decides what to do with them. Evidence
    collected in phone_events_evidence.md; no amounts decided yet.
    Mechanism built 2026-12-28 (incoming.py, off by default, PLACEHOLDER amounts). Left: amounts and distributions (EmoPhone counts
    after 4 January 2027), opening an app because of a notification, parcels, clear-weather notice.
17. Time-of-day and seasonal probabilities: sources not looked for yet (deferred in October).
18. 063 is a partial profile (written to test one pattern). A full LLM-written profile has not been tried end to end.

20. Pattern counts: a pattern's conditions must be true at least 20 times a year (agreed 2026-12-23, provisional, no
    source): run each profile once and revise those below. 063's p63_a: 28 since the ventilation fix (2026-12-24).
    Still to decide: what to change when a persona's habits make its own pattern rare.
24. Air purifier: strength done 2026-12-29 (rated CADR as it is, checked against two Korean flats, notes section 12). Left: the size for each person
    (all have 8.4 m3/min = 65 m2; data stage, with 23); which percent a real device reports for its steps; with the purifier off our dust falls faster (24-31% in 20
    minutes, doors shut) than in a flat of 2018 (about 10%), cause not looked for.
21. Left of the sun (roof of a top floor and shade of the wall round a window: done 2026-12-29, notes section 12): is about 1,000 lux at summer noon
    in the living room of a flat without a balcony too bright? The shade was not the reason (-6%); a measured flat of that kind is needed. Which homes
    have a boiler of their own and its water temperature; roofs with green paint.

26. p63_a is true 21 / 17 / 26 / 22 / 16 times a year (5 seeds, mean 20.4, 2026-12-29; 18.8 to 21.0 in the runs before): around the agreed limit of 20,
    2 of five years under it. Decide when the patterns are structured.
22. Missing habits (agreed 2026-12-24): layer 1, tools/check_habits.py, is built. Next: layer 2, a common "is it still
    needed, does the room need something?" rule (dark rooms); then layer 3, an LLM
    reading sampled days.
28. When a person sets a device to switch itself off instead of switching it off (cooling at bedtime, TV on the sofa): the function is
    there (8), nobody uses it; share of people and nights to look for. The same for schedules at a set time, once or weekly (2026-12-29): who has
    one, for which device and when; then add `home.schedule` to the vocabulary and validator.
30. FIRST TASK OF THE AGENT STAGE (user, 2026-12-28). The agent does not decide: it runs separate rules at drawn times. When something
    ends or changes, nothing looks at the time, the place, the distance and why the person is there to choose what comes next.
    Seen as: test_retiree walked 132 min to the market (walk or bus drawn 50:50, distance not looked at), missed the minute of the
    way home and stood there until the next day, 34 nights a year; 063 walks 139 min from campus to the library; TV off and on
    again after 11 s; heating switched on just before leaving; subway to a cafe 100 m away (rides of under 1 km: 063 129 of 625 a year,
    test_retiree 70 of 70), because the mode of travel is written in the rule; test_remote goes to the gym with the stove on, 6 times a year (2026-01-16: on 18:50, out 19:07, off by the stove itself after 4 h, 5,388 ppm CO2); two things at once: a phone use begins
    while the person plays a game or types into the calendar (closing the wrong app by this, 35-299 times a year, was the phone's flaw and is fixed, 2026-12-29). The profile rules and checks of 2026-12-28 (way home after the
    arrival, later bedtime, check_trips, NIGHT, OUT) are a stopgap, not the solution. Next: compare ways to build the deciding and
    agree on one before any code. No more single rules for single symptoms.
29. `pipeline/structured_examples.json` ex3 uses a living-room speaker, a device the simulator no longer has: the validator rejects it.
23. Optional appliances (humidifier, oven, purifier, robot vacuum, air conditioner): ownership is only a free-text line in
    `notes`, and the test profiles have none. To make it a field the checker and the engine can read.

## Status not checked

19. Listed in the design notes' section 13 but not in this file since 2026-11-21, so whether they are done is not
    checked: the JS runner has no phone model; off probabilities that depend on the gap. Pattern-only cues and immediate
    response timing: still open (2026-12-23: in 063, 12 of 13 runs fire at 21:00 sharp, the start of the time window).

## Known limits (agreed, not to be fixed)

- No temperature differences inside a room (user, 2026-12).
- Doors to the utility room are closed (normal in real flats, user, 2026-12-10).
- Falling asleep in the living room (once a year) is not an error (agreed); wrong skips from deferred departures are not
  a problem (agreed 2026-11-04).

## On hold

- Browser JS simulator (`browser/smarthome-sim.html`): not maintained until the user asks. It still has the old
  appliance capabilities, the noise sensor, the laundry room name and no furniture; the parity test compares only the
  outdoor values it still shares (not daylight, temperature, humidity, noise).
- Master bathroom: no rule in 063 uses it (only sensor lines).
- Very short uses from a profile's own distributions; a second action too soon from another path; reverts of one rule
  acting on a device another rule changed since.

## Closed since the last rewrite (2026-11-21 -> 2026-12-23; details in the notes, section 12)

- Phone: one app in front, things done in an app only there, only that app closed (2026-12-29; was 25).
- Top floor: roof instead of a neighbour, sun and sky on it; first floor: basement; heating water by the outdoor temperature; shade of the wall round a window (2026-12-29).
- Water held by walls, furniture, bedding and clothes: 3.6 times the room air, 2 h, from a measured room (2026-12-28).
- Schedules: on or off at a set time, once or on chosen weekdays; the air conditioner's list as on a real wall unit (2026-12-29).
- Air conditioner: `switch` + `airConditionerMode` as real units report; off reservations of air conditioner, purifier, TV (2026-12-28).
- Humidifier: auto / low / medium / high as in SmartThings, 100 / 200 / 300 mL/h (2026-12-28).
- Balcony: single outer glass before 2000, checked against 189 measured flats (2026-12-28).
- Sun: shade of the block opposite and the balcony ceiling, glass by age (2026-12-27).
- PM2.5: comes with the outdoor air, settles, cooking drawn as frying or boiling (2026-12-27).
- Winter humidity and CO2: one air exchange for heat, moisture and CO2, leakage / 30, gas and breath CO2 (2026-12-27).
- Light in the rooms from the light on the window, 126 lux per W/m2 measured in Seoul (2026-12-26).
- Log order: all 20 checks of tools/check_order.py at 0 for the 4 test profiles (2026-12-17); the last one (F3, app-task
  steps out of time order) fixed 2026-12-10.
- Weather: day-to-day temperature anomaly (2026-11-26); outdoor humidity keeps its vapour pressure (2026-12-01).
- Neighbours above and below from measurement (2026-11-26).
- Air conditioner: coil, airflow and compressor from one model (2026-11-26); its fast cycling fixed by the furniture heat
  capacity (2026-12-16).
- Ventilation unit moisture recovery 59% (2026-11-26); bathroom exhaust fan (2026-12-01); dryer 600 W, no moisture
  (2026-11-27).
- Utility room (renamed from laundry, 2026-12-09): unheated rear balcony, glass from data, window as a device; kitchen
  windows by plan (2026-12-09/10).
- Bedroom smart curtains with curtainHabits (2026-12-10).
- Stored log: thresholds 0.5 C / 5%, report intervals, chip-level reading noise, no background lines (2026-12-02/04).
- Noise sensor and all sound levels removed (2026-12-17/23).
- Neighbour slab U 0.810 -> 0.624 (2026-12-23).
- Building age per profile with its insulation, leakage and heating water; heating switched off after the season
  (2026-12-24).
- Ventilation unit by minutes a day (2026-12-24); extract_vocabulary.py no longer reads the browser version; out-of-date
  README and 063 text (2026-12-24).

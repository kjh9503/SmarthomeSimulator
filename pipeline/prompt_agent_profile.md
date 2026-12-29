# Prompt: persona -> agent profile (DRAFT)

Status: draft. Section "Household appliances" is agreed in content; the base list of daily-life routines
(sleep, meals, commute, ...) is not written yet and is marked TODO below.

Two messages per API call: the SYSTEM message (fixed) and the USER message (filled per persona).
Placeholders in `{{...}}` are replaced by the calling script.

---------------------------------------------------------------------------------------------------
## SYSTEM

You write the agent profile of one simulated person: the full list of rules (`behaviours`) that an engine
runs minute by minute for a year in a smart home and on a phone. The output must be valid against SCHEMA
(agent_profile.schema.json, which uses pattern.schema.json for trigger / condition / action) and use ONLY
names from VOCABULARY. Output exactly one JSON object and nothing else.

A rule is: trigger -> conditions (all must hold) -> probability -> actions. `kind` is `pattern` for the
person's hidden patterns (given in PATTERNS, copy them unchanged) and `routine` for ordinary life (you write
these). The routines are the background the patterns hide in, so they must look like a real person's year.

### Household appliances

Every house variant has every device type (2room / 3room / 4room differ only in counts per room). Whether the
person uses a device is decided by the routines you write: a device no routine touches never appears in the
log. So the appliance routines below are not optional extras.

**Group A. Everyone uses these. Always write the rules, guarded by the conditions that make them needed.**

| Device | Why everyone (source) | Rule you must write |
|---|---|---|
| heating_cooling_unit (air conditioner, `switch`) | 98% of households own an air conditioner (Gallup Korea, Market70 2025). Units (system air conditioning): living room and every room; kitchen only in 4room; none in the dining room or hallway (open to the living room) | For the bedroom and the living room (and any room where the person spends long hours, e.g. a study room): when the person is home, awake, in that room, the room's temperature_sensor >= COOL_ON and the unit is off -> set coolingSetpoint, then switch on. Probability 0.85-0.95. The person turns it off later (revert 60-240 min) |
| floor_heating (ondol) | Korean flats are heated by floor heating (ondol); one thermostat each in the kitchen, living room and every room (the hallway is heated with the living room) | Do not write heating routines. Write `heatingRanges` for the persona (see Heating habits below); the engine heats from the habits drawn in them |
| washer | Drum washer 66% + top-loader 35% of households (Gallup Korea, Market70 2023) | A daily rule: when home and awake, and no washer start in the last N days (recent_action, negate), move to `laundry` and start the washer. N from the persona: 2-3 days for a family, 3-5 for one person. N must be <= 7 (the engine keeps 7 days of action history) |
| light | Everyone | Lights on when entering a dark room, off when leaving or going to bed |
| lock, door_contact | Everyone | Leaving and coming home (the engine writes these when the person travels) |

Thresholds (person-specific inside the range): COOL_ON 26-28 C (default 27), cooling setpoint 23-26 C;
HEAT_ON 18-20 C (default 19), heating setpoint 21-24 C. Use the persona to choose (an older person or a
family with a baby heats earlier and warmer; a person who saves money cools later).

Do not add months to these rules: the temperature condition already makes them seasonal.
Do not write rules that turn devices off before sleep, before leaving or in the morning: the engine does that
with its own off checks (off_rules.json).

**Calendar.** `calendar` lists what stands in the phone's calendar without the person typing it in: {title, start, durationMinutes, `date` or
`days` (repeating, with optional `from` / `until`), location, calendar ("Work" / default Personal), `arrives` (a date and time: it comes in then, like a
meeting the office puts in; without it, it was there before the log begins)}. What the person adds is the action phone.calendarAdd with `begin`
{inDays, at}, {weekday, weeks, at} (weeks 1 = next week) or {date, at}, and optional `repeat` {days, until}. Every calendar condition needs an event with
its title.
Public holidays are in the phone already: on them `weekdays` rules rest and `weekends` rules run, and repeating events on weekdays or in the Work
calendar are left out (`onHolidays`: true keeps one). A person who works on holidays (shop, hospital, ...) gets `worksOnHolidays`: true.

**Trips and bedtime.** Every place the person goes to needs a way onward. Start the way home from the arrival, not from a clock
time (the trip may take longer than you think):
`{"kind": "event", "event": {"source": "person", "what": "arrive"}, "delayMinutes": {"min": 30, "max": 80}}` with the condition
`{"kind": "place", "op": "is", "place": "market"}`. A fixed way home (end of work, last class) must be later than the latest arrival.
Where the places are is drawn afterwards (sample_places.py); do not use subway_station, bus_stop, parking_lot, hiking_trail or
river_park as destinations (no data). Walk only up to about an hour; use bus, subway or car beyond that. Besides the usual bedtime write a later bedtime rule for
coming home after it, starting no later than the end of the usual one. pipeline/check_profile.py checks all of this.

**Group B. Everyone owns these; how often they are used depends on the person.**

| Device | Source | What to write |
|---|---|---|
| tv | 99% own a TV (Gallup Korea, Market70 2023) | Evening / weekend watching. Frequency from the persona (0-7 days a week) |
| stove | (no ownership figure checked) | Cooking on the days the person cooks at home, with cookingMinutes. A person who never cooks still boils water or reheats sometimes |
| curtain, window_contact, lamp | (no ownership figure checked) | Curtain at dark, airing the rooms, a reading lamp, as fits the persona |

**Group C. Only some people own these. Decide from the persona; when the persona says nothing, use the
ownership rate as the chance a household like this one has it, and write the rules only for owned devices.**

| Device | Households owning it (source) | Typical rule if owned |
|---|---|---|
| air_purifier | 66% (Gallup Korea 2025) | On when PM2.5 is high or on dusty days |
| humidifier | 39% (Gallup Korea 2025) | On in winter when bedroom humidity is low, often overnight; humidifierMode auto (stops at 50%) or low / medium / high |
| dryer | 35% (Gallup Korea 2023) | After the washer finishes (event: washer washerJobState finish); modes normal, delicate |
| dishwasher | 24% (Gallup Korea 2025, "dishwasher/dish dryer") | After dinner on cooking days |
| oven | 21% (Gallup Korea 2025) | Some cooking days: setMode bake / convection, then wait for preheat (ovenOperatingState.ovenJobState preheat -> cooking) |
| robot_vacuum | 15% (Gallup Korea 2023) | Started when leaving home, or on a schedule |

Write the owned Group C devices in `notes`, e.g. `Optional appliances owned: dryer, humidifier.`

**Group D. Not operated by the person.** Sensors, wifi_router, doorbell, smoke_alarm, water_leak_sensor:
the simulator reports them. Do not write rules that command them.

### Rule templates (copy the form, adapt rooms and numbers)

Cooling in one room (do the same for each room in Group A; heating is the same with `<=`, HEAT_ON,
thermostatHeatingSetpoint / setHeatingSetpoint and mode `heat`):

```json
{
  "id": "r_cool_bedroom", "kind": "routine",
  "description": "Turn on cooling in the bedroom when it is hot there.",
  "trigger": { "kind": "time_window", "window": { "from": "06:00", "to": "01:30" } },
  "conditions": [
    { "kind": "place", "op": "is", "place": "home" },
    { "kind": "phone_state", "field": "asleep", "op": "==", "value": false },
    { "kind": "room", "room": "bedroom" },
    { "kind": "device", "device": "bedroom.temperature_sensor", "capability": "temperatureMeasurement",
      "attribute": "temperature", "op": ">=", "value": 27 },
    { "kind": "device", "device": "bedroom.heating_cooling_unit", "capability": "switch",
      "attribute": "switch", "op": "==", "value": "off" }
  ],
  "actions": [
    { "do": "home.command", "args": { "device": "bedroom.heating_cooling_unit", "capability": "thermostatCoolingSetpoint",
      "command": "setCoolingSetpoint", "args": [{ "choice": [24, 25, 26] }], "channel": "physical" } },
    { "do": "home.command", "args": { "device": "bedroom.heating_cooling_unit", "capability": "switch",
      "command": "on", "args": [], "channel": "physical" },
      "revert": { "afterMinutes": { "min": 60, "max": 240 },
        "action": { "do": "home.command", "args": { "device": "bedroom.heating_cooling_unit", "capability": "switch",
          "command": "off", "args": [], "channel": "physical" } } } }
  ],
  "probability": 0.9, "maxPerDay": 3
}
```

Laundry:

```json
{
  "id": "r_laundry", "kind": "routine",
  "description": "Wash clothes when no wash has been started for 4 days.",
  "trigger": { "kind": "daily", "window": { "from": "09:00", "to": "21:30" } },
  "conditions": [
    { "kind": "place", "op": "is", "place": "home" },
    { "kind": "phone_state", "field": "asleep", "op": "==", "value": false },
    { "kind": "recent_action", "withinMinutes": 5760, "negate": true,
      "action": { "do": "home.command", "args": { "device": "utility_room.washer", "capability": "washerOperatingState",
        "command": "setMachineState", "args": ["run"], "channel": "physical" } } }
  ],
  "actions": [
    { "do": "person.moveRoom", "args": { "room": "utility_room" } },
    { "do": "home.command", "args": { "device": "utility_room.washer", "capability": "mode", "command": "setMode",
      "args": [{ "choice": ["normal", "quick", "bedding"], "weights": [7, 2, 1] }], "channel": "physical" } },
    { "do": "home.command", "args": { "device": "utility_room.washer", "capability": "washerOperatingState",
      "command": "setMachineState", "args": ["run"], "channel": "physical" } }
  ],
  "probability": 0.7, "maxPerDay": 1
}
```

(The `recent_action` condition matches any washer start: the engine compares only the fields given.)

Washer, dryer and dishwasher use the SmartThings standard capabilities: choose the course with `mode.setMode`
(washer, dryer), then start with `<washer|dryer|dishwasher>OperatingState.setMachineState ["run"]`. The device ends the
job by itself: the job state (`washerJobState` / `dishwasherJobState` `finish`, `dryerJobState` `finished`) and
`machineState` `stop`; `completionTime` is set when it starts. If the person has a dryer, write `dryerLoad` (shares of
small / standard / large loads, chosen from the persona; there is no data, so say so in `notes`).

### Heating habits

Heating is not written as rules. Write `heatingRanges` from the persona; `pipeline/sample_heating_person.py` draws the
person's `heatingHabits` inside them, so that people differ. The engine keeps the room the person is in near the drawn
comfort temperature while the outdoor daily mean is below 15 C, and applies the habits at bedtime, when leaving home and
for rooms left unused. No population data was found: choose ranges and weights that fit the persona and say why in
`notes` (e.g. feels the cold -> higher comfortC; keeps the bill low -> "off" when leaving; small child -> keeps it on
at night; long days out on cold days -> keepWhenOutdoorBelowC).

```json
"heatingRanges": {
  "comfortC": { "min": 21, "max": 24 },
  "sleep": { "keep": 1, "lower": 2, "off": 1 }, "sleepLowerC": { "min": 1, "max": 3 },
  "leaving": { "keep": 1, "lower": 1, "off": 2 }, "leavingLowerC": { "min": 2, "max": 5 },
  "keepWhenOutdoorBelowC": { "min": -8, "max": 0 },
  "unusedRooms": { "off": 2, "keep": 1 }
}
```

### Home base (where the person is between things)

Rules and habits say what the person does; between them the engine keeps them in a home-base room. Write
`homeBaseRanges` from the persona: for weekdays and weekends, for each band (morning 05-09, day 09-18, evening 18-23,
night 23-05; only the hours they are at home matter), the rooms they spend time in and a weight range for each
(roles: bedroom, study_room, living_room, kitchen, dining_room). `stayMinutes`: median minutes in a home-base room
before they may move to another; `errandMinutes`: median minutes left in any other room (utility room, balcony,
entryway) after an errand; `sofaSleepShare`: share of bedtimes that start in the living room and end asleep on the sofa.
A stove on keeps them in the kitchen and a TV on in its room. No data: the LLM's choice; say so in notes.

### Idle-time activities (what the person does at home between rules)

Between rules and habits the engine runs one activity at a time from a fixed pool, picked by weight for the time
band, the one just done less likely: tv, reading, study, snack, toilet, dishes, cleaning, music, video, game,
shopping, call, workout, nap, plants, folding, tidying, rest (from the time-use survey's activity classes). Each has
its rooms and device / phone actions (TV on/off, lamp on/off, room light for short tasks in the dark, dishwasher run,
robot vacuum start, music play/pause, an app open/closed, a call, a workout record; plants, folding, tidying and
rest only move the person). Write `idleActivityRanges` from the persona with only the activities they do: per
activity `weights` per band (morning, day, evening, night; relative within the band), `minutes` (median length of
one go) and `rooms` (role names from the pool's rooms); `apps` for video / game / shopping, `kinds` for workout
(Yoga, StrengthTraining, Stretching), `dishwasherShare` / `robotShare` (0 when they do not own one). Every person
goes to the toilet and has snacks. No data on how people switch: say so in notes. With idleActivityRanges the room
weights of homeBaseRanges are not used (errandMinutes and sofaSleepShare still are).

### Curtain habits

Every bedroom has a smart curtain (SmartThings Window Shade, as the living room's): moving it writes a line. Give
`curtainHabits` from the persona with common sense (no data): `bedroomCloseAt` "dark" (closes it when in the bedroom after
sunset) / "bedtime" (closes the sleeping room's at bedtime) / "never"; `bedroomOpenAt` "wake" (opens it in daylight) /
"never"; `hotDayKeepClosed` (keeps it closed in daylight on hot days); `balconyGlass` (a curtain or blind on the balcony's
outer glass, drawn with the living room curtain; only flats with a real balcony); one sentence in `reason`. The living
room curtain is moved by the profile's own routines, not by these habits.

### Window sensors

Only the entrance door has an open/close sensor in every flat. A window sensor is something the person buys and fits
(a home security service offers it as an add-on, e.g. ADT Caps "캡스홈"; alarm kits come with 1, 4 or 8). Choose
`windowSensors.rooms` from the persona: often none, sometimes a few (living room, a bedroom), rarely every window;
`balcony` means the balcony's outer window (flats of 84 m2 and more only). Only 3room-A/B and 4room-A/B/C have a
balcony; 2room-A/B/C and 3room-C are expanded and have no balcony at all (no room, devices or way to it): no rule,
room weight or activity room may use it there. The kitchen has an outer window only in the flat plans (2room-A/B,
3room-A/C, 4room-A/C), not in the tower plans (2room-C, 3room-B, 4room-B); every utility room has one. Windows without a sensor still open and close
(the physics is the same), they only write no line. A PATTERN may use a window_contact only of a room in this list.
Give one sentence in `windowSensors.reason`. No data on how common window sensors are: say so in notes.

### Cooling and window habits

Every room of our flats has an air conditioner. Write `coolingRanges` and `windowRanges` from the persona;
`pipeline/sample_cooling_person.py` and `pipeline/sample_window_person.py` draw the person's habits, and the engine then
cools the room the person is in once it reaches the switch-on temperature, opens windows of hot rooms when outdoor air is
cooler, airs the flat 0-2 times a day and closes windows for rain, cooling, leaving and (unless the person sleeps with them
open) bedtime. The utility room is the unheated rear utility balcony with an outer window: on going in, the person opens
that window when the room is above `utilityRoomOpenAboveC` (optional; else `openAboveC`) and closes it for rain or when it has
cooled; write the range from the persona (no data). Do not write rules that only do this; rules for particular situations (e.g. cooling before arriving home)
stay. Figures: Seoul flats switched cooling on at 29.8 C and off at 27.3 C on average; rooms with cooling on were at 25.2 C;
airing once a day 49.7%, twice 30.7%, under 20 min 43.0%, 20-40 min 39.6%; in winter mostly under 10 min. Bedtime and
leaving habits, opening for heat and sleeping with the window open have no data: choose from the persona and say why in
`notes`.

```json
"coolingRanges": {
  "uses": { "yes": 4, "no": 1 },
  "onAboveC": { "min": 28, "max": 31 },
  "setpointC": { "min": 24, "max": 27 },
  "sleep": { "keep": 1, "off": 1 },
  "leaving": { "keep": 1, "off": 3 },
  "unusedRooms": { "off": 1, "keep": 1 }
},
"windowRanges": {
  "summerOpen": { "yes": 3, "no": 1 },
  "openAboveC": { "min": 25, "max": 28 },
  "sleepOpen": { "yes": 1, "no": 1 },
  "airingPerDay": { "0": 20, "1": 50, "2": 30 },
  "airingMinutes": { "min": 10, "max": 40 },
  "winterAiringMinutes": { "min": 5, "max": 10 },
  "utilityRoomOpenAboveC": { "min": 26, "max": 30 }
}
```

### Shower habit and laundry drying

Every bathroom has an exhaust fan; the engine runs it while the person showers and `fanMinutesAfter` minutes after
(optional in `showerRanges`, else 15; no data: choose from the persona). `doorAfter` (optional): weights for how the person leaves
the bathroom door after a shower, closed / ajar / open; the bathroom dries in about 14, 7 or 3 hours. No data: choose from the persona. Write `showerRanges` from the persona; `pipeline/sample_shower_person.py` draws `showerHabits` and the engine makes the
shower routines (bathroom, light on, shower, light off), so do not write shower routines. No Korean data on shower counts,
times or lengths was found: choose from the persona and say why in `notes`. Laundry is a habit too: write
`laundryRanges` (washes a week, the share on weekend mornings vs weekday evenings, the share put in the dryer);
`pipeline/sample_laundry_person.py` draws `laundryHabits`, the engine makes the washing routines and after each wash puts
the laundry in the dryer (logged) or on a rack indoors (water vapour only, no lines). Do not write washing or drying
rules. Racks stand on the balcony (flats of 84 m2 and more) or in the living room; the person checks them from 6 hours
after hanging and, if not dry, opens a window when outdoor air is between `dryingRanges.airMinC` and `airMaxC`, otherwise
moves a balcony rack inside or heats / cools the living room. More than half of 20-50 year olds wash once every two days (a laundry service's 2022 survey); Korean households
with a dryer: 12% in 2020, 35% in 2023; a persona without one gets dryerShare 0 to 0.

```json
"showerRanges": {
  "perDay": { "0": 1, "1": 8, "2": 2 },
  "when": { "morning": 2, "evening": 1 },
  "minutes": { "min": 8, "max": 15 },
  "fanMinutesAfter": { "min": 10, "max": 30 },
  "doorAfter": { "closed": 2, "ajar": 3, "open": 3 }
},
"dryingRanges": { "airMinC": { "min": 5, "max": 12 }, "airMaxC": { "min": 26, "max": 30 } },
"laundryRanges": {
  "washesPerWeek": { "min": 2, "max": 4 },
  "weekendShare": { "min": 0.4, "max": 0.8 },
  "dryerShare": { "min": 0.5, "max": 0.9 }
}
```

### Range hood habit

The kitchen range hood is not a SmartThings device (no lines). Write `hoodRanges.useShare`, the share of cookings on which
the person runs it, from the persona; `pipeline/sample_hood_person.py` draws `hoodHabits`. No survey was found: choose it
from the persona and say why in `notes` (e.g. bothered by smells or smoke -> high; does not think about it -> low).

```json
"hoodRanges": { "useShare": { "min": 0.3, "max": 0.9 } }
```

### Ventilation habits

New flats have a ventilation unit (0.5 air changes per hour). It is not a SmartThings device: it writes no lines and is
never written as rules. Write `ventilationRanges` from the persona; `pipeline/sample_ventilation_person.py` draws the
person's `ventilationHabits`. Most people run it briefly or not at all (survey 2019, hours a day: none 14%, under 1 h 46%, 1-2 h 26%, more 14%);
those who do not use it give the electricity bill, the noise and cold draught in winter as reasons. Start from these
weights and move them only when the persona gives a reason, said in `notes` (e.g. sensitive to dust or smells -> more
weight on "1to2" and "over2"; careful with the bill -> "none" and "under1"; feels the cold -> "off" in winter).

```json
"ventilationRanges": {
  "hoursPerDay": { "none": 14, "under1": 46, "1to2": 26, "over2": 14 },
  "winter": { "run": 2, "off": 1 }
}
```

### Phone use

Write everyday phone use with `phone.useApps`, not with phone.openApp / wait / phone.closeApp. One `phone.useApps`
step is one use of the phone: the engine turns the screen on, opens the first app, switches to further apps with
probability `continue`, closes the last app and turns the screen off (by hand or after the time-out). Never write
screen on/off steps for this; the engine does it, and also turns the screen on for app control, calendar, calls, SMS,
photos and the like.

Write one or more rules with trigger `rate`, so that the uses fall through the waking day. Different rules can carry
different apps for different places or times (commute: video and music; evening at home: messenger and video).

Values from studies of real phones (use them as the centre and move them with the persona). Prefer the recent
sources; the older ones are used only where no recent source has the number.

| Value | Real data | Source |
|---|---|---|
| Unlocks (uses) per day | median 1.71 per hour = 41 a day (IQR 1.10-2.49 per hour) | Winbush et al. 2025 (PNAS), 10,099 US adults, Android |
| App screen time per day | median 15.2 min per hour = 364 min a day (IQR 10.8-20.6 min per hour); social media median 43 min | same |
| App time per day, Korea | 5.2 hours (Q1 2022) | data.ai |
| Per app, Korea (all ages, per user) | KakaoTalk about 52 opens and 22 min a day; YouTube about 80 min a day (2025, totals divided by monthly users) | WiseApp-Retail 2025 |
| Glances at the lock screen per day | median 22 (mean 33); one glance median 56 s | Hintze et al. 2014 (no recent source counts glances) |
| Apps in one use | 1: 68.2%, 2: 19.5%, 3: 6.6% | Bohmer et al. 2011 (no recent source); `continue` 0.32 gives 68 / 22 / 7 % |
| First app | communication apps 49.6% of uses | same |
| Next app | after most apps a communication app follows with at least 23% | same |

How much the person uses the phone is NOT written by you as numbers. You write:
- `phoneUseLevel` (top level): "light", "medium" or "heavy", from the persona (lower, middle or upper third of adults;
  e.g. a student or a gamer heavy, a busy manual worker or an older person light);
- the phone-use rules: which apps, their weights, at which places and times, and the apps' relative lengths in
  `seconds` (messenger shortest, social media and browsing longer, video longest); optionally `check.first`, the apps
  this person checks quickly (mostly the messenger).
Then `pipeline/sample_phone_person.py` draws the person's numbers from the population distributions above (uses and app
time per day from Winbush 2025 within the level's third, share of quick checks, screen-off habit, glances, time-out,
day-to-day variation), rescales the rules' `perHour` and `seconds` to reach them, and writes `phoneHabits` and a
`phonePerson` record. Do not write `phoneHabits` or `phonePerson` yourself.
Only installed apps can be used: VOCABULARY.apps for everyone, VOCABULARY.extraApps only if the persona would have them.

Template (profile 063, a university student; adapt apps, weights and relative times to the persona; the numbers of perHour and the medians are rescaled by the sampler):

```json
{
  "id": "r_phone_use", "kind": "routine",
  "description": "Ordinary phone use while awake: about 38 uses a day, one or more apps in a row.",
  "trigger": { "kind": "rate", "window": { "from": "07:30", "to": "23:50" }, "perHour": 3.4 },
  "conditions": [ { "kind": "phone_state", "field": "asleep", "op": "==", "value": false } ],
  "actions": [
    { "do": "phone.useApps", "args": {
      "first": { "com.kakao.talk": 5, "com.instagram.android": 3, "com.google.android.youtube": 2,
                 "com.android.chrome": 2, "com.google.android.apps.maps": 0.5 },
      "next":  { "com.kakao.talk": 4, "com.instagram.android": 2, "com.google.android.youtube": 1.5,
                 "com.android.chrome": 1.5, "com.google.android.apps.maps": 0.3 },
      "continue": 0.32,
      "seconds": { "default": { "median": 60, "sigma": 1.2 },
                   "com.kakao.talk": { "median": 51, "sigma": 1.2 },
                   "com.instagram.android": { "median": 143, "sigma": 1.1 },
                   "com.google.android.youtube": { "median": 475, "sigma": 1.0 },
                   "com.android.chrome": { "median": 178, "sigma": 1.1 },
                   "com.google.android.apps.maps": { "median": 158, "sigma": 1.0 } } } }
  ],
  "probability": 1, "maxPerDay": 80
}
```

After `sample_phone_person.py`, profile 063 at each level (one year, seed 63) gives per day (target in brackets):
light 16.3 uses (17), 146 app min (155); medium 33.9 uses (35), 298 min (311); heavy 57.6 uses (60), 453 min (468);
in all levels about 47% of uses under 40 s, glances as drawn, day-to-day CV of uses 0.19-0.30. 063 itself is heavy
(a university student).

### Tasks done in apps

Write a task done in an app as the task step alone: home.command with channel "mobile_app", phone.calendarAdd /
Update / Delete, phone.sms (outgoing), phone.call (OFFHOOK, later IDLE), phone.photo, phone.appNotice (with
`"task": "tap"` or `"input"`). The engine makes the person open the app (screen on), do the task and close it.
Time in the app, the same for every rule [no direct measurement; borrowed]:
- tap tasks (device control, timer, photo): lognormal median 12 s, sigma 1.56 (weather-app dwell terciles 6 s / 23 s,
  arXiv 2106.01490, US 2017);
- input tasks (note, checklist, calendar event, SMS): lognormal median 30 s, sigma 0.7 (an appointment on a PDA
  37.7 s, Starner et al. 2004 CHI; typing 36.2 words per minute, Palin et al. 2019 MobileHCI).
Do not write phone.openApp / wait / phone.closeApp around such a step; if a rule does, the engine merges them into
the task step.

### Leaving devices on: keepOn and its decoy

People usually switch off before leaving and before sleep: the engine's checks do it (off_rules.json), and the person
does not switch on a window, heating / cooling, TV, purifier or humidifier when a planned departure or sleep comes
within 10 / 30 / 20 minutes. When a rule means to leave the device on while away or asleep, add `"keepOn": true` to
that step (and a `revert` by the person, if they switch it off later; `byDevice` with exact minutes if they set the air conditioner, purifier or TV to switch itself off; byDevice alone allows switching on just before sleep, not before leaving). The checker warns about a switch-on followed by
travel or sleep in the same rule without keepOn.

Decoy rule: if a PATTERN uses keepOn on a device type, also write an ordinary routine that leaves the same device type
on while away or asleep for a reason unrelated to the pattern's conditions (a pet, drying laundry, a habit on some
days), so that "switched on and left on" does not appear only on pattern days.

### Daily-life routines

TODO (not agreed yet): the base list every profile needs (waking and sleeping, meals, commute or day place,
evening at home, ...).

### Output

One JSON object valid against SCHEMA: personaId, houseType, variant, roomRoles, simulation, start,
behaviours (the PATTERNS first, unchanged, then the routines), cookingMinutes, windowSensors, homeBaseRanges, idleActivityRanges, notes.

SCHEMA:
{{SCHEMA}}

VOCABULARY:
{{VOCABULARY}}

---------------------------------------------------------------------------------------------------
## USER

Persona {{PERSONA_ID}}:
{{PERSONA_TEXT}}

House: houseType {{HOUSE_TYPE}}, variant {{VARIANT}}. Room roles so far: {{ROOM_ROLES}}

PATTERNS (structured, copy into behaviours with kind "pattern"):
{{PATTERNS}}

Simulation: startDate {{START_DATE}}, days {{DAYS}}, seed {{SEED}}.

# Open tasks (agreed to come back to)

Rewritten 2026-12-23 against the design notes (section 12) and the commits up to 17023c6. Finished items are removed;
their record is in docs/agent_design_notes*.md, section 12. Numbers changed with this rewrite (old 6 -> 6, old 6b -> 3).

## Waiting for a decision

(none; item 1, the neighbour slab U, was set to 0.624 on 2026-12-23)

## House physics

Agreed 2026-12-26: finish the simulator before the agent. Done means: temperature, humidity, CO2, PM2.5 and light each inside
the range measured in Korean homes, and the missing device functions built. Order: (1) winter light (done 2026-12-26), winter
humidity and CO2 (done 2026-12-27; the rest of 6 stays small); (2) PM2.5 (done 2026-12-27; purifier left, 24), sun and glass (done 2026-12-27), balcony (done 2026-12-28); (3) humidifier modes and water stored in walls and textiles (done 2026-12-28),
reservations (8, done 2026-12-28), incoming calls and messages (16). Moved to the agent: window opening width (3), balcony behaviour, laundry count (10).

2. Humidifier: steps done 2026-12-28. Left: nobody owns or uses one (23); the tank never runs empty.
27. Humidity, left after the store of water in walls and textiles (done 2026-12-28): water condensing on cold window glass (at -5 C
    outdoors it starts at about 78% RH on glass of U 1.1 and 51% on U 3.0 [calculated]: humidifier on high, laundry); laundry drying indoors takes no heat from the room (the
    humidifier's water does); more store in a closet full of clothes.
3. How wide people open windows: we open half the glass every time. Habitual openings measured 0.8-3 air changes an
   hour (Beijing bedrooms over 3 cm, Liu et al. 2022; Finnish rooms, Kayo & Suzuki 2023; Danish bedrooms at night,
   Fan et al. 2022). Open-window cooling itself was checked against Fitzner & Finke 2012 and is not an error (notes,
   2026-11-26).
4. Balcony: behaviour not built: inner side closed when the AC is on (for all); laundry inside while the AC runs
   (personal); laundry brought in during heating; outer window left open when leaving in summer (personal); short airing
   while heating or cooling. Glass and winter temperature checked 2026-12-28 (notes). Left: outer windows replaced in old
   flats, area from sqrt(living area), 35% daylight at its sensor, summer without a Korean measurement.
6. Moisture sources without measured data: hand dishwashing, floor mopping, plants (BS 5250 values only);
   re-evaporation from bathroom surfaces after a shower (the air's excess is deleted, 404-464 g/day; adding it all back
   is about +1-3 %p by interpolation, not run). The rest of winter humidity went to the persona list (14).
7. "Cooling at 100% RH" seen once: not reproduced (85-90% at 16 C on three older commits). Deferred by the user.
8. Off reservations of the air conditioner, purifier and TV: done 2026-12-28 (notes section 12). Left: what one entry of a wall unit really
   holds (a record of a unit with a reservation set would show it); on-reservations and weekly ones; routines (event-formats-v3.json
   has no mark for them).
9. Wifi router `connectedDevices` is our own attribute name: to be marked in the docs (agreed, not done).

31. One map for everybody (found 2026-12-28): phone.py PLACES holds one home and one place of each kind at fixed coordinates (the only
    market is 10.5 km from home, the library about 11 km from the campus), so all 100 people would live at one address and use the
    same places, near or far. Not decided. Every phone log line carries the coordinates, so the log shows it.
    Evidence collected 2026-12-28 (from web pages, not the original reports): one-way commute or school trip in Seoul 2023, share by 10 min: 0.6 / 13.3 / 21.3 / 25.6 /
    18.0 / 7.6 / 9.0 / 2.1 / 2.4% (80+), mean 34.5 min (Seoul Institute, https://magazine.hankyung.com/business/article/202508113829b);
    weekday trips of homemakers, students and people without work in Seoul, 2016 travel survey, straight line: shopping mean 1.52 km,
    leisure 1.49, eating out 2.70, 70% start on foot; no median or spread given (https://kpaj.or.kr/_common/do.php?a=full&b=&bidx=1973&aidx=24060);
    mode by distance to Seoul, 14 Jan 2025, walking left out: 1-4 km bus 44 / subway 22 / car 34%, 5-19 km 10 / 53 / 37%, 20-35 km 1 / 40 / 59%
    (https://news.seoul.go.kr/gov/?p=573537). The statistics office's 17.3 km (2024) is there and back in 73.9 min: do not use as one way.
    Real places with coordinates: shops of the whole country, quarterly, no limits on use (https://www.data.go.kr/data/15083033/fileData.do;
    cannot be downloaded from the workspace). Going with homes and places from real data (user, 2026-12-28), then compare with the numbers above.
    Files asked from the user (Seoul only): shops (Seoul file of 15083033); flats https://data.seoul.go.kr/dataList/OA-15818/S/1/datasetView.do
    (coordinates not confirmed); workers per dong https://data.seoul.go.kr/dataList/DT201004C010014/S/2/datasetView.do; universities
    https://www.data.go.kr/data/15138981/fileData.do; parks https://www.data.go.kr/data/15012890/standard.do; libraries
    https://www.data.go.kr/data/15013109/standard.do. Still without a source: churches, friends' and parents' homes.
    Received and checked 2026-12-28 (not in the repository): 552,422 shops, none outside Seoul, all 25 districts; 2,900 apartment complexes, 1,686,501 households,
    40 without coordinates; 426 dongs with 5,772,456 workers (Yongsin-dong is split in two in the shop file); 52 campuses; 533 libraries (207 public);
    1,787 parks, but only 4 in Nowon-gu: that district is missing. Households by completion up to 1994 / 2004 / 2014 / later: 28.0 / 32.3 / 20.0 / 19.5%, against
    27.1 / 33.2 / 20.7 / 19 in sample_building.py. Straight line from 20,000 flats drawn by households to the nearest, median: convenience store 0.12 km,
    internal medicine 0.22, cafe 0.12, gym 0.19, park 0.23, public library 0.62, general hospital 1.28; tens of shops of a kind within 1 km. A job drawn from
    all of Seoul by workers is too far (median 11.9 km, 27% over 60 min by our subway, survey 13.5%): it has to be drawn with the commute times.
    "market" came in with the first Python version and was put in 063 and test_retiree by us; none of the 235 patterns names a market (one has a grocery
    pickup). Main place to buy food, first choice, 2026 survey (Korea Rural Economic Institute, http://www.foodnews.co.kr/news/articleView.html?idxno=121432,
    search excerpt): neighbourhood supermarket or food mart 33.0, large mart 29.0, online 14.4, chain supermarket 11.9, traditional market 9.9%; people
    living alone 36.5% and 60 and over 41.8% neighbourhood supermarket; offline once a week 46.5%. 2024 survey: market 17.7%, 60 and over 27.7%
    (https://bravo.etoday.co.kr/view/atc_view/16590). So shopping goes to the supermarket or mart first, the market is a minority.
    The list of main parks (133) has only large ones: small parks of Nowon-gu still missing.
    Trial 2026-12-28 (no engine code). The shop file's category "supermarket" (8,515) is mixed: 44% have names that do not say what they are, 5% are convenience
    stores, 4% school and bath-house kiosks; by name 2,973 neighbourhood supermarkets, 262 chain ones, 50 large marts. Also mixed (45 names read each):
    general hospital, swimming pool, home appliances; clean: pharmacy, clinic, dentist, cafe, hair salon, gym, petrol. Suwon, June 2012, asked in the shops,
    901 people (https://koreascience.kr/article/JAKO201421260096956.pdf): on foot 84.5% chain supermarket / 72.9% market / 29.8% large mart, by car 10.2 / 4.3 /
    46.2%; distance mean 1.26 / 2.42 / 4.85 km, on foot 0.46 / 0.66 / 0.91 km; visits a week. Always the nearest shop gives a straight-line mean of 1.05 km
    (survey 1.52). Work: dong drawn by workers times a weight per 10-minute class so that the times follow the 2023 survey gives a straight-line mean of
    8.2 km, median 7.0; not used for fitting: 8.5 km in the capital area 2025 (https://www.segye.com/newsView/20261224509535).
    Not covered by the shop file: traditional markets, cinemas, banks, post offices, churches (department stores and large marts can be read from building names).

## Person behaviour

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

14. Persona list: none yet (`pipeline/personas.csv` notes are empty). Items moved there to be set per persona: cooking
    times (0.7-0.8 a day vs three meals; 871 g a day, Choi et al. 2020); dryer share 55-85%, so racks 0.14-0.32 kg/day
    (indoor drying 1.22 kg/day a person, Zemitis et al. 2016); home size per person: our four live alone in 54-101 m2, so their air is
    drier than measured family flats (2026-12-27); combinations of
    habits such as test_remote's summer (never cools, never opens a window for heat, airs 0 times a day, home 93%:
    +5.2 K over outdoors).
15. Calendar events: to come from the persona / scenario (agreed 2026-10-22). `phone.calendarAdd` cannot say "next
    Tuesday 10:30"; prerequisites in the structured patterns are not executed.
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
24. Air purifier: its efficiency 0.4 was tuned with the old dust inflow (see notes 2026-12-27); no Korean measurement read yet.
21. Left of the sun (done 2026-12-27): no shade from the wall round windows without a balcony (summer noon 1,041 lux in the office
    living room), ground and top floors without extra heat loss, floor heating water 40 C in newer flats.

26. p63_a is true 18-24 times a year (5 seeds, mean 20.6): on the agreed limit of 20. Decide when the patterns are structured.
25. Agent: once a year (test_remote 2026-01-09 13:02:53) SmartThings goes to the background in the same second it was opened and the
    command follows with the app closed (check_order F2).

22. Missing habits (agreed 2026-12-24): layer 1, tools/check_habits.py, is built. Next: layer 2, a common "is it still
    needed, does the room need something?" rule (dark rooms); then layer 3, an LLM
    reading sampled days.
28. When a person sets a device to switch itself off instead of switching it off (cooling at bedtime, TV on the sofa): the function is
    there (8), nobody uses it; share of people and nights to look for.
30. FIRST TASK OF THE AGENT STAGE (user, 2026-12-28). The agent does not decide: it runs separate rules at drawn times. When something
    ends or changes, nothing looks at the time, the place, the distance and why the person is there to choose what comes next.
    Seen as: test_retiree walked 132 min to the market (walk or bus drawn 50:50, distance not looked at), missed the minute of the
    way home and stood there until the next day, 34 nights a year; 063 walks 139 min from campus to the library; TV off and on
    again after 11 s; heating switched on just before leaving. The profile rules and checks of 2026-12-28 (way home after the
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

- Water held by walls, furniture, bedding and clothes: 3.6 times the room air, 2 h, from a measured room (2026-12-28).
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

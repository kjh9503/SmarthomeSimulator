## Home (one person, one house)
- 2room: rooms room1, room2, living_room, kitchen, dining_room, bathroom, utility_room, closet, entryway
- 3room: rooms room1, room2, room3, living_room, kitchen, dining_room, bathroom, master_bathroom, utility_room, closet, hallway, entryway, balcony
- 4room: rooms room1, room2, room3, room4, living_room, kitchen, dining_room, bathroom, master_bathroom, utility_room, closet, hallway, entryway, balcony
- room1..room4 can play any role (bedroom, study room, nursery, kids' room, home office); balcony is outdoors.

## Home devices (device type: rooms | capability.attribute values | commands)
- temperature_sensor: balcony, bathroom, master_bathroom, closet, dining_room, entryway, hallway, kitchen, utility_room, living_room, room1, room2, room3, room4 | temperatureMeasurement.temperature=number C
- humidity_sensor: balcony, bathroom, master_bathroom, closet, dining_room, hallway, kitchen, utility_room, living_room, room1, room2, room3, room4 | relativeHumidityMeasurement.humidity=integer % 0-100
- light_sensor: bathroom, master_bathroom, closet, dining_room, entryway, hallway, kitchen, utility_room, living_room, room1, room2, room3, room4 | illuminanceMeasurement.illuminance=number lux
- occupancy_sensor: balcony, bathroom, master_bathroom, closet, dining_room, entryway, hallway, kitchen, utility_room, living_room, room1, room2, room3, room4 | presenceSensor.presence=present|not present
- air_quality_sensor: balcony, dining_room, entryway, hallway, kitchen, utility_room, living_room, room1, room2, room3, room4 | fineDustSensor.fineDustLevel=number µg/m³; carbonDioxideMeasurement.carbonDioxide=number ppm
- door_contact: entryway | contactSensor.contact=open|closed
- window_contact: balcony, living_room, room1, room2, room3, room4, kitchen, utility_room | contactSensor.contact=open|closed
- water_leak_sensor: bathroom, master_bathroom, kitchen, utility_room | waterSensor.water=dry|wet
- smoke_alarm: kitchen | smokeDetector.smoke=clear|detected
- doorbell: entryway | button.button=pushed
- wifi_router: living_room | connectedDevices.connectedDevices=integer
- light: balcony, bathroom, master_bathroom, closet, dining_room, entryway, hallway, kitchen, utility_room, living_room, room1, room2, room3, room4 | switch.switch=on|off; cmd on(), off()
- lamp: living_room, room1, room2, room3, room4 | switch.switch=on|off; cmd on(), off(); switchLevel.level=integer 0-100; cmd setLevel(level); colorTemperature.colorTemperature=integer K 2700-6500; cmd setColorTemperature(K)
- heating_cooling_unit: kitchen, living_room, room1, room2, room3, room4 | switch.switch=on|off; cmd on(), off(); airConditionerMode.airConditionerMode=cool; cmd setAirConditionerMode(mode); thermostatCoolingSetpoint.coolingSetpoint=number C; cmd setCoolingSetpoint(C); samsungce.airConditionerReservation.reservations=array; samsungce.airConditionerReservation.maxNumberOfReservations=integer | the person can set it to switch itself off after some minutes (up to 1440)
- floor_heating: kitchen, living_room, room1, room2, room3, room4 | thermostatMode.thermostatMode=off|heat; cmd setThermostatMode(mode); thermostatHeatingSetpoint.heatingSetpoint=number C; cmd setHeatingSetpoint(C); thermostatOperatingState.thermostatOperatingState=idle|heating; sim.heatingTimer.onTimer=integer min; sim.heatingTimer.offTimer=integer min; cmd setOnTimer(minutes), setOffTimer(minutes), cancelTimer()
- humidifier: room1, room2, room3, room4 | switch.switch=on|off; cmd on(), off(); humidifierMode.humidifierMode=auto|low|medium|high; cmd setHumidifierMode(mode)
- air_purifier: living_room | fanSpeedPercent.percent=integer 0-100; cmd setPercent(percent) | the person can set it to switch itself off after some minutes (up to 1440)
- curtain: living_room, room1, room2, room3, room4 | windowShade.windowShade=open|closed|opening|closing|partially_open|unknown; cmd open(), close(), pause()
- tv: living_room | switch.switch=on|off; cmd on(), off(); mediaPlayback.playbackStatus=playing|paused|stopped; cmd play(), pause(), stop() | the person can set it to switch itself off after some minutes (up to 180)
- robot_vacuum: living_room | robotCleanerOperatingState.operatingState=docked|running|seekingCharger|charging|paused|stopped; cmd start(), pause(), goHome(); battery.battery=integer % 0-100
- dishwasher: kitchen | dishwasherOperatingState.machineState=stop|run|pause; dishwasherOperatingState.dishwasherJobState=none|wash|finish; dishwasherOperatingState.completionTime=string; cmd setMachineState(state); contactSensor.contact=open|closed
- oven: kitchen | mode.mode=off|bake|convection; cmd setMode(mode); temperatureSetpoint.temperatureSetpoint=number C; cmd setTemperatureSetpoint(C); temperatureMeasurement.temperature=number C; contactSensor.contact=open|closed; ovenOperatingState.machineState=ready|running|paused; ovenOperatingState.ovenJobState=ready|preheat|cooking
- stove: kitchen | switch.switch=on|off; cmd on(), off()
- washer: utility_room | washerOperatingState.machineState=stop|run|pause; washerOperatingState.washerJobState=none|wash|finish; washerOperatingState.completionTime=string; cmd setMachineState(state); mode.mode=normal|quick|bedding; cmd setMode(mode) | washer modes: normal, quick, bedding
- dryer: utility_room | dryerOperatingState.machineState=stop|run|pause; dryerOperatingState.dryerJobState=none|drying|finished; dryerOperatingState.completionTime=string; cmd setMachineState(state); mode.mode=normal|delicate; cmd setMode(mode)
- lock: entryway | lock.lock=locked|unlocked; cmd lock(), unlock()

## Home device alerts the phone receives (SmartThings app notifications)
- doorbell (doorbell), smoke (smoke_alarm), water_leak (water_leak_sensor), cycle_finished (washer, dryer, dishwasher), cleaning_finished (robot_vacuum), preheat_done (oven)

## Places outside home
- Home: home
- Work and study: office, coworking, campus, library
- Transport: station, subway_station, bus_stop, airport, gas_station, parking_lot
- Food and drink: cafe, restaurant, bakery, bar
- Shopping: market, grocery_store, convenience_store, mall, department_store, electronics_store
- Leisure and sport: gym, swimming_pool, park, river_park, hiking_trail, cinema, museum, stadium, place_of_worship
- Health and services: hospital, clinic, dentist, pharmacy, bank, post_office, hair_salon, government_office
- People and stays: friend_home, parents_home, hotel
- Away = any place other than home. Trips between places take time; travel modes: walk, bicycle, scooter, motorcycle, car, car_passenger, taxi, bus, subway, train, airport_rail

## The person's phone
- Things the phone receives: messenger/app notifications (any app, any text), calls ringing or missed, incoming SMS, calendar reminders at an event's start, SmartThings alerts above, weather-app notifications (rain expected / rain started / clear), hourly health (steps, distance, kcal, heart rate).
- Calendar events: title, start, end, location (any text). Values a pattern depends on (guest count, meeting format, pickup place, document type...) can live in an event title or in a notification's text.
- Phone states: screen on/off, charging, battery %, activity (IN_VEHICLE, ON_BICYCLE, STILL, WALKING, RUNNING), asleep, music playing/paused (phone), Bluetooth (Galaxy Buds, Car Audio), Wi-Fi network, app in the foreground.
- Health: measures WEIGHT, BODY_FAT, BLOOD_PRESSURE, BLOOD_GLUCOSE, BODY_TEMPERATURE, OXYGEN_SATURATION, RESPIRATORY_RATE, RESTING_HEART_RATE, VO2_MAX, HYDRATION; exercises Cycling, Running, StrengthTraining, Stretching, Walking, Yoga (with durationMinutes); SLEEP record with durationMinutes on waking.
- Person's phone actions: open/close any app, the app then shows a notification describing the result (navigation started, item added to a checklist, timer started, setting changed); play/pause/stop phone music; add/change/delete calendar events; calls, SMS, photos, screenshots, clipboard; connect/disconnect Bluetooth; plug in/unplug; sleep/wake; start/end exercise; record health measures; control any home device from the SmartThings app.
- Apps every persona has: com.kakao.talk = KakaoTalk (messenger); com.android.chrome = Chrome (web browser); com.google.android.youtube = YouTube (video); com.spotify.music = Spotify (music, podcasts); com.instagram.android = Instagram (social media); com.google.android.apps.maps = Google Maps (maps, navigation, commute); com.samsung.android.oneconnect = SmartThings (home devices, laundry); com.samsung.android.calendar = Calendar (calendar events); com.samsung.android.dialer = Phone (calls); com.samsung.android.messaging = Messages (SMS); com.sec.android.app.camera = Camera (photos); com.sec.android.app.shealth = Samsung Health (exercise, health measures); com.samsung.android.app.notes = Samsung Notes (memo, checklist); com.sec.android.app.clockpackage = Clock (alarm, timer); com.samsung.android.app.reminder = Reminder (to-do, tasks); com.sec.android.daemonapp = Weather (weather).
- Apps some personas have: com.coupang.mobile = Coupang (shopping); com.coupang.mobile.eats = Coupang Eats (food delivery); com.nhn.android.search = NAVER (search portal, news); kr.co.millie.millieshelf = Millie (e-books); com.kakao.taxi = Kakao T (taxi); com.netflix.mediaclient = Netflix (video streaming (OTT)); com.supercell.brawlstars = Brawl Stars (mobile game); com.kbstar.kbbank = KB Star Banking (banking). Use these for the matching kind of app; other realistic Android apps may be named (give package and label).

## Outdoors
- Weather: clear, cloudy, rain, snow; outdoor temperature (C), humidity (%), pm25 (µg/m³), windSpeed (m/s), precipitation (mm/h), daylight (lux). Seoul climate.

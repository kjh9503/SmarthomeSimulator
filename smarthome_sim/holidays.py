"""Public holidays of South Korea, in the phone's own holiday calendar (agreed 2026-12-28). A year that is not listed has none: add it here
(check_profile.py refuses a profile that reaches into such a year).

2026: 18 holidays and 4 substitute days = 22, 16 of them from Monday to Friday. Labour Day and Constitution Day are new this year (rule changed
in April 2026). Read on two pages with the same list: https://www.jptcalc.kr/blog/posts/holiday-2026.html,
https://tools.mayalibrarywiki.com/2026-holiday-calendar (web summaries, not the regulation itself)."""
from .timeutil import day_index, local_ms

CALENDAR = "Holidays in South Korea"
BY_YEAR = {2026: {
    "01-01": "New Year's Day", "02-16": "Seollal holiday", "02-17": "Seollal", "02-18": "Seollal holiday", "03-01": "Independence Movement Day",
    "03-02": "Substitute holiday (Independence Movement Day)", "05-01": "Labour Day", "05-05": "Children's Day", "05-24": "Buddha's Birthday",
    "05-25": "Substitute holiday (Buddha's Birthday)", "06-03": "Local elections", "06-06": "Memorial Day", "07-17": "Constitution Day",
    "08-15": "Liberation Day", "08-17": "Substitute holiday (Liberation Day)", "09-24": "Chuseok holiday", "09-25": "Chuseok",
    "09-26": "Chuseok holiday", "10-03": "National Foundation Day", "10-05": "Substitute holiday (National Foundation Day)",
    "10-09": "Hangeul Day", "12-25": "Christmas Day"}}
DAYS = {day_index(local_ms(y, int(d[:2]) - 1, int(d[3:]))): name for y, x in BY_YEAR.items() for d, name in x.items()}  # local day index -> name

# Incoming calls, texts, notifications and parcels: evidence found (2026-12-28)

Collected before any number is set. **No value has been decided yet.** Korean version: phone_events_evidence.ko.md

How it was read: **full** = tables read in the paper's text, **summary** = values extracted by the page-reading tool (not checked
against the original), **excerpt** = only part of a search result was seen.

## 1. Differences between people

### Notifications
| Source | Who | Kind | Per day | Read |
|---|---|---|---|---|
| [Pielot 2018](https://pielot.org/pubs/Pielot2018-MHCI-Dismissed.pdf) | Spain, 278, age 18-66, 2016 | measured | all: median 56. Messenger: median 18 / mean 36.6 / SD 51.9. Group 7 / 27.1 / 58.6. Email 2 / 9.7 / 18.5. Social 1 / 5.3 / 16.2. Other 2 / 6.1 / 9.3 | summary |
| [Turner 2019](https://orca.cardiff.ac.uk/124664/1/main.pdf) | 1,889 app installers (country, year not given) | measured | new notifications: median 161 / mean 218 / SD 259.75 | summary |
| [Li 2018](https://arxiv.org/pdf/1808.02013) | China, 100,000, 2018 | measured, messaging and email left out | mean about 40; over 1,000 in 30 days: 50 % of users, over 2,000: 20 % | summary |
| [Pielot 2014](https://pielot.org/pubs/Pielot2014-MobileHCI-Notifications.pdf) | Europe, 15, paper of 2014 | measured | mean 63.5 (65.3 elsewhere in the paper) | summary |
| [Common Sense 2023](https://www.commonsensemedia.org/sites/default/files/research/report/2023-cs-smartphone-research-report_final-for-web.pdf) | US, 199, age 11-17 | measured | median 237, maximum over 4,500. IQR per app: Snapchat 5.0-67.3, Discord 3.4-42.3, Instagram 3.3-27.7 | summary |
| Lee 2014, cited in [Kim 2021](https://ic.kaist.ac.kr/publications/papers/kim2021beneficial.pdf) | **Korea**, 95 students, 2012 | measured | over 400, more than 90 % messengers | citation only |
| [Kim 2021](https://ic.kaist.ac.kr/publications/papers/kim2021beneficial.pdf) | **Korea**, 81 first-year students | measured, KakaoTalk in class only | mean 58.15 / SD 59.64 per 75-minute class | summary |
| [Byline 2025](https://byline.network/2025/03/18-413/) | **Korea**, all of KakaoTalk | company figure | over 10 billion messages sent and received a day (not notifications) | excerpt |

### Incoming calls
| Source | Who | Kind | Per day | Read |
|---|---|---|---|---|
| [doi 10.1001/jamanetworkopen.2025.19047](https://doi.org/10.1001/jamanetworkopen.2025.19047) (PubMed) | US, 557 adults, mean age 30.7, 2023 | measured | **incoming 1.5 (SD 1.2)**, outgoing 2.1 (SD 1.7) | full |
| [doi 10.2196/63622](https://doi.org/10.2196/63622) (PubMed) | Finland | measured | healthy: incoming 0.67 (0.58), outgoing 1.26 (1.21). Depressed patients: 1.26 (1.17), 1.59 (1.37) | full |
| [Pew 2011](https://www.pewinternet.org/wp-content/uploads/sites/9/media/Files/Reports/2011/Americans-and-Text-Messaging.pdf) | US adults with a cell phone | survey, made + received | median 5 / mean 12.3. 0: 4 %, 1-5: 48 %, 6-10: 23 %, 11-20: 13 %, 21-30: 4 %, over 30: 7 % | summary |
| [doi 10.1145/2037373.2037448](https://dl.acm.org/doi/pdf/10.1145/2037373.2037448) | few participants, 2011 | measured | incoming 0.4-3.6, median 2.2 | excerpt |
| [Etoday 2025-12-29](https://www.etoday.co.kr/news/view/2540445) | **Korea**, SKT data, 2025 Q1 | measured, outgoing only | mean per month: young adults 308, 65+ 191, people without credit history 213, low-contact group 35.3. **No whole-population mean found** (one article gives 213 as such by mistake) | excerpt |

### Texts (SMS)
| Source | Who | Per day | Read |
|---|---|---|---|
| [doi 10.2196/63622](https://doi.org/10.2196/63622) (PubMed) | Finland, measured | incoming: healthy 1.24 (SD 0.79), patients 1.48 (1.23) | full |
| Pew 2011 (above) | US survey, sent + received (when SMS did a messenger's job) | median 10 / mean 41.5 | summary |
| [Seoul Economic Daily 2026](https://m.sedaily.com/article/20115099) | **Korea**, 3,000, age 12-69, spam only | per month: 2.13 texts, 3.65 calls | excerpt |

### Parcels
| Source | Who | Value | Read |
|---|---|---|---|
| [National Logistics Information Center](https://nlic.go.kr/nlic/parcelServiceUseCount.action) | **Korea** 2025, all parcels / population | 125.5 per person and year | excerpt |
| [Logistics News](https://www.klnews.co.kr/news/articleView.html?idxno=313223) | **Korea**, 2023 government survey | mean 10.6 a month | excerpt |
| [Mezzomedia 2025](https://lib.mezzomedia.co.kr/newsletter/202510/01_MezzoMedia_2025_Digital_lifestyle_shopping.pdf) | **Korea**, 1,000, age 15-59, online shopping | 49 % at least weekly (women 57 %) | excerpt |
| [Impress 2026](https://netshop.impress.co.jp/n/2026/04/20/15942) | Japan, 4,000, how often parcels arrive | almost daily 1.2 %, 4-5 a week 1.5 %, 2-3 a week 7.9 %, weekly 13.7 %, 2-3 a month 25.9 %, monthly 17.8 %, every 2-3 months 15.2 %, rest about 16.8 % (by subtraction) | summary |

## 2. Shape of the distributions [computed]
A lognormal (a few people receive very many; long right tail) fitted to sources with mean and SD. Larger sigma = people differ more.

| Source | sigma | fitted median | reported median |
|---|---|---|---|
| Messenger notifications (Spain) | 1.05 | 21 | 18 |
| Group messenger (Spain) | 1.32 | 11 | 7 |
| All notifications (Turner) | 0.94 | 140 | 161 |
| China 100,000 (20 % / 50 % points) | 0.82 | - | - |
| Incoming calls, measured (US / Finland) | 0.70 / 0.75-0.79 | 1.2 / 0.5-0.9 | not given |
| Calls, survey bins (Pew) | 1.16 | 5.3 | 5 |

- Fit to Pew's bins (0 / 1-5 / 6-10 / 11-20 / 21-30 / over 30): 2, 49, 21, 16, 6, 7 % against 4, 48, 23, 13, 4, 7 %.
- The Japanese parcel frequencies do not fit this shape well (2-3 a month: 26 % reported, 20 % fitted).

## 3. Age and sex
- Calls (Pew, median / mean): 18-29 7 / 17.1, 30-49 6 / 14.5, 50-64 5 / 8.8, 65+ 2 / 3.8. Men 6 / 13.8, women 5 / 10.8.
- Texts (Pew): 18-29 40 / 87.7, 30-49 10 / 27.0, 50-64 3 / 11.4, 65+ 2 / 4.7.
- Korea: people 65+ make 62 % of young adults' calls (191 / 308), a smaller age difference than in the US survey.
- Messenger and social notifications: more at 18-29 ([doi 10.3390/s24082612](https://doi.org/10.3390/s24082612), PubMed, full; no figures).
- By occupation: not found.

## 4. Within one person
- Time of day (922 users, 9.9 million; same paper): 0-5 h 8 %, 6-11 h 27 %, 12-17 h 34 %, 18-23 h 31 %. Messaging rises thirteen-fold from 3 am to 6 pm.
- Weekend: 78.4 % weekday, 21.6 % weekend in Pielot 2014 -> a weekend day has about 0.69 of a weekday [computed, assuming evenly covered days].
- Bursts: 79.37 % of KakaoTalk arrivals in class come within 10 s of the one before (Kim 2021).
- Each person has their own hours for calls, stable over 18 months: 24 people, 87 +- 12 % of the differences to others are larger than to
  oneself ([doi 10.1371/journal.pone.0138098](https://doi.org/10.1371/journal.pone.0138098), PubMed, full).
- Day-to-day spread: not found.

## 5. Between the items
- People who text more also call more (Pew; texts a day -> mean calls): 0-10 -> 8.2, 11-20 -> 13.6, 21-50 -> 18.6, over 50 -> 30.2.
- Messenger notifications against calls or parcels: not found.

## 6. What the receiver does
- Calls not picked up: about 30 % (418 users, 31,311 calls; [Pielot 2014](https://dl.acm.org/doi/10.1145/2632048.2632060)), 25 % (767 calls; 2011); Pakistan 24 % answered against 19 % missed.
- App opened (Pielot 2018): messenger 63.67 %, group 65.81 %, email 15.47 %, social 26.55 %, other 16.19 %.
- Median time to react: all 0.35 min, messaging 0.33, social 6.88, news 9.30 (922 users). In 2014, 15 people: messengers 3.5-6.6 min.
- Ringer mode, Korean students in class: silent 57 %, vibration 40 %, sound 3 %.

## 7. Not found
1. Measured notification counts of **ordinary Korean adults** (median, distribution).
2. **Incoming** calls in Korea and their distribution. Only group means of outgoing calls exist, 3-8 times the measured outgoing calls in
   the US and Finland (means 1.3-2.1); the reason is unknown (call attempts counted too?).
3. Korean texts other than spam.
4. How often Koreans receive parcels, as a distribution. It may be in the 2023 government survey, which could not be opened.
5. Differences by occupation; day-to-day spread.

## 8. Raw data that would let us count 1-3 ourselves
| Data | Content | State |
|---|---|---|
| [K-EmoPhone](https://doi.org/10.1038/s41597-023-02248-2) (PubMed) | Korea, 77 people, 7 days, 2019: call and SMS logs | [Zenodo](https://doi.org/10.5281/zenodo.7606611); blocked from the work environment |
| [EmoPhone](https://arxiv.org/pdf/2609.16581) | one Korean university, 297 participant-waves, about 4 weeks, 2020-2022: **notification**, call and SMS logs | [Dataverse](https://doi.org/10.7910/DVN/QGRVU8), about 6.3 GB. Access request and approval, non-commercial academic research, no redistribution of participant-level data. The archives stay on the computer they were downloaded to; `pipeline/count_phone_events.py` writes group statistics only |
| [2025 Internet usage survey](https://eiec.kdi.re.kr/policy/materialView.do?num=278744) | online shopping frequency by age | PDF could not be opened |
| [2023 parcel and delivery survey](https://www.koti.re.kr/user/bbs/pBookView.do?bbs_no=66408) | parcel users | page did not open |
Both phone datasets come from a university, so they do not stand for older people.

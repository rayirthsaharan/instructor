# FBLA Coding & Programming 2026–27: application plan

## What to build

Build **Turnout** (working name), an offline desktop app that shows a nonprofit which volunteer shifts are short and who to ask to fill them. Most volunteer programs are lists with a form attached. Turnout is organized around one question a coordinator asks every day: *will this shift be covered?*

- **Who it serves:** the coordinator who plans the work, and the volunteers who do it. Each has their own screens.
- **What makes it stand out:** matching that ranks volunteers and explains every rank, plus a question box that answers from the organization’s own data. Both work with no internet.
- **How it is built:** Python, PySide6 (Qt) and SQLite, in four layers, packaged to run on a laptop with nothing installed.
- **What it targets:** the top band of all ten program-related rows on the rating sheet, 70 of the 110 points. The other 40 are delivery, Q&A and following the rules.

The other tabs hold the detail: **UX design** has the journeys, screens and visual system, **Technical design** has the data model and algorithms, and **Presentation** has the seven-minute script and likely questions.

## Settle these rules before writing code

**This plan was written with AI, so it has to be credited.** The event guidelines say only registered competitors may plan, research, prepare and set up the presentation. FBLA’s [2025–26 Operations Manual](https://greektrack-fbla-public.s3.us-east-1.amazonaws.com/files/1/25-26-National-Competitive-Events-Operations-Manual.pdf), section 3.1, does not ban AI. It says AI output is not your own work, must be credited and cited, and must be something you can explain to judges.

- [ ] Ask your adviser or State Leader how the 2026–27 manual treats AI help with planning and with code. Only the 2025–26 edition could be opened for this plan.
- [ ] Treat this document as a cited source. Change what you disagree with, and write down why.
- [ ] Write the code yourselves, or be able to explain every line. Q&A is worth 10 points, and it is where borrowed work shows.
- [ ] Keep an AI log from day one: date, tool, what you asked, what you kept.
- [ ] Get your district and state dates and any state rating sheet. Many states compete months before nationals.

### Limits that shape the design

| Rule in the guidelines | What it means for Turnout |
| --- | --- |
| Must run standalone with no programming errors | Packaged app, local database, no server and no account |
| Internet may be unreliable | No feature depends on a connection |
| Preliminary round: no projector, no electricity | Large type, a light high-contrast theme, and a demo that runs on battery |
| At most three devices | Main laptop, an identical backup laptop, one spare |
| 3 minutes to set up, 7 to present, 3 for questions | One-click reset to demo data, and a scripted path |
| Readme, source code, libraries and open-source credits are required | A documentation binder that you show and take back with you |
| Judges may not scan or click links or QR codes | Everything they need is on screen or on paper |

The final-round section says both that power may be provided and that electricity will not be available. Plan for battery in both rounds.

## How the plan earns the points

Each row’s top band asks for one more thing than the band below it. The third column is that extra thing.

| Rating sheet row | Points | What the top band needs | How Turnout shows it |
| --- | --- | --- | --- |
| Coding language selection | 5 | The selection process, in industry terms | A comparison of three options against seven weighted criteria |
| Comments, naming, formatting | 5 | Comments that are logical, useful and complete | Docstrings that say why, consistent names, automatic formatting |
| Modular program | 10 | Advanced knowledge of programming | Four layers, typed models, tested rules, one matching algorithm explained |
| UX design | 10 | Rationale, user journey **and** accessibility | Two mapped journeys, reasons for each choice, an accessibility panel |
| Intuitive or clear instructions | 5 | Both, not either | Guided first run, plain labels, help on every screen |
| Easy navigation | 5 | An intelligent feature such as interactive Q&A | **Ask**, a question box on every screen |
| Input is validated | 5 | Syntactic **and** semantic checks | Format checks as you type, then checks against real records |
| Addresses all parts of the prompt | 10 | The link to the topic explained in the instructions | A help page that maps each phrase of the prompt to a screen |
| Presentable report | 10 | Reports the user can customize and analyze | A report builder with grouping, filters, comparison and export |
| Data storage | 5 | Complex structures and sensible scope | A relational database, plus lists, dictionaries and sets in memory |
| Organized statements | 10 | Logical sequence, well organized | One story from a short shift to a finished report |
| Confidence, body language, eye contact, voice | 10 | All four | Timed rehearsals with a fixed click path |
| Answering questions | 10 | Clear, accurate, thoughtful answers | A question bank, with each member owning an area |
| Following the guidelines | 10 | Every protocol met | The event-day checklist in the Presentation tab |

If time runs short, protect the four 10-point program rows first: modular code, UX design, prompt coverage and reports.

## The problem worth solving

**Volunteers are not the scarce part. Coordinator time and the right fit are.** That finding is why Turnout starts from the short shift and not from the volunteer list.

- **Volunteering is at a record.** About 83.8 million Americans, 30.6%, volunteered through an organization in the year to September 2025 ([AmeriCorps](https://www.americorps.gov/newsroom/press-release/americorps-reports-more-838-million-americans-volunteered-2025)).
- **Nonprofits still struggle to recruit.** In a University of Maryland survey, 46.8% of nonprofit CEOs called recruiting enough volunteers a big problem. Workday availability and the right skills were the hardest to find ([Do Good Institute](https://dogood.umd.edu/research-impact/publications/state-volunteer-engagement-insights-nonprofit-leaders-and-funders)).
- **Staff time is the bottleneck.** 40% of nonprofit leaders named staff capacity to manage volunteers as an obstacle, the top one in that area ([NonProfit PRO, 2025](https://www.nonprofitpro.com/article/nonprofit-leadership-impact-study-diversification-rises-as-no-2-priority-behind-major-gifts/)).
- **Experience affects who stays.** Most people who stop do so because their time changes. Whether they continue is still linked to how well the work is organized ([NCVO, UK, 2023](https://www.ncvo.org.uk/news-and-insights/news-index/time-well-spent-2023/volunteer-retention/)).
- **Hours have a dollar value funders recognize.** The 2025 estimate is $36.14 per volunteer hour ([Independent Sector](https://independentsector.org/research/value-of-volunteer-time/)).

### Where existing tools leave room

Paid platforms such as Volgistics, POINT and Bloomerang Volunteer cover sign-up and hours. [Published comparisons](https://givebutter.com/blog/best-volunteer-management-software) show many as monthly subscriptions, and they are online services. Some, including POINT and SignUpGenius, have free tiers, so “free” is not a difference. Turnout’s opening is that it works offline and explains its suggestions. Check each vendor’s site before you make any claim about them to judges.

### Talk to two real coordinators

This is the cheapest way to beat other teams on relevance. Interview a food pantry, library or animal shelter for 20 minutes each, and quote them in the presentation with permission.

1. Tell me about the last shift that was short. How did you find out, and what did you do?
2. How do you decide who to ask first?
3. What do you track today, and where?
4. What do your board or funders ask you to report?
5. What makes a volunteer stop coming?

## Who uses it

|  | Coordinator | Volunteer |
| --- | --- | --- |
| Example | Rosa Delgado, one of two staff at a community pantry | Maya Chen, 16, needs 40 service hours |
| Comes in to | Find short shifts, fill them, report to the board | Find a shift that suits her, check in, prove her hours |
| Worries about | Calling ten people to find one driver | Signing up for something she isn’t allowed to do |
| Sees | Everything | Her own record and open shifts she qualifies for |
| Signs in with | Password | Name and a 4-digit PIN |

Turnout runs on the organization’s own computer, so volunteers use it at the front desk or on a check-in laptop at the event. Say this openly if judges ask about phones. The matching and rules sit in their own layer, so a web version could reuse them.

## Features

### Must have: the prompt, covered in full

| Prompt asks for | Feature | Done when |
| --- | --- | --- |
| Recruit volunteers | Applicant pipeline: applied, screening, active, with a next step for each | An applicant becomes active only when required checks are complete |
| Recruit volunteers | Skills gap list: roles short in the next 30 days that few volunteers can fill | It names the skill to recruit for and how many shifts depend on it |
| Organize volunteers | Profiles with skills, certificates and expiry dates, availability, interests, emergency contact | Search and combined filters return results as you type |
| Manage service opportunities | Programs, shifts and role needs, with repeating shifts | A weekly shift can be created once for a whole term |
| Coordinate schedules | **Coverage** board: every shift this week and its open places | A coordinator can spot the shortest shift in five seconds |
| Coordinate schedules | **Who to ask**: ranked volunteers for an open place, with reasons | One click books the person, and undo is offered |
| Maintain records | Add, edit, archive, restore, CSV import with a preview, change history | Nothing with hours attached can be permanently lost |
| Monitor participation | Check-in screen, late and no-show marking, automatic hours | Closing a shift accounts for every person booked |
| Needs of volunteers | **Find a shift**, my schedule, my hours, service record PDF | Maya can sign up in under a minute without help |
| Needs of leaders | Report builder and saved reports | A board report takes three choices or fewer |
| Any user | **Ask** box, guided first run, help on every screen | Every error message says how to fix the problem |

### Add if the must-haves are finished by week 6

- **Fill this shift:** books the best set of people across all open roles in one step, shown as a draft to approve.
- **At-risk list:** regular volunteers who have gone quiet compared with their own usual pattern.
- **Copy a message:** a ready-to-send text for each person, copied to the clipboard. It needs no email server.
- **Backup and restore** from the settings screen.

### Leave out

Online accounts, email or SMS sending, maps, payments, a phone app and a cloud AI model. Each one adds a way to fail without internet, and none has a row on the rating sheet.

## The intelligent features

### Who to ask: matching that explains itself

Matching runs in two passes. The first removes anyone who cannot do the shift. The second ranks everyone left out of 100.

**Pass 1, must all be true:** active status, old enough, required certificate valid on the shift date, free at that time, and no overlapping booking. Turnout counts who was removed and why, so an empty list still tells the coordinator something.

**Pass 2, the score:**

| Factor | Points | How it is worked out |
| --- | --- | --- |
| Skills | 35 | Share of the shift’s required and preferred skills the person has |
| Reliability | 25 | (attended + 4) ÷ (attended + no-shows + 5) |
| Interests | 15 | Share of the shift’s causes the person chose |
| Rest | 15 | Days since their last shift, up to 28, so the same people aren’t always asked |
| Area | 10 | 10 for the same area, 5 for a neighboring one, otherwise 0 |

The added 4 and 5 stop small numbers from being unfair. A new volunteer starts at 80%, and one missed shift out of one gives 67%, not zero.

**Worked example.** Daniel has every skill (35), attended 11 of 12 shifts (15 ÷ 17 × 25 = 22.1), shares every interest (15), last served 17 days ago (9.1) and lives in the same area (10). His score is 91.

The coordinator can change the weights in settings, and always makes the final choice. Age is used only for the legal minimum and is never scored.

### Ask: questions in plain English

Ask answers two kinds of question: *about your data* (“Who can drive on Saturday morning?”) and *about the program* (“How do I add a repeating shift?”). It shows how it read the question, so a wrong reading is easy to spot and correct.

1. Clean the text and find dates, times, names and skills in it. Close spellings are accepted.
2. Score the question against about 15 known question types.
3. Run the matching saved query, or search the help articles.
4. Show the answer, the reading, and a link to the screen it came from.
5. If nothing fits, say so and offer the three closest questions. It never guesses.

This uses rules, not a cloud AI model. It works offline, gives the same answer every time, keeps volunteer data on the computer, and can be explained line by line. That is a strong answer when a judge asks how the intelligent feature works.

## Input validation

The top band needs two levels. **Syntactic** checks ask whether the input is the right shape. **Semantic** checks ask whether it makes sense against everything else the program knows. Demonstrate one of each on stage.

| Input | Syntactic check | Semantic check | Message shown |
| --- | --- | --- | --- |
| Email | Has a name, an @ and a domain | Not already used by another volunteer | “Priya Raman already uses this email. Open Priya’s record?” |
| Phone | 10 digits, any punctuation | Not the same as the emergency contact | “The emergency contact needs a different number.” |
| Birth date | A real date | Not in the future, and meets the organization’s minimum age | “Volunteers must be 14 or older. This date makes them 11.” |
| Shift time | A real time | Ends after it starts, and lasts 12 hours or less | “This shift ends before it starts. Change the end time.” |
| Booking | A volunteer and a role are chosen | Not double-booked, certificate valid, old enough, place still open | “Maya is 16. Drivers must be 18.” |
| Hours | A number from 0 to 24, in quarter hours | Not more than the shift length without a reason | “The shift was 3 hours. Add a reason to record 5.” |
| Certificate | A real date | Expiry is after the issue date and after the shift | “This certificate ends April 2, before the shift.” |
| CSV import | Required columns present, readable text | Each row passes every rule above | “42 rows are ready. 3 need fixing: rows 7, 19 and 30.” |

**Errors stop the save. Warnings ask first.** A double booking is an error. Two shifts 10 minutes apart at different places is a warning.

## Reports

The coordinator picks what to measure, how to group it, and which dates and programs to include. The preview updates at once.

- **Measure:** hours, people, attendance rate, places filled, estimated value.
- **Group by:** program, month, volunteer, skill, age band.
- **Compare with:** the previous period or the same period last year.
- **Output:** screen, PDF with the organization’s name and date, or CSV.
- **Save:** name a report and run it again later with new dates.

| Ready-made report | Decision it supports |
| --- | --- |
| Impact summary | What to tell the board and funders |
| Shift coverage | Which programs or times keep coming up short |
| Participation and attendance | Who to thank, and who to check on |
| Recruiting | Where applicants stall, and which skills to recruit |
| Service record | One volunteer’s verified hours, with a signature line |

Each report opens with one plain sentence built from its numbers, such as “Tutoring filled 71% of its places, the lowest of four programs.” Estimated value uses $36.14 an hour. The figure, its source and its year are printed on the report, and it can be changed in settings.

## Build schedule

The plan takes eight weeks from January 4 and ends before the March 1 membership deadline. Nationals are listed as June 23–26, 2027 in Columbus, Ohio ([FBLA](https://www.fbla.org/nlc)).

*Diagram: Four two-week phases, each closed by a test it must pass (Build schedule, January 4 to February 28, 2027)*

1\. Foundation · Jan 4 to 17 · Interviews, database, · rules, demo data, · app window and menu\
2\. Core · Jan 18 to 31 · People, programs, · shifts, Coverage board, · booking, check-in\
3\. Smart parts · Feb 1 to 14 · Matching, Ask, · report builder, · volunteer screens\
4\. Competition ready · Feb 15 to 28 · Accessibility, help, · packaging, binder, · rehearsals\
Every validation rule · has a passing test · A shift goes from · created to hours logged · Features freeze: nothing · new after this · Three clean run-throughs · on battery, no Wi-Fi\
Diamond = the test that closes the phase

If your first competition comes before March, build only the must-have list and move the freeze to two weeks before the event.

### Who owns what

| Area | Owns | Answers judges’ questions on |
| --- | --- | --- |
| Data and rules | Database, validation, booking, tests | Storage, scope, validation, modular design |
| Interface | Screens, navigation, accessibility, help | Journeys, design reasons, accessibility |
| Intelligence and reports | Matching, Ask, reports, charts, PDF | How matching works, what reports show |

A team of two splits the third row. Working alone, follow the phases in order. Every member must speak in the presentation, and each should be able to explain the other areas in two sentences.

## Sources

**Opened directly**

- FBLA, *2026–2027 Competitive Events Guidelines: Coding & Programming*, updated August 2026. The copy you supplied matches [the one in FBLA’s file storage](https://greektrack-fbla-public.s3.us-east-1.amazonaws.com/files/1/High%20School%20Competitive%20Events%20Resources/Individual%20Guidelines/Presentation%20Events/Coding-and-Programming.pdf).
- FBLA, [*National Competitive Events Operations Manual, 2025–26*](https://greektrack-fbla-public.s3.us-east-1.amazonaws.com/files/1/25-26-National-Competitive-Events-Operations-Manual.pdf), approved December 2, 2025. Section 3.1 covers AI and 3.2 covers citing in MLA format.
- Package versions and licenses from [PyPI](https://pypi.org), December 2026.

**Read as search extracts only. Open each page and confirm the number before you quote it to judges.**

- AmeriCorps, [83.8 million Americans volunteered in 2025](https://www.americorps.gov/newsroom/press-release/americorps-reports-more-838-million-americans-volunteered-2025)
- Do Good Institute, [The State of Volunteer Engagement](https://dogood.umd.edu/research-impact/publications/state-volunteer-engagement-insights-nonprofit-leaders-and-funders). The survey dates from about 2023.
- NonProfit PRO, [2025 Nonprofit Leadership Impact Study](https://www.nonprofitpro.com/article/nonprofit-leadership-impact-study-diversification-rises-as-no-2-priority-behind-major-gifts/)
- NCVO, [Time Well Spent 2023: volunteer retention](https://www.ncvo.org.uk/news-and-insights/news-index/time-well-spent-2023/volunteer-retention/)
- Independent Sector, [Value of Volunteer Time](https://independentsector.org/research/value-of-volunteer-time/)
- Givebutter, [volunteer software comparison](https://givebutter.com/blog/best-volunteer-management-software). Givebutter sells software, so treat it as a vendor’s view.
- Qt, [LGPL obligations FAQ](https://www.qt.io/faq/3.7.-what-are-my-obligations-when-using-qt-under-the-lgpl)
- W3C, [What’s new in WCAG 2.2](https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/)
- FBLA, [National Leadership Conference dates](https://www.fbla.org/nlc)

# UX design

The interface makes an empty place on a shift the most visible thing on the screen, and puts the fix right beside it. Everything else stays quiet.

## User journeys

*Diagram: Two journeys meet at the same shift (User journeys for the coordinator and the volunteer)*

Coordinator\
Volunteer\
Opens Coverage · Sees Saturday is · short a driver\
Who to ask · Reads the reasons, · books Daniel\
Find a shift · Sees 3 shifts that · suit her, and why\
Signs up · Rules are checked · before it is saved\
The shift happens · Check-in screen marks · who came\
Board report · Hours are already · counted\
Service record · Prints proof of her · hours for school

Nobody types hours in twice. Check-in creates the record that both the board report and Maya’s service record use.

## Navigation

The menu on the left never moves. Every screen is one click from every other, and Back returns to the same place in the list.

| Coordinator menu | What it answers |
| --- | --- |
| Coverage | Which shifts are short this week? |
| People | Who are our volunteers and applicants? |
| Programs | What work do we offer, and when? |
| Reports | What did we achieve? |
| Help | How do I do this, and how does it meet the prompt? |

Volunteers see four items: Find a shift, My schedule, My hours and Help. The Ask box sits at the top of every screen, and Ctrl K opens it from anywhere.

## Screens

These are design mockups with invented people and numbers. The app has not been built yet.

### Coverage, the coordinator’s home

The heading is the answer: how many places are still open. Each place on a shift is one block, solid when filled and bright when open. Choosing a short shift opens **Who to ask** next to it, so finding and fixing happen in one view.

&#91;image: Coverage screen: five shifts with filled and open places, and a ranked list of drivers to ask\]

### New shift, with validation

The message names the problem and the fix, and sits under the field. The panel on the right warns when a shift will be hard to fill *before* it is created. That is a semantic check judges will remember.

&#91;image: New shift form showing an error for an end time earlier than the start time\]

### Find a shift, the volunteer’s home

Each suggestion says why it suits her. Shifts she can’t take are counted and explained at the bottom, so nothing seems to be missing.

&#91;image: Volunteer home with hours progress and three suggested shifts, each with a reason\]

### Check-in

Large targets, few words and no menu. It opens from Coverage on the day and needs the coordinator’s password to leave, so the laptop can sit on a table at the event.

&#91;image: Check-in screen with large name cards, five of eight checked in\]

### Report builder

Choices on the left, result on the right, updated at once. The headline is written from the data.

&#91;image: Report builder with choices on the left and hours by program on the right\]

### Ask

“I read this as” shows how the question was understood. Removing a tag changes the answer.

&#91;image: Ask box answering who can drive on Saturday morning, with three people listed\]

### The other screens

| Screen | Main content | Empty state says |
| --- | --- | --- |
| People | Searchable list with filters for skill, status and free day | “No one matches. Clear the Saturday filter to see 14 people.” |
| Person | Profile, certificates, upcoming shifts, hours, history of changes | “No shifts yet. Find one that suits Priya.” |
| Applicants | Three columns: applied, screening, active | “No new applicants. Import a sign-up sheet.” |
| Programs | Programs with their shifts and how often they were short | “Add your first program to start scheduling.” |
| My schedule, My hours | Coming shifts, past hours, print service record | “Your hours appear here after your first shift.” |
| Settings | Match weights, hourly value, text size, backup | Not needed |

## Visual system

**The idea:** volunteers wear high-visibility vests so they can be found in a crowd. Turnout gives that color one job, marking a place that needs a person.

| Color | Hex | Used for | Contrast |
| --- | --- | --- | --- |
| Ink | #1B1E3D | Text, main buttons, menu, filled places | 16.2 on white |
| High-vis | #DDF23D | Open places only, always with an ink outline or ink text | 13.0 with ink |
| Blue | #2A45CC | Links, charts, focus ring | 7.4 on white |
| Quiet ink | #565A78 | Secondary text | 6.7 on white |
| Red | #B0211B | Errors, always with words | 6.8 on white |
| Green | #1C6E45 | Done, always with words | 6.2 on white |
| Ground | #EFF1F7 | Selected row, side panels | 5.9 under quiet ink |

- **Typeface:** Atkinson Hyperlegible Next, designed for the Braille Institute to keep similar letters apart. It is free under the SIL Open Font License and ships inside the app.
- **Sizes:** 28 for the page heading, 19 for item names, 16 for text, 14.5 for details. Nothing is smaller than 14.
- **Spacing:** steps of 4 pixels. Rows are separated by thin lines, not boxes.
- **Window:** works from 1024 × 680 up. Test it on the actual competition laptop.
- **Motion:** when a person is booked, the bright block fills with ink in 200 milliseconds. Nothing else moves.

### Design reasons to say out loud

| Choice | Reason |
| --- | --- |
| Open on Coverage, not a dashboard | The coordinator’s first question is about gaps, not totals |
| Blocks, not percentages | “One driver short” is something you can act on. “80%” is not. |
| Show reasons with every score | People trust and correct a suggestion they can check |
| Undo, not “Are you sure?” | It is faster, and people click through confirmations |
| Archive, not delete | Hours are records that funders and schools rely on |

## Accessibility

The target is WCAG 2.2 level AA. That standard is written for the web, and it is a sound yardstick for a desktop app too.

- [ ] Text contrast is at least 4.5 to 1. The palette above already passes.
- [ ] Color is never the only signal. Open places also have an outline and a count in words.
- [ ] Every task works by keyboard, in a sensible order, with a visible 3-pixel focus ring.
- [ ] Buttons are at least 40 pixels high, and 56 on the check-in screen. The AA minimum is 24.
- [ ] Text size can be set to 100, 125 or 150% with no clipped words.
- [ ] A high-contrast theme and a reduced-motion setting are available.
- [ ] Every control has a name that Windows Narrator reads. Errors are announced, not just shown.
- [ ] Charts have the same numbers in a table below them.

Put these settings in one **Accessibility** panel. That makes them quick to show, and the rating sheet asks for them to be highlighted.

## Instructions and help

- **First run:** choose *Explore with sample data* or *Start with my own*. Then four steps: add a program, add a shift, add people, book someone.
- **On every screen:** a “How this works” link opens a short guide for that screen, with a button that points at the control it describes.
- **How Turnout meets the prompt:** a help page listing each phrase of the FBLA topic with a link to the screen that answers it. This is the top-band wording for the 10-point prompt row.
- **Words:** buttons say what happens, such as “Book Daniel” or “Create 8 shifts”. The same action has the same name everywhere. Two people proofread every screen, because the rating sheet checks spelling.

# Technical design

Turnout is a Python desktop app in four layers, with one local database file and no network code.

## Language selection

**Python 3.13 with PySide6 and SQLite** is the recommendation. The scores below are a draft from 1 to 5. Rescore the row “team can explain every line” honestly. If C# is your strongest language, it can win.

| Criterion | Weight | Python + PySide6 | C# + WPF | TypeScript + Electron |
| --- | --- | --- | --- | --- |
| Runs standalone and offline | 5 | 4 | 5 | 4 |
| Team can explain every line | 5 | 5 | 3 | 3 |
| Native, accessible interface | 4 | 4 | 5 | 4 |
| Data and report libraries | 4 | 5 | 4 | 3 |
| Testing tools | 3 | 5 | 5 | 5 |
| Runs on Windows and Mac | 3 | 5 | 2 | 5 |
| Start-up speed and size | 2 | 2 | 5 | 2 |
| **Weighted total, out of 130** |  | **115** | **107** | **97** |

**Terms to use with judges:** high-level, dynamically typed with static type hints checked by mypy, object-oriented and functional styles, cross-platform, embedded relational database, ACID transactions, event-driven interface. Name the trade-off too: Python starts more slowly and packages larger than C#.

## Architecture

*Diagram: Rules never touch the screen or the database, so they can be tested alone (Application layers; an arrow means "calls")*

Screens (ui) · Coverage, People, Programs, Reports, Check-in, Ask, Help · Shows data and collects input. No rules live here.\
Services · book, check in, close shift, build report, answer question · One function per thing a user can do\
Rules (domain) · Data types, validation, matching, · question reading, report math · Plain Python, no Qt, no SQL\
Storage · One repository per kind of record, · saving to one SQLite file · The only place that contains SQL

```text
turnout/
  domain/     models.py  validation.py  matching.py  questions.py  metrics.py
  services/   booking.py  attendance.py  recruiting.py  reports.py  ask.py
  storage/    schema.sql  database.py  volunteers.py  shifts.py  bookings.py
  ui/         main_window.py  coverage.py  people.py  reports.py  widgets/
  help/       articles and the prompt-to-screen page
  demo/       sample data and the reset button
tests/        mirrors the folders above
```

## Database

| Table | Key columns | Rules the database enforces |
| --- | --- | --- |
| account | name, role, password\_hash | Name is unique |
| volunteer | name, email, phone, birth\_date, area, emergency contact, pin\_hash, status, archived\_at | Email is unique; status is one of a fixed list |
| skill, volunteer\_skill | name; volunteer, skill | Each pair appears once |
| certificate | volunteer, type, issued\_on, expires\_on | Expiry is after issue |
| availability | volunteer, weekday, start, end | End is after start |
| cause, volunteer\_interest, program\_cause | name; volunteer, cause; program, cause | Each pair appears once |
| program | name, area, archived\_at | Name is unique |
| shift | program, starts\_at, ends\_at, status, series\_id | End is after start |
| shift\_role | shift, role, needed, min\_age, certificate\_type | Needed is at least 1 |
| role\_skill | shift\_role, skill, required or preferred | Each pair appears once |
| booking | shift\_role, volunteer, status, checked\_in\_at, minutes | One booking per person per role |
| applicant\_step | volunteer, step, done\_on | Each step is recorded once |
| saved\_report | name, settings | Name is unique |
| change\_log | when, who, record, before, after | Rows are only ever added |

**Booking happens in one transaction.** It checks for an open place and for overlapping shifts, then saves. If any step fails, nothing is saved. Two shifts overlap when each one starts before the other ends.

### Data structures in memory

| Structure | Where | Why this one |
| --- | --- | --- |
| Dataclass | Volunteer, Shift, MatchResult | Named, typed fields instead of loose values |
| Enum | Volunteer status, booking status | Only valid values can exist |
| List | Ranked matches | Order matters |
| Dictionary | People looked up by ID; counts by program | Instant lookup |
| Set | Skills a person has, compared with skills needed | The overlap is one operation |
| Tuple | A start and end time | A pair that never changes |

**Scope:** there are no global variables. Settings are passed to the functions that need them, and constants live in one file.

## Fill this shift: the algorithm to explain

This is bipartite matching, using Kuhn’s algorithm. Build it first among the add-ons, because it is the best answer to “what was the hardest part?” If you don’t reach it, explain the Who to ask score instead.

Suppose a shift needs a greeter and a driver. Daniel can do both. Maya can only greet. Filling in order puts Daniel at the door, and nobody can drive. The algorithm notices the driver place is stuck, moves Daniel to it, and gives Maya the door. It fills as many places as can be filled, which a simple first-come method does not promise.

A short prototype of this method matched a brute-force check on 400 random small cases while this plan was written. Repeat that test in your own code and show it.

## Comments and naming

Comments explain *why*. Names explain *what*. This example sets the standard for the whole project:

```python
def reliability(attended: int, missed: int) -> float:
    """Return the share of shifts a volunteer is likely to attend.

    Four attended shifts out of five are added to every record so that
    one missed first shift does not mark a new volunteer as unreliable.
    """
    return (attended + 4) / (attended + missed + 5)
```

Every file opens with one or two sentences on its job. Ruff formats the code, and mypy checks the types.

## Safety and privacy

- **Nothing crashes on stage.** One handler catches anything unexpected, saves details to a log, shows a plain message and keeps the app open.
- **Backups are automatic.** The last seven daily copies are kept, and restoring takes one click.
- **Passwords are hashed** with scrypt from Python’s standard library. The volunteer PIN only prevents casual mix-ups, so it unlocks one person’s own schedule and nothing else.
- **Minors’ data stays small.** Turnout stores birth date and emergency contact, shows both only to the coordinator, and leaves them out of exports.
- **All sample people are invented.** Never demonstrate with real volunteer records.

## Testing

| Level | What is tested | Target |
| --- | --- | --- |
| Rules | Every validation message, score and report total | Each rule has a passing and a failing case |
| Generated cases | Random shifts and bookings, using Hypothesis | No double booking is ever saved |
| Storage | Save, reload, failed transaction, restore | Nothing partly saved |
| Screens | The demo path, using pytest-qt | Runs unattended before every rehearsal |
| Report check | Totals compared with a hand-made spreadsheet | Exact match |
| Real people | Three people who have never seen it, five tasks each | Four of five tasks done without help |
| Speed | 500 volunteers and 2,000 shifts | Each screen appears in under a second |

Bad input to try: empty fields, 300-letter names, accents, February 30, leap-day birthdays, shifts over midnight, the clock-change weekend, and a CSV saved from Excel.

## Libraries and credits

| Library | Version checked | License | Used for |
| --- | --- | --- | --- |
| PySide6 | 6.12.1 | LGPL-3.0 or GPL | Windows and controls |
| Matplotlib | 3.11.2 | Matplotlib license | Charts and PDF export |
| PyInstaller | 6.22.3 | GPL-2.0 with an exception for packaged apps | Building the app |
| pytest, pytest-qt | 9.2.0, 4.5.0 | MIT | Tests |
| Hypothesis | 6.177.1 | MPL-2.0 | Generated tests |
| Ruff, mypy | 0.17.8, 2.5.0 | MIT | Formatting and type checks |
| Atkinson Hyperlegible Next | 5.3.1 (Fontsource) | SIL OFL 1.1 | Typeface |

**Avoid Qt Charts.** Qt offers it under the GPL or a paid license, not the LGPL ([Qt](https://www.qt.io/faq/3.7.-what-are-my-obligations-when-using-qt-under-the-lgpl)). Matplotlib avoids the question.

Pin these versions, and freeze them once the features freeze.

## Packaging

PyInstaller makes one folder that runs without Python. It must be built on the same kind of computer it will run on, so build for Windows on Windows and for Mac on a Mac. Copy the folder to a laptop that has never had Python and turn off Wi-Fi. If it opens and the demo runs, it is standalone.

## Risks

| Risk | Plan |
| --- | --- |
| Too many features | Freeze on February 14. Drop the add-ons first, then the skills gap list, then saved reports. Never drop Ask. |
| Packaged app behaves differently | Build every week from week 2, not at the end |
| Antivirus blocks the app | Test on the school’s laptop early; carry the source and Python as a second way to run |
| One person knows all the code | Swap areas for a day in weeks 4 and 6, and review each other’s work |
| Demo data goes stale | Dates are set relative to today when the data is reset |

# Presentation

Tell one story in seven minutes: Saturday’s food distribution is short a driver, and Turnout gets it covered, run and reported.

## Seven-minute script

| Time | On screen | What to say | Rating row |
| --- | --- | --- | --- |
| 0:00–0:35 | Coverage | The problem, with one coordinator’s own words and one sourced number | Addresses the prompt |
| 0:35–1:10 | Coverage | Who Rosa and Maya are, and why the app opens on gaps | UX design |
| 1:10–2:10 | Who to ask, then book Daniel | How the two passes work, and why every score shows reasons | Modular, intelligent |
| 2:10–2:50 | Ask: “Who can drive on Saturday morning?” | How the question is read, and what it does when it can’t tell | Navigation and Q&A |
| 2:50–3:30 | New shift with a bad time, then a 16-year-old as driver | One format check and one meaning check, by name | Validation |
| 3:30–4:10 | Maya signs up, then check-in | The volunteer’s side, with no hours typed twice | Prompt, UX design |
| 4:10–4:55 | Report builder: change the grouping, export the PDF | What the coordinator decides from it | Reports |
| 4:55–6:05 | Code: `matching.py`, its test, the schema | Language choice, four layers, data structures, comments | Language, comments, modular, storage |
| 6:05–6:35 | Accessibility panel, then the prompt-to-screen help page | Keyboard, contrast, text size, and how each phrase is met | UX design, instructions |
| 6:35–6:50 | Coverage, now with fewer open places | Close on the shift that is covered, and thank the judges | Organization |

That leaves ten seconds spare. The one-minute warning comes at 6:00, near the end of the code section. If you are behind, cut to the Accessibility panel at once.

**Speaking:** give each member one continuous block, not alternating lines. Whoever isn’t speaking drives the laptop.

## Three-minute setup

1. Open the laptop, already charged and set to stay awake, with notifications off.
2. Start Turnout and press **Reset demo data**.
3. Open the code editor at `matching.py`, with the font at 18 or larger.
4. Set screen brightness to full and turn the screen toward the judges.
5. Put the binder on the table and wake the backup laptop.
6. Wait quietly. You may not speak with the judges during setup.

## If something goes wrong

| Problem | What to do |
| --- | --- |
| The app closes | Reopen it. The data is saved, so carry on from the same screen. |
| The laptop fails | Move to the backup, already on the same screen with the same data |
| No Wi-Fi | Nothing changes. Say so, because it is a design choice. |
| Both laptops fail | Present from the printed screens in the binder |

## Questions to prepare for

| Likely question | What a strong answer covers |
| --- | --- |
| Why Python? | The seven criteria, what came second, and the trade-off you accepted |
| How does the matching work? | Two passes, the five factors, Daniel’s score worked out loud |
| Could the matching be unfair? | Age only for legal limits, rest points spread the work, new people start at 80%, a person decides |
| Is Ask really intelligent? | It understands questions using rules. Why that beats a cloud model here: offline, private, repeatable. |
| What if two people edit at once? | One computer by design. Booking is a transaction, so a place can’t be given twice. |
| How do volunteers use it from home? | They can’t yet. The rules are separate from the screens, so a web version is the next step. |
| How is personal data protected? | Hashed passwords, limited fields, coordinator-only details, nothing leaves the computer |
| How did you test it? | Number of tests, the generated cases, and what real users got stuck on |
| What was hardest? | The stuck driver place, and how the algorithm moves Daniel |
| Did you use AI? | Exactly what for, what you changed, and where it is credited in the binder |
| What would you do next? | One thing a coordinator asked for that you left out, and why |

Answer in two or three sentences, then stop. If you don’t know, say so and say how you would find out.

## Binder

The guidelines require documentation. Show it, and take it with you when you leave.

- [ ] Readme: what it does, how to start it, how to use it, who made it
- [ ] The full source code, printed or on the laptop
- [ ] Libraries, fonts and templates, each with its license
- [ ] AI use log and credits
- [ ] Research sources in MLA format, with interview notes and permissions
- [ ] Database diagram, layer diagram and test results
- [ ] User testing notes: what people struggled with and what you changed
- [ ] A sample report and service record
- [ ] One-page index that matches each rating row to a page

## Rehearsal

| When | What | Pass when |
| --- | --- | --- |
| Week 7 | Read-through, then a timed run each day | Under 7:00 three times running |
| Week 8 | Full run on battery with Wi-Fi off, and judges who don’t code | They can explain what Turnout does |
| Week 8 | Mock judging with the official rating sheet, three scorers | No program row below its top band |
| Two days before | Fresh install on both laptops, full run on each | No errors |

## Event day

- [ ] Conference nametag, and photo ID matching the name on it
- [ ] FBLA dress code. Breaking it costs 5 points, and so does arriving late.
- [ ] No more than three devices, all fully charged
- [ ] HDMI adapter for finals
- [ ] No external speakers, projector, food or animals
- [ ] Links and QR codes may be shown, but judges may not scan or click them
- [ ] Every member speaks
- [ ] Nothing left behind with the judges
- [ ] No recording, and no watching other finalists in this event

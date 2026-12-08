# Findings and Interpretation

425/chvercel [fill in, e.g. "ACC 625, jsmith22"]

This file is entirely yours — `bot.py` never reads or writes it. `FACTS.md`, the CSVs, and the charts are the computed half of this lab; this file is the judgment half. Replace every bracketed placeholder below with your actual answer. A few sentences per item is normally enough.

## Part 2 — Logins by day of week

The majority of the logins occur during the weekday while there is a stark dropoff during the weekend. Tuesday and Wendsenday have the highest number of logins on average throughout the week. With EJEEANNEAU21 second on the list. 

## Part 3 — The failure-rate list
The highest failure rate is admin with the majority of empoloyees well below that rate of 100%
[What did you notice at the very top of the username failure-rate ranking, and why is it suspicious?]

**Post-termination logins:** There is about 4595 logins by 5 former employees with KMathwen54 having 3,255 logins after termination. He ended up leaving nine years ago and is still logging in succesfully with 2289 successful logins. 

**Inactive accounts (30+ days, not terminated):** 2 employees have inactive accounts which are AFilon70 and EJeanneau51. The last employee is also the one who has a 82% failure rate.

**Non-employee logins:** This would be admin who has 1277 attempts with all of them being failures. 

## Part 4 — Who deleted the records

Your candidate and one-sentence reasoning:

DSketch54 because the gaps fall on 13 dates and on each of those dates he is gone/missing while the volume and time match. 

The agent's take:
- Agent's answer: The LogEntry sequence breaks on 13 dates, and on every one DSketch54 has no surviving records, while the number of missing IDs and the time window of each gap match his normal login volume and daily pattern. No other user shows that combination across all 13 dates, so he is the most likely candidate, though this ranks suspects and does not prove he deleted anything.
- Do you agree? Yes because they choose the same account with the same reasoning. 

## Part 5 — Holidays

Your baseline/expectation and what the bot found:

I expect that the AI will find eitehr a single or multiple holidays as outliers. The code noted the indepednce day as the main outlier and the reason for the fraud. 
The agent's take:
Independence Day is the outlier: it logged 8,533 attempts (about 105% of a normal Monday, versus roughly 2% on the other holidays), and 8,444 of them were failed logins from North Korea against the single account EJeanneau51, which looks like a brute-force attack that I'd check for any successful login.
I agree as my chart from claude code depicts this holiday as the outlier as well. 

## Part 6 — Travel distance

Your threshold and what the bot flagged:

I ignored moves under 50 miles because the locations are approximate, and flagged a pair when the time between logins was shorter than driving at 65 mph would take. A flagged pair also counted as physically impossible if the time was shorter than flying would take, at 500 mph plus 3 hours for airports.

The agent's take:
2022-06-16 23:46 (Illinois) to 06-17 07:53 (California): investigate. The gap is 8.12 hours against 6.56 hours of flying, which leaves about 90 minutes for everything else. No flight leaves near midnight, and the California login was a failure. If the timestamps are local, the margin shifts by about two hours, which doesn't change my call.
2022-08-23 20:25 (Illinois) to 08-24 07:51 (California): ambiguous. The gap is 11.43 hours, so a red-eye is barely possible. The same Illinois IP (165.254.183.26) logged in that morning and that evening, and she was in California the afternoon before. I'd hold it until I see travel records.
2022-11-23 22:48 (California) to 11-24 19:14 (Illinois): explainable. The gap is 20.42 hours at about 87 mph, which fits flying home for Thanksgiving. Both logins succeeded, and it is the only pair where the later login isn't a morning one.

This is very similar to what claude code discovered. So i would say that I agree in the analysis
## Part 7 — What we found on our own
What I found: the 8,444 North Korean attempts on July 4 came exactly one second apart. They're stamped 04:11–06:31, but by ID number they're mixed in with logins recorded from 05:54 to 23:32. They account for all 88 places where the log's time runs backwards, and the account was never locked despite 8,444 straight failures.
Worth escalating: yes, because the log's timestamps can't be trusted for these rows and repeated failures don't trigger a lockout.
One additional check: compare the July 4 entries with the authentication server's or firewall's own logs, to learn when the attack really happened and whether the system records its own clock or the device's.

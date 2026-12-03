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


The agent's take:
Independence Day is the outlier: it logged 8,533 attempts (about 105% of a normal Monday, versus roughly 2% on the other holidays), and 8,444 of them were failed logins from North Korea against the single account EJeanneau51, which looks like a brute-force attack that I'd check for any successful login.
I agree as my chart from claude code depicts this holiday as the outlier as well. 

## Part 6 — Travel distance

Your threshold and what the bot flagged:

[What threshold or rule did you use, and how many pairs did it flag?]

The agent's take:
- Agent's answer: [paste it]
- Do you agree? [yes/no, and why or why not]

## Part 7 — What we found on our own

[What did you look for? What (if anything) did you find? Do you think it's worth escalating? What's one additional check that would help you decide?]

"""Login Analysis audit bot -- ACC 425, chvercel.

Applies rule-based tests to the authentication log and regenerates FACTS.md
(plus any charts) every time it runs. Never reads or writes INTERPRETATION.md.

Run:  python3 bot.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write PNGs without needing a display
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CHARTS = ROOT / "charts"
FACTS = ROOT / "FACTS.md"

# Policy: assume today's date is December 1, 2022 for staleness questions.
TODAY = pd.Timestamp("2022-12-01")

DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def load_logins() -> pd.DataFrame:
    """Read the gzip log directly (no unzip step). Date is YYYY-MM-DD."""
    df = pd.read_csv(DATA / "login_log.csv.gz")
    df["Date"] = pd.to_datetime(df["Date"], format="%Y-%m-%d")
    return df


def load_employees() -> pd.DataFrame:
    """Read employees. Dates are M/D/YYYY; a blank EndDate stays null (NaT)."""
    df = pd.read_csv(DATA / "employee_data.csv")
    for col in ("StartDate", "EndDate"):
        df[col] = pd.to_datetime(df[col], format="%m/%d/%Y")
    return df


# --------------------------------------------------------------------------- #
# Part 2 -- basic login facts
# --------------------------------------------------------------------------- #
def part2_basic_facts(logins: pd.DataFrame, employees: pd.DataFrame) -> list[str]:
    """Compute Part 2 facts (a-d), draw the day-of-week chart, return markdown lines."""
    lines = ["## Part 2 — Basic login facts", ""]

    # a. Total login attempts
    total = len(logins)
    lines.append(f"**a. Total login attempts:** {total:,}")
    lines.append("")

    # b. Percentage of all attempts that failed
    failures = (logins["LoginSuccess"] == "Failure").sum()
    fail_pct = round(failures / total * 100, 2)
    lines.append(f"**b. Failed login attempts:** {failures:,} of {total:,} = **{fail_pct:.2f}%**")
    lines.append("")

    # c. Attempts by day of week (Monday -> Sunday), table + chart
    by_dow = (
        logins["Date"].dt.day_name().value_counts().reindex(DAY_ORDER, fill_value=0)
    )
    lines.append("**c. Login attempts by day of week:**")
    lines.append("")
    lines.append("| Day | Attempts | Share of total |")
    lines.append("|---|---:|---:|")
    for day, n in by_dow.items():
        lines.append(f"| {day} | {n:,} | {n / total * 100:.2f}% |")
    lines.append("")

    CHARTS.mkdir(exist_ok=True)
    chart_path = CHARTS / "logins_by_day_of_week.png"
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(by_dow.index, by_dow.values, color="#3b6ea5")
    ax.set_title("Login attempts by day of week (May 1 – Nov 30, 2022)")
    ax.set_ylabel("Login attempts")
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    ax.spines[["top", "right"]].set_visible(False)
    for i, n in enumerate(by_dow.values):
        ax.text(i, n, f"{n:,}", ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(chart_path, dpi=150)
    plt.close(fig)
    rel = chart_path.relative_to(ROOT).as_posix()
    lines.append(f"![Login attempts by day of week]({rel})")
    lines.append("")

    # d. Average attempts per employee per day that employee was actually active.
    # Inner join: only usernames that are real employees. An "active day" is a
    # (UserName, Date) pair with at least one attempt; days with no attempts are
    # not counted (they are absent, not zero).
    emp_logins = logins[logins["UserName"].isin(employees["UserName"])]
    per_emp_day = emp_logins.groupby(["UserName", "Date"]).size()
    avg_per_active_day = round(per_emp_day.mean(), 2)
    lines.append(
        "**d. Average login attempts per employee per active day:** "
        f"**{avg_per_active_day:.2f}**  "
    )
    lines.append(
        f"({len(emp_logins):,} employee attempts ÷ {len(per_emp_day):,} employee-days "
        f"with at least one attempt; {emp_logins['UserName'].nunique():,} employees. "
        f"Excludes {total - len(emp_logins):,} attempts by usernames not in employee_data.csv.)"
    )
    lines.append("")

    return lines


# --------------------------------------------------------------------------- #
# Employee login totals -> employee_logins.csv
# --------------------------------------------------------------------------- #
def employee_login_totals(logins: pd.DataFrame, employees: pd.DataFrame) -> list[str]:
    """Successful/failed login totals for EVERY employee; write employee_logins.csv.

    Left join from employee_data.csv, so employees who never appear in the log
    are kept. For them the join yields null counts; the question asks for 0 in
    that case, and a count of zero attempts is a real zero (not missing data),
    so those nulls -- and only those -- are filled with 0. Log usernames that
    are not employees are dropped by the left join.
    """
    counts = (
        logins.groupby(["UserName", "LoginSuccess"]).size().unstack()
        .rename(columns={"Success": "SuccessfulLogins", "Failure": "FailedLogins"})
    )
    table = employees[["UserName", "FirstName", "LastName"]].merge(
        counts, on="UserName", how="left"
    )
    never_logged = table[["SuccessfulLogins", "FailedLogins"]].isna().all(axis=1).sum()
    for col in ("SuccessfulLogins", "FailedLogins"):
        table[col] = table[col].fillna(0).astype(int)
    table["EmployeeName"] = table["FirstName"] + " " + table["LastName"]
    table = table[["UserName", "EmployeeName", "SuccessfulLogins", "FailedLogins"]]
    # UserName as tie-breaker so the file is identical on every run.
    table = table.sort_values(
        ["SuccessfulLogins", "UserName"], ascending=[False, True], kind="mergesort"
    )

    out_path = ROOT / "employee_logins.csv"
    table.to_csv(out_path, index=False)

    return [
        "## Employee login totals",
        "",
        f"**Rows in `{out_path.name}`:** {len(table):,} (one per employee in employee_data.csv)",
        "",
        f"- Left join employee_data.csv → login_log.csv.gz; sorted by SuccessfulLogins descending.",
        f"- {len(table) - never_logged:,} employees have at least one attempt in the log; "
        f"{never_logged:,} have none and show 0 successful / 0 failed.",
        "",
    ]


# --------------------------------------------------------------------------- #
# Failure rate by username (every username in the log)
# --------------------------------------------------------------------------- #
def username_failure_rates(
    logins: pd.DataFrame, employees: pd.DataFrame, top_n: int = 15
) -> list[str]:
    """Failure rate (failed / total attempts) for every username in the log.

    Driven from the log, then LEFT JOINed to employees so non-employee usernames
    are kept. Their EmployeeName stays null (shown blank) -- not filled in.
    """
    stats = logins.groupby("UserName").agg(
        TotalAttempts=("LoginSuccess", "size"),
        FailedLogins=("LoginSuccess", lambda s: (s == "Failure").sum()),
    ).reset_index()
    stats["FailureRate"] = stats["FailedLogins"] / stats["TotalAttempts"]

    names = employees[["UserName", "FirstName", "LastName"]].copy()
    names["EmployeeName"] = names["FirstName"] + " " + names["LastName"]
    stats = stats.merge(names[["UserName", "EmployeeName"]], on="UserName", how="left")
    stats["IsEmployee"] = stats["EmployeeName"].notna()

    stats = stats.sort_values(
        ["FailureRate", "UserName"], ascending=[False, True], kind="mergesort"
    )
    top = stats.head(top_n)

    lines = [
        "## Failure rate by username",
        "",
        f"All {len(stats):,} usernames that appear in the log "
        f"({stats['IsEmployee'].sum():,} employees, {(~stats['IsEmployee']).sum():,} not in "
        "employee_data.csv). Failure rate = failed ÷ total attempts. "
        f"Top {top_n}, sorted by failure rate descending:",
        "",
        "| # | UserName | EmployeeName | Employee? | Total attempts | Failed | Failure rate |",
        "|---:|---|---|---|---:|---:|---:|",
    ]
    for rank, r in enumerate(top.itertuples(index=False), start=1):
        name = r.EmployeeName if pd.notna(r.EmployeeName) else "_(null — not an employee)_"
        lines.append(
            f"| {rank} | {r.UserName} | {name} | {'Yes' if r.IsEmployee else 'No'} | "
            f"{r.TotalAttempts:,} | {r.FailedLogins:,} | {r.FailureRate * 100:.2f}% |"
        )
    lines.append("")

    # Chart: top N as horizontal bars, colored by rule so the odd ones pop out.
    #   red    = username not in employee_data.csv
    #   orange = employee whose rate is an extreme outlier (> Q3 + 3 x IQR)
    #   grey   = everyone else
    rates = stats["FailureRate"]
    q1, median, q3 = rates.quantile([0.25, 0.5, 0.75])
    extreme = q3 + 3 * (q3 - q1)

    colors = [
        "#c0392b" if not r.IsEmployee
        else "#e67e22" if r.FailureRate > extreme
        else "#a6acaf"
        for r in top.itertuples(index=False)
    ]
    fig, ax = plt.subplots(figsize=(9, 6.5))
    y = range(len(top))
    ax.barh(y, top["FailureRate"] * 100, color=colors)
    ax.set_yticks(list(y))
    ax.set_yticklabels(top["UserName"])
    ax.invert_yaxis()  # highest rate on top
    for i, r in enumerate(top.itertuples(index=False)):
        ax.text(r.FailureRate * 100 + 0.8, i,
                f"{r.FailureRate * 100:.1f}%  ({r.FailedLogins:,}/{r.TotalAttempts:,})",
                va="center", fontsize=8)
    ax.axvline(median * 100, color="#34495e", linestyle="--", linewidth=1)
    ax.set_xlim(0, 118)
    ax.set_xlabel("Failure rate (% of attempts that failed)")
    ax.set_title(f"Top {top_n} usernames by login failure rate")
    ax.spines[["top", "right"]].set_visible(False)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    ax.legend(
        handles=[
            Patch(color="#c0392b", label="Not in employee_data.csv"),
            Patch(color="#e67e22", label=f"Employee, extreme outlier (> {extreme * 100:.1f}% = Q3 + 3×IQR)"),
            Patch(color="#a6acaf", label="Employee"),
            Line2D([], [], color="#34495e", linestyle="--", linewidth=1,
                   label=f"Median of all {len(stats)} usernames ({median * 100:.1f}%)"),
        ],
        loc="lower right", fontsize=8, frameon=False,
    )
    fig.tight_layout()
    CHARTS.mkdir(exist_ok=True)
    chart_path = CHARTS / "failure_rate_by_username.png"
    fig.savefig(chart_path, dpi=150)
    plt.close(fig)

    lines.append(f"![Top {top_n} usernames by login failure rate]({chart_path.relative_to(ROOT).as_posix()})")
    lines.append("")
    lines.append(
        f"Chart colors are rule-based: red = username not in employee_data.csv; "
        f"orange = employee with failure rate above Q3 + 3×IQR "
        f"({q3 * 100:.2f}% + 3 × {(q3 - q1) * 100:.2f}% = {extreme * 100:.2f}%). "
        f"Dashed line = median across all usernames ({median * 100:.2f}%)."
    )
    lines.append("")
    return lines


# --------------------------------------------------------------------------- #
# Post-termination logins -> post_termination_logins.csv
# --------------------------------------------------------------------------- #
def post_termination_logins(logins: pd.DataFrame, employees: pd.DataFrame) -> list[str]:
    """Every login whose Date is 1+ day after the employee's EndDate.

    Inner join (needs an employee record AND a login). A null EndDate means
    still employed, so the comparison is null and the row is excluded -- the
    blank is never treated as a date or as 0. Logins ON the EndDate are not
    flagged (0 days after).
    """
    m = logins.merge(employees, on="UserName", how="inner")
    days_after = (m["Date"] - m["EndDate"]).dt.days  # NaN where EndDate is null
    flagged = m[days_after >= 1].copy()
    flagged["EmployeeName"] = flagged["FirstName"] + " " + flagged["LastName"]
    flagged = flagged.rename(columns={"Date": "LoginDate"}).sort_values("LogEntry")
    cols = ["LogEntry", "EmployeeName", "EndDate", "LoginDate", "LoginSuccess"]
    out = flagged[cols].copy()
    for c in ("EndDate", "LoginDate"):
        out[c] = out[c].dt.strftime("%Y-%m-%d")
    out_path = ROOT / "post_termination_logins.csv"
    out.to_csv(out_path, index=False)

    lines = [
        "## Logins after termination",
        "",
        f"**Logins dated 1+ day after the employee's EndDate:** {len(out):,} "
        f"(by {flagged['UserName'].nunique()} former employees). "
        f"Full list in [`{out_path.name}`]({out_path.name}) — columns "
        + ", ".join(cols) + ", sorted by LogEntry ascending.",
        "",
        "| UserName | EmployeeName | EndDate | First login after | Last login after | Logins | Successful | Failed |",
        "|---|---|---|---|---|---:|---:|---:|",
    ]
    summary = (
        flagged.groupby(["UserName", "EmployeeName", "EndDate"])
        .agg(First=("LoginDate", "min"), Last=("LoginDate", "max"),
             Logins=("LogEntry", "size"),
             Success=("LoginSuccess", lambda s: (s == "Success").sum()))
        .reset_index().sort_values("Logins", ascending=False)
    )
    for r in summary.itertuples(index=False):
        lines.append(
            f"| {r.UserName} | {r.EmployeeName} | {r.EndDate:%Y-%m-%d} | {r.First:%Y-%m-%d} | "
            f"{r.Last:%Y-%m-%d} | {r.Logins:,} | {r.Success:,} | {r.Logins - r.Success:,} |"
        )
    lines += ["", "First 10 rows of the list:", "", "| " + " | ".join(cols) + " |",
              "|" + "---|" * len(cols)]
    for r in out.head(10).itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in r) + " |")
    lines.append("")
    return lines


# --------------------------------------------------------------------------- #
# Inactive accounts (not terminated, 30+ days since last login)
# --------------------------------------------------------------------------- #
def inactive_accounts(logins: pd.DataFrame, employees: pd.DataFrame) -> list[str]:
    """Current employees (null EndDate) with 1+ login whose last login is 30+ days before TODAY.

    Inner join: employees with no logins at all have no LastLoginDate (null),
    so they are excluded rather than given a made-up gap.
    """
    current = employees[employees["EndDate"].isna()]
    last = logins.groupby("UserName")["Date"].max().rename("LastLoginDate")
    a = current[["UserName"]].merge(last, left_on="UserName", right_index=True, how="inner")
    a["TimeToLogin"] = (TODAY - a["LastLoginDate"]).dt.days
    flagged = a[a["TimeToLogin"] >= 30].sort_values(
        ["TimeToLogin", "UserName"], ascending=[False, True]
    )

    lines = [
        "## Inactive accounts (not terminated, 30+ days since last login)",
        "",
        f"Of {len(a):,} current employees (blank EndDate) with at least one login, "
        f"**{len(flagged)}** last logged in 30+ days before {TODAY:%Y-%m-%d}. "
        "TimeToLogin = days from last login to that date.",
        "",
        "| UserName | LastLoginDate | TimeToLogin |",
        "|---|---|---:|",
    ]
    for r in flagged.itertuples(index=False):
        lines.append(f"| {r.UserName} | {r.LastLoginDate:%Y-%m-%d} | {r.TimeToLogin} |")
    lines.append("")
    return lines


# --------------------------------------------------------------------------- #
# Non-employee logins
# --------------------------------------------------------------------------- #
def non_employee_logins(logins: pd.DataFrame, employees: pd.DataFrame) -> list[str]:
    """Attempts whose UserName has no match in employee_data.csv (left anti-join)."""
    ne = logins[~logins["UserName"].isin(employees["UserName"])]
    n_success = (ne["LoginSuccess"] == "Success").sum()
    n_fail = (ne["LoginSuccess"] == "Failure").sum()
    fails = ne[ne["LoginSuccess"] == "Failure"]
    by_country = fails["Country"].value_counts(dropna=False)
    by_country = by_country.sort_index().sort_values(ascending=False, kind="mergesort")

    users = ", ".join(f"`{u}` ({n:,})" for u, n in ne["UserName"].value_counts().items())
    lines = [
        "## Logins by usernames not in the employee file",
        "",
        f"**Attempts with no matching employee:** {len(ne):,} — usernames: {users}",
        "",
        f"- Succeeded: **{n_success:,}**",
        f"- Failed: **{n_fail:,}**",
        "",
        f"Failures by country ({by_country.size} countries):",
        "",
        "| Country | Failed attempts | Share of failures |",
        "|---|---:|---:|",
    ]
    for country, n in by_country.items():
        label = country if pd.notna(country) else "_(null)_"
        lines.append(f"| {label} | {n:,} | {n / n_fail * 100:.2f}% |")
    lines.append("")
    return lines


# --------------------------------------------------------------------------- #
# Missing LogEntry numbers -> missing_log_entries.csv (+ evidence on who)
# --------------------------------------------------------------------------- #
def missing_log_entries(logins: pd.DataFrame, top_n: int = 10) -> list[str]:
    """LogEntry should rise by exactly 1. List every number missing between min and max.

    Also computes raw evidence for the "who deleted them" question: the dates the
    gaps fall on, and which usernames are unusually absent on exactly those dates.
    """
    log = logins.sort_values("LogEntry").reset_index(drop=True)
    ids = log["LogEntry"]
    full = pd.RangeIndex(ids.min(), ids.max() + 1)
    missing = full.difference(pd.Index(ids))
    out_path = ROOT / "missing_log_entries.csv"
    pd.DataFrame({"LogEntry": missing}).to_csv(out_path, index=False)

    # Each gap = a row whose LogEntry jumps by more than 1 from the previous row.
    step = ids.diff()
    gap_idx = log.index[step > 1]
    n_gaps = len(gap_idx)
    gap = pd.DataFrame({
        "Date": log.loc[gap_idx, "Date"].values,           # date of the row after the gap
        "PrevDate": log.loc[gap_idx - 1, "Date"].values,   # date of the row before it
        "Missing": (step[gap_idx] - 1).astype(int).values,
        "Hour": pd.to_datetime(log.loc[gap_idx - 1, "LoginTime"], format="%H:%M:%S").dt.hour.values,
    })
    assert gap["Missing"].sum() == len(missing)
    gap_days = sorted(set(gap["Date"]) | set(gap["PrevDate"]))
    per_day = gap.groupby("Date")["Missing"].sum()

    lines = [
        "## Missing LogEntry numbers",
        "",
        f"LogEntry runs from {ids.min():,} to {ids.max():,} ({len(full):,} numbers) but the log "
        f"has {len(ids):,} rows (no duplicates: {ids.duplicated().sum() == 0}).",
        "",
        f"**Missing LogEntry numbers: {len(missing):,}** in {n_gaps} gaps "
        f"(largest gap: {gap['Missing'].max()} consecutive). "
        f"Full list in [`{out_path.name}`]({out_path.name}), sorted ascending.",
        "",
        f"Gaps fall on only **{len(gap_days)} dates**, and only between "
        f"{gap['Hour'].min():02d}:00 and {gap['Hour'].max():02d}:59:",
        "",
        "| Date | Day | Missing entries |",
        "|---|---|---:|",
    ]
    for day in gap_days:
        lines.append(f"| {day:%Y-%m-%d} | {day:%a} | {int(per_day.get(day, 0)):,} |")
    lines.append("")

    # Evidence: for each username, how often they appear on gap days vs. other
    # days within their own first-to-last-login span. A user whose records were
    # deleted would vanish on gap days despite normally being present.
    all_days = pd.Index(sorted(log["Date"].unique()))
    gap_set = set(gap_days)
    rows = []
    for user, days in log.groupby("UserName")["Date"]:
        present = set(days)
        span = all_days[(all_days >= days.min()) & (all_days <= days.max())]
        g = [d for d in span if d in gap_set]
        ng = [d for d in span if d not in gap_set]
        if len(g) < len(gap_days) or not ng:   # only users active across every gap day's span
            continue
        rate_g = sum(d in present for d in g) / len(g)
        rate_ng = sum(d in present for d in ng) / len(ng)
        per_active_day = len(days) / len(present)
        rows.append((user, rate_ng, rate_g, rate_ng - rate_g, per_active_day))
    ev = pd.DataFrame(rows, columns=["UserName", "NonGap", "Gap", "Drop", "PerDay"])
    ev = ev.sort_values(["Drop", "UserName"], ascending=[False, True]).head(top_n)

    lines += [
        f"Usernames who most often **disappear on gap days** (share of days present in the log, "
        f"gap days vs. all other days in that user's first-to-last-login span; top {top_n}). "
        f"For comparison: {len(missing):,} missing ÷ {len(gap_days)} gap days = "
        f"{len(missing) / len(gap_days):.1f} per day.",
        "",
        "| UserName | Present on non-gap days | Present on gap days | Drop | Avg attempts per active day |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in ev.itertuples(index=False):
        lines.append(
            f"| {r.UserName} | {r.NonGap * 100:.1f}% | {r.Gap * 100:.1f}% | "
            f"{r.Drop * 100:.1f} pts | {r.PerDay:.1f} |"
        )
    lines.append("")
    return lines


# --------------------------------------------------------------------------- #
# Holidays -> holiday_summary.csv
# --------------------------------------------------------------------------- #
HOLIDAYS = {
    "Memorial Day": "2022-05-30",
    "Independence Day": "2022-07-04",
    "Labor Day": "2022-09-05",
    "Thanksgiving": "2022-11-24",
}


def holiday_logins(logins: pd.DataFrame) -> list[str]:
    """Compare login volume on the four 2022 closed holidays to two baselines.

    Baselines (both use non-holiday days only, so holidays don't drag them down):
      * Open-day baseline  = mean attempts on the same weekday. What the day would
        look like if the company had been open.
      * Closed-day baseline = mean attempts on Sundays, the quietest day of the week.
        What a day with the office closed normally looks like.
    Also reports attempts from outside the United States separately, since a
    burst of foreign traffic would otherwise hide inside the holiday total.
    """
    hol_dates = pd.to_datetime(list(HOLIDAYS.values()))
    daily = logins.groupby("Date").agg(
        Attempts=("LogEntry", "size"),
        Successful=("LoginSuccess", lambda s: (s == "Success").sum()),
        DistinctUsers=("UserName", "nunique"),
        NonUS=("Country", lambda s: (s != "United States").sum()),
    )
    daily["DayOfWeek"] = daily.index.day_name()
    normal = daily[~daily.index.isin(hol_dates)]
    dow_mean = normal.groupby("DayOfWeek")["Attempts"].mean()
    dow_min = normal.groupby("DayOfWeek")["Attempts"].min()
    dow_n = normal.groupby("DayOfWeek")["Attempts"].size()
    dow_users = normal.groupby("DayOfWeek")["DistinctUsers"].mean()
    sun_mean = dow_mean["Sunday"]
    sun_min = dow_min["Sunday"]

    rows = []
    for name, d in HOLIDAYS.items():
        d = pd.Timestamp(d)
        r = daily.loc[d]
        top_foreign = logins[(logins["Date"] == d) & (logins["Country"] != "United States")]
        rows.append({
            "Holiday": name,
            "Date": f"{d:%Y-%m-%d}",
            "DayOfWeek": r.DayOfWeek,
            "LoginAttempts": int(r.Attempts),
            "Successful": int(r.Successful),
            "Failed": int(r.Attempts - r.Successful),
            "FailureRatePct": round((r.Attempts - r.Successful) / r.Attempts * 100, 2),
            "DistinctUsers": int(r.DistinctUsers),
            "AttemptsFromOutsideUS": int(r.NonUS),
            "AttemptsUSOnly": int(r.Attempts - r.NonUS),
            "SameWeekdayAvg_NonHoliday": round(dow_mean[r.DayOfWeek], 1),
            "SameWeekdayMin_NonHoliday": int(dow_min[r.DayOfWeek]),
            "SameWeekdayDaysInBaseline": int(dow_n[r.DayOfWeek]),
            "SameWeekdayAvgUsers": round(dow_users[r.DayOfWeek], 1),
            "PctOfSameWeekdayAvg": round(r.Attempts / dow_mean[r.DayOfWeek] * 100, 2),
            "SundayAvg_ClosedDayBaseline": round(sun_mean, 1),
            "SundayMin": int(sun_min),
            "PctOfSundayAvg": round(r.Attempts / sun_mean * 100, 2),
            "USOnlyPctOfSundayAvg": round((r.Attempts - r.NonUS) / sun_mean * 100, 2),
            "FewerThanExpected": bool(r.Attempts < sun_mean),
            "ForeignCountries": "; ".join(
                f"{c} ({n:,})" for c, n in top_foreign["Country"].value_counts().items()
            ) or None,
            "ForeignTargetUsers": "; ".join(
                f"{u} ({n:,})" for u, n in top_foreign["UserName"].value_counts().items()
            ) or None,
        })
    summary = pd.DataFrame(rows)
    out_path = ROOT / "holiday_summary.csv"
    summary.to_csv(out_path, index=False)

    lines = [
        "## Holidays (company closed)",
        "",
        "**Expectation.** If closed, a holiday should look like a non-working day, so the "
        f"main comparison is the **average non-holiday Sunday ({sun_mean:,.1f} attempts; "
        f"lowest Sunday {sun_min:,})**, the quietest day of the week. The same-weekday "
        "average shows what the day would have looked like if the company had been open. "
        "Both baselines leave out the holidays themselves. "
        f"Full comparison in [`{out_path.name}`]({out_path.name}).",
        "",
        "| Holiday | Date | Day | Attempts | Failed | Users | From outside US | "
        "Same-weekday avg | % of same-weekday | % of Sunday avg | US-only % of Sunday avg |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in summary.itertuples(index=False):
        lines.append(
            f"| {r.Holiday} | {r.Date} | {r.DayOfWeek[:3]} | {r.LoginAttempts:,} | "
            f"{r.Failed:,} ({r.FailureRatePct:.1f}%) | {r.DistinctUsers} | "
            f"{r.AttemptsFromOutsideUS:,} | {r.SameWeekdayAvg_NonHoliday:,.1f} | "
            f"{r.PctOfSameWeekdayAvg:.2f}% | {r.PctOfSundayAvg:.2f}% | {r.USOnlyPctOfSundayAvg:.2f}% |"
        )
    lines.append("")

    # Chart: per holiday, actual attempts (US vs outside-US stacked) beside the
    # Sunday baseline. The y-axis is capped so the small bars stay readable; any
    # bar taller than the cap is cut off, marked, and labeled with its true total.
    x = np.arange(len(summary))
    w = 0.38
    cap = max(sun_mean, summary["AttemptsUSOnly"].max()) * 1.6
    us = summary["AttemptsUSOnly"].to_numpy()
    foreign = summary["AttemptsFromOutsideUS"].to_numpy()
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.bar(x - w / 2, np.minimum(us, cap), w, color="#3b6ea5", label="Actual — from US")
    ax.bar(x - w / 2, np.clip(foreign, 0, cap - np.minimum(us, cap)), w,
           bottom=np.minimum(us, cap), color="#c0392b", label="Actual — from outside US")
    ax.bar(x + w / 2, [sun_mean] * len(x), w, color="#bdc3c7",
           label=f"Baseline — avg non-holiday Sunday ({sun_mean:,.0f})")
    for i, r in enumerate(summary.itertuples(index=False)):
        total = r.LoginAttempts
        if total > cap:
            # zig-zag break marker near the top of the clipped bar
            xs = np.linspace(i - w, i, 7)
            ys = cap * 0.93 + np.array([0, 1, -1, 1, -1, 1, 0]) * cap * 0.012
            ax.fill_between(xs, ys - cap * 0.012, ys + cap * 0.012, color="white", zorder=3)
            ax.text(i - w / 2, cap * 1.01,
                    f"{total:,} total ↑ (bar cut off)\n{r.AttemptsFromOutsideUS:,} from {r.ForeignCountries.split(' (')[0]}\n"
                    f"{r.AttemptsUSOnly:,} from US",
                    ha="center", va="bottom", fontsize=8, color="#c0392b")
        else:
            ax.text(i - w / 2, total + cap * 0.01, f"{total:,}", ha="center", va="bottom", fontsize=9)
        ax.text(i + w / 2, sun_mean + cap * 0.01, f"{sun_mean:,.0f}", ha="center",
                va="bottom", fontsize=8, color="#566573")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{r.Holiday}\n{r.Date} ({r.DayOfWeek[:3]})" for r in summary.itertuples()])
    ax.set_ylim(0, cap * 1.25)
    ax.set_ylabel("Login attempts")
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    ax.set_title("Holiday login attempts vs. a normal closed day (Sunday average)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper right", fontsize=8, frameon=False)
    fig.tight_layout()
    CHARTS.mkdir(exist_ok=True)
    chart_path = CHARTS / "holiday_logins_vs_baseline.png"
    fig.savefig(chart_path, dpi=150)
    plt.close(fig)
    lines.append(f"![Holiday login attempts vs. Sunday baseline]({chart_path.relative_to(ROOT).as_posix()})")
    lines.append("")
    lines.append(
        f"Chart: y-axis capped at {cap * 1.25:,.0f} so the small bars stay readable; a bar cut off "
        "at the cap is marked with a break and labeled with its true total."
    )
    lines.append("")
    for r in summary.itertuples(index=False):
        if r.AttemptsFromOutsideUS:
            lines.append(
                f"- **{r.Holiday}:** {r.AttemptsFromOutsideUS:,} of {r.LoginAttempts:,} attempts "
                f"came from outside the US — countries: {r.ForeignCountries}; "
                f"usernames targeted: {r.ForeignTargetUsers}. "
                f"Without them, {r.AttemptsUSOnly:,} attempts remain."
            )
    lines.append("")
    return lines


# --------------------------------------------------------------------------- #
# Travel distance between consecutive U.S. logins -> distance_flags.csv
# --------------------------------------------------------------------------- #
EARTH_RADIUS_MI = 3958.8
MIN_MOVE_MI = 50        # ignore smaller moves: lat/long are approximate (city-level)
DRIVE_MPH = 65          # sustained highway driving speed
FLIGHT_MPH = 500        # commercial jet, gate to gate
FLIGHT_OVERHEAD_H = 3   # getting to the airport, security, boarding, deplaning


def travel_distance_flags(logins: pd.DataFrame, employees: pd.DataFrame) -> list[str]:
    """Compare location and time between each username's consecutive U.S. logins.

    Expectation: between two logins a person can only cover as much ground as
    they could actually travel in the time between them. For each pair:
      * DriveHoursNeeded  = miles / DRIVE_MPH
      * FlightHoursNeeded = miles / FLIGHT_MPH + FLIGHT_OVERHEAD_H
    A pair is FLAGGED when the user moved >= MIN_MOVE_MI and the time between the
    logins is shorter than the drive would take -- i.e. they could not have driven
    it and would have needed a flight. A flagged pair is PHYSICALLY IMPOSSIBLE
    if the time is also shorter than the flight would take.
    """
    us = logins[logins["Country"] == "United States"].copy()
    us["Timestamp"] = pd.to_datetime(
        us["Date"].dt.strftime("%Y-%m-%d") + " " + us["LoginTime"], format="%Y-%m-%d %H:%M:%S"
    )
    # Consecutive = by actual time of attempt (LogEntry breaks ties).
    us = us.sort_values(["UserName", "Timestamp", "LogEntry"])
    keep = ["LogEntry", "Timestamp", "LoginSuccess", "IPAddress", "Latitude", "Longitude", "State"]
    prev = us.groupby("UserName")[keep].shift()
    pairs = us[["UserName"] + keep].join(prev.add_prefix("Prev"))
    pairs = pairs.dropna(subset=["PrevLogEntry"])

    lat1, lon1, lat2, lon2 = (np.radians(pairs[c]) for c in
                              ("PrevLatitude", "PrevLongitude", "Latitude", "Longitude"))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    pairs["DistanceMiles"] = 2 * EARTH_RADIUS_MI * np.arcsin(np.sqrt(a))
    pairs["HoursBetween"] = (pairs["Timestamp"] - pairs["PrevTimestamp"]).dt.total_seconds() / 3600
    pairs["DriveHoursNeeded"] = pairs["DistanceMiles"] / DRIVE_MPH
    pairs["FlightHoursNeeded"] = pairs["DistanceMiles"] / FLIGHT_MPH + FLIGHT_OVERHEAD_H
    moved = pairs["DistanceMiles"] >= MIN_MOVE_MI

    flagged = pairs[moved & (pairs["HoursBetween"] < pairs["DriveHoursNeeded"])].copy()
    flagged["ImpliedMPH"] = flagged["DistanceMiles"] / flagged["HoursBetween"]
    flagged["SameDay"] = flagged["Timestamp"].dt.date == flagged["PrevTimestamp"].dt.date
    flagged["PhysicallyImpossible"] = flagged["HoursBetween"] < flagged["FlightHoursNeeded"]
    flagged["FlagReason"] = np.where(
        flagged["PhysicallyImpossible"],
        "Faster than a flight allows (time < FlightHoursNeeded)",
        "Too far to drive in the time between logins (time < DriveHoursNeeded); only possible by flying",
    )
    names = employees.assign(EmployeeName=employees["FirstName"] + " " + employees["LastName"])
    flagged = flagged.merge(names[["UserName", "EmployeeName"]], on="UserName", how="left")
    flagged = flagged.sort_values(["UserName", "Timestamp", "LogEntry"])

    out = pd.DataFrame({
        "UserName": flagged["UserName"],
        "EmployeeName": flagged["EmployeeName"],
        "PrevLogEntry": flagged["PrevLogEntry"].astype(int),
        "PrevDateTime": flagged["PrevTimestamp"].dt.strftime("%Y-%m-%d %H:%M:%S"),
        "PrevLoginSuccess": flagged["PrevLoginSuccess"],
        "PrevIPAddress": flagged["PrevIPAddress"],
        "PrevState": flagged["PrevState"],
        "PrevLatitude": flagged["PrevLatitude"],
        "PrevLongitude": flagged["PrevLongitude"],
        "LogEntry": flagged["LogEntry"],
        "DateTime": flagged["Timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S"),
        "LoginSuccess": flagged["LoginSuccess"],
        "IPAddress": flagged["IPAddress"],
        "State": flagged["State"],
        "Latitude": flagged["Latitude"],
        "Longitude": flagged["Longitude"],
        "DistanceMiles": flagged["DistanceMiles"].round(1),
        "HoursBetween": flagged["HoursBetween"].round(2),
        "ImpliedMPH": flagged["ImpliedMPH"].round(1),
        "DriveHoursNeeded": flagged["DriveHoursNeeded"].round(2),
        "FlightHoursNeeded": flagged["FlightHoursNeeded"].round(2),
        "SameDay": flagged["SameDay"],
        "PhysicallyImpossible": flagged["PhysicallyImpossible"],
        "FlagReason": flagged["FlagReason"],
    })
    out_path = ROOT / "distance_flags.csv"
    out.to_csv(out_path, index=False)

    n_flag = len(out)
    n_same = int(out["SameDay"].sum())
    n_impossible = int(out["PhysicallyImpossible"].sum())
    n_moved = int(moved.sum())
    moved_same_day = int((moved & (pairs["Timestamp"].dt.date == pairs["PrevTimestamp"].dt.date)).sum())

    lines = [
        "## Travel distance between consecutive U.S. logins",
        "",
        f"U.S. logins only ({len(us):,} attempts; {len(logins) - len(us):,} non-U.S. attempts excluded). "
        f"Each username's attempts are ordered by date and time, giving **{len(pairs):,} consecutive pairs**. "
        "Distance is the great-circle (haversine) distance between the two lat/long points.",
        "",
        "**Expectation.** A person can only be as far from their last login as they could "
        "actually travel in the time between the two logins:",
        "",
        f"- Moves under {MIN_MOVE_MI} miles are ignored — lat/long are approximate, city-level points.",
        f"- **Driving** at {DRIVE_MPH} mph: DriveHoursNeeded = miles ÷ {DRIVE_MPH}.",
        f"- **Flying** at {FLIGHT_MPH} mph plus {FLIGHT_OVERHEAD_H} h for airports: "
        f"FlightHoursNeeded = miles ÷ {FLIGHT_MPH} + {FLIGHT_OVERHEAD_H}.",
        "- A pair is **flagged** when the time between logins is shorter than the drive would take "
        "(they could not have driven it). It is **physically impossible** if the time is also "
        "shorter than the flight would take.",
        "",
        f"- Pairs that moved {MIN_MOVE_MI}+ miles: {n_moved:,} ({moved_same_day:,} of them on the same day)",
        f"- **Pairs flagged: {n_flag:,}**",
        f"- **Flagged pairs on the same day: {n_same:,}**",
        f"- Flagged pairs that are physically impossible (faster than a flight): {n_impossible:,}",
        f"- Full list in [`{out_path.name}`]({out_path.name}).",
        "",
    ]
    # Chart: every pair that moved MIN_MOVE_MI+ (grey = ordinary, red = flagged),
    # time on x (log scale) and distance on y, with the drive and flight limits
    # drawn as lines so the zone each pair falls in is visible at a glance.
    mv = pairs[moved]
    ok = mv[mv["HoursBetween"] >= mv["DriveHoursNeeded"]]
    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    x_lo, x_hi = 1, max(200, mv["HoursBetween"].max() * 1.2)
    y_hi = max(2000, mv["DistanceMiles"].max() * 1.45)
    hrs = np.geomspace(x_lo, x_hi, 400)
    drive = DRIVE_MPH * hrs
    flight = np.clip(FLIGHT_MPH * (hrs - FLIGHT_OVERHEAD_H), 0, None)
    ax.fill_between(hrs, np.maximum(drive, flight), y_hi, color="#c0392b", alpha=0.08, lw=0)
    ax.fill_between(hrs, drive, np.maximum(drive, flight), color="#e67e22", alpha=0.12, lw=0)
    ax.plot(hrs, drive, color="#566573", lw=1.2, ls="--",
            label=f"Driving limit ({DRIVE_MPH} mph)")
    ax.plot(hrs, flight, color="#c0392b", lw=1.2, ls=":",
            label=f"Flight limit ({FLIGHT_MPH} mph + {FLIGHT_OVERHEAD_H} h airports)")
    ax.scatter(ok["HoursBetween"], ok["DistanceMiles"], s=10, color="#aab7b8", alpha=0.6,
               label=f"Ordinary pair — drivable in time ({len(ok):,})", zorder=2)
    ax.scatter(flagged["HoursBetween"], flagged["DistanceMiles"], s=28, color="#c0392b",
               edgecolor="white", linewidth=0.5, label=f"Flagged pair — needs a flight ({n_flag:,})",
               zorder=3)
    ax.axhline(MIN_MOVE_MI, color="#bdc3c7", lw=0.8)
    ax.text(1.1, y_hi * 0.42, "Physically impossible\n(faster than a flight)", fontsize=8,
            color="#c0392b", va="top")
    ax.text(6.2, y_hi * 0.42, "Too far to drive —\nonly possible by flying", fontsize=8,
            color="#a04000", va="top")
    if n_flag:
        top = flagged["UserName"].value_counts()
        names_txt = ", ".join(f"{u} ({n})" for u, n in top.items())
        cx, cy = flagged["HoursBetween"].median(), flagged["DistanceMiles"].median()
        ax.annotate(f"All flagged pairs: {names_txt}\n(overnight Illinois ↔ California)",
                    xy=(cx, cy), xytext=(cx * 2.4, cy * 0.62), fontsize=8, color="#c0392b",
                    arrowprops=dict(arrowstyle="->", color="#c0392b", lw=0.8))
    ax.set_xscale("log")
    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(0, y_hi)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xticks([1, 2, 4, 8, 12, 24, 48, 96, 168])
    ax.set_xlabel("Hours since the user's previous U.S. login (log scale)")
    ax.set_ylabel("Distance from previous login (miles)")
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    ax.set_title(f"Distance vs. time between consecutive U.S. logins (pairs that moved {MIN_MOVE_MI}+ miles)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper right", fontsize=8, frameon=False)
    fig.tight_layout()
    CHARTS.mkdir(exist_ok=True)
    chart_path = CHARTS / "distance_vs_time_between_logins.png"
    fig.savefig(chart_path, dpi=150)
    plt.close(fig)
    lines += [
        f"![Distance vs. time between consecutive U.S. logins]({chart_path.relative_to(ROOT).as_posix()})",
        "",
        "Chart: each dot is one pair of consecutive logins that moved "
        f"{MIN_MOVE_MI}+ miles. Dots above the dashed driving line could not have been driven in "
        "the time available (flagged, red); dots above the dotted flight line would be physically "
        "impossible. The further up and left a dot sits, the less reasonable the pair. "
        f"The thin grey line near the bottom is the {MIN_MOVE_MI}-mile minimum.",
        "",
    ]

    if n_flag:
        by_user = (
            flagged.groupby(["UserName", "EmployeeName"], dropna=False)
            .agg(Pairs=("LogEntry", "size"),
                 Routes=("State", lambda s: ", ".join(sorted(
                     {f"{a} → {b}" for a, b in zip(flagged.loc[s.index, 'PrevState'], s)}))),
                 MinHours=("HoursBetween", "min"), MaxMPH=("ImpliedMPH", "max"),
                 MedMiles=("DistanceMiles", "median"))
            .reset_index().sort_values("Pairs", ascending=False)
        )
        lines += [
            "| UserName | EmployeeName | Flagged pairs | Routes | Median miles | Shortest gap (h) | Highest implied mph |",
            "|---|---|---:|---|---:|---:|---:|",
        ]
        for r in by_user.itertuples(index=False):
            lines.append(
                f"| {r.UserName} | {r.EmployeeName if pd.notna(r.EmployeeName) else '_(null)_'} | "
                f"{r.Pairs} | {r.Routes} | {r.MedMiles:,.0f} | {r.MinHours:.1f} | {r.MaxMPH:.0f} |"
            )
        lines.append("")
        # Context for each flagged user: how often do they switch states at all?
        for user in by_user["UserName"]:
            u = us[us["UserName"] == user]
            st = u["State"].to_numpy()
            switches = int((st[1:] != st[:-1]).sum())
            per_day = u.groupby("Date")["State"].nunique()
            lines.append(
                f"- **{user}:** logs in from {u['State'].nunique()} states "
                f"({', '.join(f'{s} {n:,}' for s, n in u['State'].value_counts().items())}); "
                f"switches state {switches} times between consecutive logins; "
                f"{int((per_day > 1).sum())} of {len(per_day)} active days have more than one state."
            )
        lines.append("")
    return lines


# --------------------------------------------------------------------------- #
# Part 7 -- recorded time vs. log order (LogEntry)
# --------------------------------------------------------------------------- #
def log_order_vs_timestamps(logins: pd.DataFrame) -> list[str]:
    """Does recorded time agree with LogEntry order?

    LogEntry auto-increments per attempt, so it reflects the order the system
    received attempts. A row is OUT OF ORDER if its recorded date+time is earlier
    than some row with a lower LogEntry (i.e. below the running max time).
    """
    log = logins.sort_values("LogEntry").reset_index(drop=True)
    log["Timestamp"] = pd.to_datetime(
        log["Date"].dt.strftime("%Y-%m-%d") + " " + log["LoginTime"], format="%Y-%m-%d %H:%M:%S"
    )
    backward = log["Timestamp"].diff().dt.total_seconds() < 0
    out_of_order = log["Timestamp"] < log["Timestamp"].cummax().shift()
    ooo = log[out_of_order]

    lines = [
        "## Part 7 — Recorded time vs. log order",
        "",
        "LogEntry goes up by 1 for each new attempt, so ID order is the order the system received "
        "attempts. Recorded date+time should therefore never go backwards in ID order.",
        "",
        f"- Places where time goes **backwards** from one LogEntry to the next: **{int(backward.sum()):,}**",
        f"- Rows stamped **earlier than an attempt with a lower LogEntry** (out of order): **{len(ooo):,}**",
    ]
    if ooo.empty:
        lines += ["", "Recorded time always agrees with log order.", ""]
        return lines

    by = ooo.groupby(["UserName", "Country"]).size().sort_values(ascending=False)
    lines.append("- Out-of-order rows by username / country: "
                 + "; ".join(f"`{u}` / {c}: {n:,}" for (u, c), n in by.items()))

    # The group responsible: every attempt from the same username+country on that day.
    top_user, top_country = by.index[0]
    day = ooo["Date"].mode().iloc[0]
    grp_mask = (log["UserName"] == top_user) & (log["Country"] == top_country) & (log["Date"] == day)
    grp = log[grp_mask]
    rest = log[~grp_mask]
    rest_back = int((rest["Timestamp"].diff().dt.total_seconds() < 0).sum())
    gaps = grp["Timestamp"].diff().dt.total_seconds().dropna()
    day_rows = log[log["Date"] == day]
    others_day = day_rows[~grp_mask[day_rows.index]]
    # Where the group sits in ID order, in terms of the other users' recorded times.
    implied = others_day.set_index("LogEntry")["Timestamp"].reindex(day_rows["LogEntry"]).ffill().bfill()
    grp_implied = implied.loc[grp["LogEntry"]]
    max_fail_streak = int(
        (grp["LoginSuccess"] == "Failure").astype(int)
        .groupby((grp["LoginSuccess"] != "Failure").cumsum()).sum().max()
    )

    lines += [
        f"- Excluding `{top_user}`'s {len(grp):,} attempts from {top_country} on {day:%Y-%m-%d}, "
        f"time goes backwards **{rest_back}** times in the rest of the log.",
        "",
        f"**`{top_user}` from {top_country}, {day:%Y-%m-%d}:**",
        "",
        f"- Attempts: {len(grp):,} ({(grp['LoginSuccess'] == 'Failure').sum():,} failed); "
        f"from {grp['IPAddress'].nunique()} IP addresses.",
        f"- Seconds between consecutive attempts: min {gaps.min():.0f}, median {gaps.median():.0f}, "
        f"max {gaps.max():.0f} — a fixed machine rate.",
        f"- Recorded time: {grp['Timestamp'].min():%H:%M:%S} to {grp['Timestamp'].max():%H:%M:%S} "
        f"({(grp['Timestamp'].max() - grp['Timestamp'].min()).total_seconds() / 3600:.1f} h).",
        f"- Position in log order: LogEntry {grp['LogEntry'].min():,} to {grp['LogEntry'].max():,}, "
        f"interleaved with other users' attempts recorded from {grp_implied.min():%H:%M:%S} to "
        f"{grp_implied.max():%H:%M:%S} "
        f"({(grp_implied.max() - grp_implied.min()).total_seconds() / 3600:.1f} h).",
        f"- Longest run of consecutive failures with no block: {max_fail_streak:,}.",
        "",
    ]

    # Chart: that day's attempts, LogEntry (x) vs recorded time (y).
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    hours = lambda s: s.dt.hour + s.dt.minute / 60 + s.dt.second / 3600
    ax.scatter(others_day["LogEntry"], hours(others_day["Timestamp"]), s=14, color="#3b6ea5",
               label=f"All other attempts ({len(others_day):,})", zorder=3)
    ax.scatter(grp["LogEntry"], hours(grp["Timestamp"]), s=2, color="#c0392b", alpha=0.5,
               label=f"{top_user} from {top_country} ({len(grp):,})", zorder=2)
    ax.set_xlabel(f"LogEntry (order the system received attempts) — {day:%Y-%m-%d}")
    ax.set_ylabel("Recorded login time (hour of day)")
    ax.set_yticks(range(0, 25, 3))
    ax.set_ylim(0, 24)
    ax.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    ax.set_title(f"Recorded time vs. log order on {day:%Y-%m-%d}: "
                 "time should rise left to right")
    ax.text(grp["LogEntry"].median(), hours(grp["Timestamp"]).max() + 0.6,
            f"{len(grp):,} attempts exactly {gaps.median():.0f} s apart, stamped "
            f"{grp['Timestamp'].min():%H:%M}–{grp['Timestamp'].max():%H:%M},\n"
            f"but spread through the log among logins stamped "
            f"{grp_implied.min():%H:%M}–{grp_implied.max():%H:%M}",
            ha="center", va="bottom", fontsize=8, color="#c0392b")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="lower right", fontsize=8, frameon=False, markerscale=2)
    fig.tight_layout()
    CHARTS.mkdir(exist_ok=True)
    chart_path = CHARTS / "log_order_vs_recorded_time.png"
    fig.savefig(chart_path, dpi=150)
    plt.close(fig)
    lines += [
        f"![Recorded time vs. log order]({chart_path.relative_to(ROOT).as_posix()})",
        "",
        "Chart: each dot is one attempt on that day. Normal attempts (blue) rise steadily — later "
        "LogEntry, later time. The red band stays at the same early-morning times across the whole "
        "day's LogEntry range, so its recorded times cannot be the times the system received them.",
        "",
    ]
    return lines


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    logins = load_logins()
    employees = load_employees()

    out = [
        "# FACTS",
        "",
        "**ACC 425 — chvercel**",
        "",
        "_Generated by `bot.py`. Do not hand-edit — rerun `python3 bot.py` to regenerate._",
        "",
        f"- Log covers {logins['Date'].min():%Y-%m-%d} to {logins['Date'].max():%Y-%m-%d}",
        f"- Reference date (\"today\"): {TODAY:%Y-%m-%d}",
        "",
    ]
    out += part2_basic_facts(logins, employees)
    out += employee_login_totals(logins, employees)
    out += username_failure_rates(logins, employees)
    out += post_termination_logins(logins, employees)
    out += inactive_accounts(logins, employees)
    out += non_employee_logins(logins, employees)
    out += missing_log_entries(logins)
    out += holiday_logins(logins)
    out += travel_distance_flags(logins, employees)
    out += log_order_vs_timestamps(logins)

    FACTS.write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {FACTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

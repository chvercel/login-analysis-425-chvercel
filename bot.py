"""Login Analysis audit bot -- ACC 425, chvercel.

Applies rule-based tests to the authentication log and regenerates FACTS.md
(plus any charts) every time it runs. Never reads or writes INTERPRETATION.md.

Run:  python3 bot.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write PNGs without needing a display
import matplotlib.pyplot as plt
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

    FACTS.write_text("\n".join(out), encoding="utf-8")
    print(f"Wrote {FACTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Log Off-the-Job hours for one week on the OneAdvanced "Timelog" page.

Setup:
    pip install playwright
    playwright install chromium

Usage:
    python log_otj_hours.py --url "https://myworkplace.oneadvanced.com/cloud-education/timelog" (logs this week)

    Additional arguments:
    --dry-run               : outputs edits in terminal
    --week-start <date>     : customise start date
    --weeks <n>             : runs for n consecutive weeks
    --exclude <date1> <date2>-<date3>...    : excludes all listed dates, or listed date ranges

Usage examples:
    log 1 week:     python log_otj_hours.py --url <url> --week-start 19/10/2026
    log 4 weeks:    python log_otj_hours.py --url <url> --week-start 19/10/2026 --weeks 4
    dry run:        python log_otj_hours.py --url <url> --week-start 19/10/2026 --weeks 4 --dry-run
    exclude dates:  python log_otj_hours.py --url <url> --weeks 4 --exclude 08/12/2026 24/12/2026-01/01/2027
 
The browser opens visibly. Log in (and navigate to the Timelog page) yourself,
then press Enter in the terminal. Your session is stored in ./otj_profile so
you shouldn't need to log in every time.
"""

import argparse
import datetime as dt
import re
import sys

from playwright.sync_api import Page, sync_playwright
from playwright.sync_api import TimeoutError as PWTimeout

# --------------------------------------------------------------------------
# Schedule
# --------------------------------------------------------------------------
MONDAY = [
    dict(start="09:30", hours=3, activity=r"trainer or assessor",
         impact="Fundamentals of programming"),
    dict(start="14:00", hours=3, activity=r"trainer or assessor",
         impact="QDD, Fundamentals of programming"),
]

WORK_IMPACT = "Very Impactful Work :O"
TUE_FRI = [
    dict(start="09:00", hours=4, activity=r"gaining technical experience",
         impact=WORK_IMPACT),
    dict(start="14:00", hours=4, activity=r"gaining technical experience",
         impact=WORK_IMPACT),
]


def build_entries(week_start: dt.date, weeks: int = 1):
    """Return [(date, entry_dict), ...] for Mon-Fri of `weeks` consecutive weeks."""
    entries = []
    for w in range(weeks):
        for offset in range(5):
            day = week_start + dt.timedelta(days=7 * w + offset)
            for e in (MONDAY if offset == 0 else TUE_FRI):
                entries.append((day, e))
    return entries


def parse_date(text: str) -> dt.date:
    return dt.datetime.strptime(text.strip(), "%d/%m/%Y").date()


def parse_exclusions(items) -> set:
    """
    Turn CLI values into a set of dates. Each value can be:
      - a single date:   25/12/2026
      - a range:         24/12/2026-01/01/2027   (inclusive)
      - comma-separated: 25/12/2026,28/12/2026
    """
    excluded = set()
    for item in items or []:
        for part in item.split(","):
            part = part.strip()
            if not part:
                continue
            try:
                if "-" in part:
                    first, last = (parse_date(x) for x in part.split("-"))
                    if last < first:
                        raise ValueError
                    day = first
                    while day <= last:
                        excluded.add(day)
                        day += dt.timedelta(days=1)
                else:
                    excluded.add(parse_date(part))
            except ValueError:
                sys.exit(f"Couldn't understand exclusion '{part}'. "
                         "Use dd/mm/yyyy or dd/mm/yyyy-dd/mm/yyyy.")
    return excluded


# --------------------------------------------------------------------------
# Page helpers
# --------------------------------------------------------------------------
def type_into(page: Page, locator, text: str):
    """Click, clear, type like a human, then Tab out so the widget commits."""
    locator.click()
    locator.press("Control+A")
    locator.press("Backspace")
    locator.press_sequentially(text, delay=40)
    locator.press("Tab")


def add_entry(page: Page, day: dt.date, e: dict):
    # Open the drawer (page-header button, not the one in the drawer footer)
    page.locator(".mds-page-header button[aria-label='Add Hours']").click()
    drawer = page.locator(".mds-drawer[role='complementary']")
    drawer.wait_for(state="visible")

    # Activity date (dd/mm/yyyy)
    date_str = day.strftime("%d/%m/%Y")
    date_input = drawer.locator("#activity-date")
    type_into(page, date_input, date_str)
    if date_input.input_value() != date_str:
        print(f"  ! date field shows '{date_input.input_value()}', expected '{date_str}'")

    # Time started (HH:MM)
    time_input = drawer.locator("#activity-start-time")
    type_into(page, time_input, e["start"])
    if time_input.input_value() != e["start"]:
        print(f"  ! time field shows '{time_input.input_value()}', expected '{e['start']}'")

    # Hours / minutes
    type_into(page, drawer.locator("#hours input"), str(e["hours"]))
    type_into(page, drawer.locator("#minutes input"), "0")

    # Activity type (PrimeVue select; options render in an overlay on <body>)
    drawer.locator(".mds-select .mds-select__label").click()
    page.get_by_role("option", name=re.compile(e["activity"], re.I)).first.click()

    # Impact
    drawer.locator("#impact").fill(e["impact"])

    # Submit (footer button inside the drawer)
    drawer.locator(".mds-drawer__footer button[aria-label='Add Hours']").click()

    # Drawer closes on success; if it stays open there's probably a validation error
    try:
        drawer.wait_for(state="hidden", timeout=10_000)
    except PWTimeout:
        page.screenshot(path="otj_error.png")
        raise RuntimeError(
            "Drawer did not close after submitting - check otj_error.png for validation errors."
        )
    page.wait_for_timeout(800)  # let the list refresh / toast settle


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    today = dt.date.today()
    default_monday = today - dt.timedelta(days=today.weekday())

    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="URL of the Timelog page (optional; you can navigate manually)")
    ap.add_argument("--week-start", help="Monday of the week, dd/mm/yyyy (default: this week)")
    ap.add_argument("--weeks", type=int, default=1,
                    help="Number of consecutive weeks to log, starting at --week-start (default: 1)")
    ap.add_argument("--exclude", nargs="+", metavar="DATE",
                    help="Dates to skip (e.g. holidays/sick days): dd/mm/yyyy, "
                         "ranges as dd/mm/yyyy-dd/mm/yyyy, or comma-separated")
    ap.add_argument("--dry-run", action="store_true", help="Print what would be logged and exit")
    ap.add_argument("--include-future", action="store_true",
                    help="Also log days that haven't happened yet (skipped by default)")
    args = ap.parse_args()

    week_start = (dt.datetime.strptime(args.week_start, "%d/%m/%Y").date()
                  if args.week_start else default_monday)
    if week_start.weekday() != 0:
        sys.exit(f"{week_start:%d/%m/%Y} is not a Monday.")

    if args.weeks < 1:
        sys.exit("--weeks must be at least 1.")
    entries = build_entries(week_start, args.weeks)

    excluded = parse_exclusions(args.exclude)
    skipped = sorted({d for d, _ in entries if d in excluded})
    entries = [(d, e) for d, e in entries if d not in excluded]
    if skipped:
        print("Excluding: " + ", ".join(f"{d:%a %d/%m/%Y}" for d in skipped) + "\n")

    if not args.include_future:
        entries = [(d, e) for d, e in entries if d <= today]

    print(f"Entries to log ({len(entries)}):")
    for d, e in entries:
        print(f"  {d:%a %d/%m/%Y}  {e['start']}  {e['hours']}h  "
              f"[{e['activity']}]  {e['impact']}")
    if args.dry_run or not entries:
        return

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir="./otj_profile", headless=False, viewport={"width": 1440, "height": 900}
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        if args.url:
            page.goto(args.url)

        input("\nLog in and open the Timelog page, then press Enter here to start... ")
        page.locator(".mds-page-header button[aria-label='Add Hours']").wait_for(timeout=30_000)

        for i, (d, e) in enumerate(entries, 1):
            print(f"[{i}/{len(entries)}] {d:%a %d/%m/%Y} {e['start']} ...", end=" ", flush=True)
            add_entry(page, d, e)
            print("done")

        print("\nAll entries submitted. Please check the Timelog list.")
        input("Press Enter to close the browser... ")
        ctx.close()


if __name__ == "__main__":
    main()

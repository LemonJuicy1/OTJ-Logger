# Off-the-Job Hours Logger

A Playwright script that fills in the **Add Off-the-Job Hours** form on the OneAdvanced Timelog page for you, one entry at a time.

It logs this pattern for each week:

| Day | Time | Hours | Activity type | Impact |
|---|---|---|---|---|
| Monday | 09:30 | 3 | Trainer or assessor led training | Fundamentals of programming |
| Monday | 14:00 | 3 | Trainer or assessor led training | QDD, Fundamentals of programming |
| Tue–Fri | 09:00 | 4 | Gaining technical experience by doing my job | <WORK IMPACT> |
| Tue–Fri | 14:00 | 4 | Gaining technical experience by doing my job | <WORK IMPACT> |

WORK_IMPACT variable can be edited in code editor :)
## Setup (one time)

You need Python 3.8 or newer. In a terminal:

```
pip install playwright
playwright install chromium
```

Put `log_otj_hours.py` in a folder and `cd` into it in the terminal.

## Usage

### 1. Preview edits (nothing is submitted)

```
python log_otj_hours.py --dry-run
```

### 2. Run it for real

```
python log_otj_hours.py --url "https://myworkplace.oneadvanced.com/cloud-education/timelog"
```

1. A browser window opens. Log in as normal and get to the **Timelog** page.
2. Go back to the terminal and press **Enter**.
3. The script fills in and submits each entry. Don't click in the browser while it works.
4. When it finishes, check the Timelog list, then press Enter to close the browser.

Your login is saved in an `otj_profile` folder next to the script, so later runs usually skip the login step.

## Options

| Option | What it does |
|---|---|
| `--url URL` | Timelog page address. Optional: you can navigate manually instead. |
| `--week-start dd/mm/yyyy` | The Monday to start from. Defaults to the current week's Monday. |
| `--weeks N` | Number of consecutive weeks to log (default 1). |
| `--exclude DATE ...` | Dates to skip, such as holidays or sick days. See below. |
| `--include-future` | Also log days that haven't happened yet (skipped by default). |
| `--dry-run` | Print what would be logged and exit. |

### Excluding dates

`--exclude` accepts any mix of the following, separated by spaces or commas:

- a single date: `25/12/2026`
- an inclusive range: `24/12/2026-01/01/2027`

```
# Skip one day
python log_otj_hours.py --exclude 08/12/2026

# Skip a day and a Christmas break, over 3 weeks
python log_otj_hours.py --week-start 14/12/2026 --weeks 3 --exclude 15/12/2026 24/12/2026-01/01/2027

# Always preview exclusions with --dry-run first
python log_otj_hours.py --week-start 14/12/2026 --weeks 3 --exclude 24/12/2026-01/01/2027 --dry-run
```

Excluded days are listed in the output (`Excluding: Thu 24/12/2026, ...`) and are left out of the entries to log. Only dates that fall inside the chosen weeks are reported.

## Things to know

- **No duplicate check.** The script doesn't look at existing entries. Running the same week twice creates duplicates, so compare `--dry-run` output with your Timelog first.
- **Future days are skipped** unless you pass `--include-future`. Off-the-job hours are often audited, so only log hours you've actually done.
- **Stopping:** press `Ctrl+C` in the terminal at any time. Entries already submitted stay on the Timelog.

## Troubleshooting

- **Drawer doesn't close after submitting:** the script stops and saves `otj_error.png` in the same folder. This is usually a validation error on the form.
- **A date or time field shows a different value than expected:** the script prints a warning. The datepicker widgets can behave differently from plain inputs, so note what the field shows.
- **Activity type not found:** the script matches the dropdown options by text ("trainer or assessor", "gaining technical experience"). If the site renames them, update the `activity` patterns in `MONDAY` / `TUE_FRI` at the top of the script.

## Changing the schedule

The weekly pattern is defined at the top of `log_otj_hours.py` in the `MONDAY` and `TUE_FRI` lists. Each entry has a start time, number of hours, an activity-type pattern and the impact text. Edit these to change what gets logged.
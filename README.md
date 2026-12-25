# Life Plan Portfolio Matcher

A small web app that helps a made-up client see which mix of funds could suit them. The client describes a plan, sees whether it holds, compares a few pairs of portfolios, and gets one mix with the reasons for it and two short reports. The page is in English, with a button for Traditional Chinese.

**This is a demo, not investment advice.** Use invented numbers only.

<p><img src="docs/plan.png" width="200" alt="The plan as blocks"> <img src="docs/fits.png" width="200" alt="Does the plan hold"> <img src="docs/compare.png" width="200" alt="Two portfolios side by side"> <img src="docs/result.png" width="200" alt="The result"></p>

The pictures show a made-up client.

## What the client sees

Nine pages in three stages, after a start page.

| Stage | Pages |
|---|---|
| **Your plan** | 1 to 4: age and money, income and spending, retirement, big events. 5: the plan as blocks, which can be dragged and changed. This page also says whether the plan holds. |
| **Your taste** | 6: 2,000 ways the money could go. 7: a few comparisons between two portfolios. 8: a map of the portfolios closest to the client's taste, where they pick one. |
| **Your portfolio** | 9: the conclusion, with a report for the client and one for an adviser. |

On the compare page, "Try a what-if" makes any block of the plan up to 30% larger or smaller, or moves the retirement age. Both portfolios are shown again with that change. The plan itself stays as it was.

## How it works

1. **Facts.** Money to invest, income, spending, and one-time or monthly plans, by age.
2. **Safety.** Each of 3,003 mixes of six assets (2,541 are allowed) is run through 2,000 possible futures. The page counts in how many of 100 futures every payment can be made.
   - 90 or more: green. Only mixes that reach 90 are left to choose from.
   - 70 to 89: yellow. The client may go on, with the mixes closest to the best chance.
   - under 70: red. The page shows the smallest single changes that would be enough, and does not go on to a portfolio.

   The lines at 90 and 70 are our own choice, not a standard.
3. **Taste.** At least three comparisons, at most eight, teach the program two things only: how much swings bother the client (`a`) and how much yield matters (`c`). Beliefs are updated with Bayes' rule, and the next pair is the one with the highest value of information. An answer given with a what-if on is scored with the numbers the client saw.
4. **Choice.** The mixes that are safe enough are ranked by
   `growth - a * swings + c * yield + 1/3 * result with bad luck`

The 2,000 futures are built from 12-month blocks of real monthly history. Long-run averages are moved to the 2026 FP Canada / Institute of Financial Planning guideline, before fees. "Bad luck" means that 10 of 100 futures are worse.

## Where AI is used

Only on the compare page, and it is optional. The program works out the differences between the two portfolios, and a language model puts a few of them into plain words. It does not choose a portfolio, does not choose the next question and does not work out any number. A sentence with a number that was not in what it was given is thrown away. Without a key the rest of the app works the same.

What the model gets is sent to the company that runs it, so do not type real details.

## Run it

You need Python 3.11 or newer and a C compiler called `cc`.

```bash
pip install -r requirements.txt
```

The raw data files are not in this repository, because their owners hold the rights. Download them first, see [data/README.md](data/README.md). Then work out the table that does not depend on the client (under a minute):

```bash
python3 make_own.py
```

```bash
python3 web.py
```

Open http://127.0.0.1:8766/. Set `PORT` to use another port.

For the language model, set `GEMINI_API_KEY` in your environment. `IGM_AI=off` turns it off.

## Files

| File | What it does |
|---|---|
| `web.py`, `gate.py`, `page.html` | local server and the page |
| `engine.py`, `fast.py`, `fast.c`, `years.c` | futures, safety check, score, learning |
| `market.py`, `raw.py` | turns the raw data into six monthly series |
| `session.py`, `learn.py`, `probe.py`, `blocks.py`, `choices.py` | one client's run, from plan to answer |
| `whatif.py` | the compare page with a changed case |
| `say.py`, `words.py`, `cards.py`, `spans.py`, `ending.py`, `film.py`, `record.py`, `carry.py`, `report.py`, `you.py` | words and numbers for each screen and both reports |
| `ai.py`, `yours.py`, `askai.py`, `facts.py` | the optional language model, what it is told, and the check of what it says |
| `lang.py`, `lang.txt` | Chinese to English, one line for each sentence |

## Data

Kenneth R. French Data Library and Bank of Canada. Links, assumptions and our own choices are in [SOURCES.md](SOURCES.md) (Traditional Chinese).

## Limits

- The covered call and low-volatility series are built from formulas and factor data. They are not the history of real funds.
- Futures only recombine what happened in the past. Tax, account types and debt other than a mortgage are not modelled.
- Added income, such as an inheritance, is counted as certain. The report for the adviser says so.
- Pension income is an assumption unless the client changes it.
- The size of the taste weights and the 1/3 for bad luck were tuned on made-up clients, not on real people.

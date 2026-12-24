# Life Plan Portfolio Matcher

A small web app that helps a made-up client see which mix of funds could suit them. The client answers up to six questions with sliders, checks the plan as blocks on one picture, sees whether the plan holds and which portfolios fit, compares a few pairs, and gets one mix with the reasons for it and two short reports. The page is in English, with a button for Traditional Chinese.

**This is a demo, not investment advice.** Use invented numbers only.

<p><img src="docs/plan.png" width="200" alt="The plan as blocks"> <img src="docs/fits.png" width="200" alt="Does the plan hold"> <img src="docs/compare.png" width="200" alt="Two portfolios side by side"> <img src="docs/result.png" width="200" alt="The result"></p>

Beta. The pictures show a made-up client.

## How it works

1. **Facts.** Money to invest, income (now and in the last year before retiring, a straight line between), spending and big one-time or monthly plans, by age.
2. **Safety.** Each of 3,003 mixes of six assets (2,541 are allowed) is run through 2,000 possible futures. A mix stays only if the payments that must be made can be made in at least 90 of 100 futures. The page then says one of three things: cash is enough, investing is needed, or no portfolio is enough yet. In the last case it works out the smallest single changes that would be enough.
3. **Taste.** A few comparisons between two portfolios teach the program two things only: how much swings bother the client (`a`) and how much yield matters (`c`). Beliefs are updated with Bayes' rule, and the next pair is the one with the highest value of information.
4. **Choice.** Among the safe mixes, the one with the highest score is shown:
   `growth - a * swings + c * yield + 1/3 * result with bad luck`

The 2,000 futures are built from 12-month blocks of real monthly history. Long-run averages are moved to the 2026 FP Canada / Institute of Financial Planning guideline, before fees.

On the last page the client can ask "what if", such as buying the home two years later. The same mix is run through the same 2,000 futures with the changed plan, and the page shows before and after. The real plan stays as it was.

A language model is optional. It only turns what the client types into changes of the plan, and puts finished numbers into words. It gets one short sheet of facts, answers questions about them, and says so when something was never asked. It never picks a portfolio and never works out a number. What it gets is sent to the company that runs it, so do not type real details.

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

For the language model, set `GEMINI_API_KEY` in your environment. Without it the rest of the app still works. `IGM_AI=off` turns it off.

## Files

| File | What it does |
|---|---|
| `web.py`, `gate.py`, `page.html` | local server and the page |
| `engine.py`, `fast.py`, `fast.c`, `years.c` | futures, safety check, score, learning |
| `market.py`, `raw.py` | turns the raw data into six monthly series |
| `session.py`, `learn.py`, `probe.py`, `blocks.py` | one client's run, from plan to answer |
| `say.py`, `words.py`, `cards.py`, `spans.py`, `ending.py`, `film.py`, `record.py`, `plan.py`, `carry.py`, `report.py`, `you.py` | words and numbers for each screen |
| `ai.py`, `chat.py`, `askai.py`, `facts.py` | the optional language model, what it is told, and the "what if" questions |
| `lang.py`, `lang.txt` | Chinese to English, one line for each sentence |

## Data

Kenneth R. French Data Library and Bank of Canada. Links, assumptions and our own choices are in [SOURCES.md](SOURCES.md) (Traditional Chinese).

## Limits

- The covered call and low-volatility series are built from formulas and factor data. They are not the history of real funds.
- Futures only recombine what happened in the past. Tax, account types and debt are not modelled.
- Pension income after retirement is an assumption unless the client changes it.
- The size of the taste weights and the 1/3 for bad luck were tuned on made-up clients, not on real people.

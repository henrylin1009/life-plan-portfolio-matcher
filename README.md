# Life Plan Portfolio Matcher

**Try it: https://portfolio-demo-4ixxbimmrq-ue.a.run.app** (demo with invented numbers, English and 繁體中文; the first visit may take a few seconds to wake up)

A small web app for the first meeting between an adviser and a client. The client puts a life plan on one page, sees whether the money lasts, picks between a few pairs of portfolios, and leaves with one mix and two short reports: one for them, one for the adviser.

**This is a demo, not investment advice.** Use invented numbers only.

<p><img src="docs/plan.png" width="200" alt="The plan as blocks"> <img src="docs/compare.png" width="200" alt="Two portfolios side by side"> <img src="docs/taste.png" width="200" alt="What the choices say"> <img src="docs/result.png" width="200" alt="The result"> <img src="docs/report.png" width="200" alt="The report for the adviser"></p>

The pictures show a made-up client.

## The problem it is about

An adviser has to know what a client needs, what they can carry and what they prefer. A questionnaire with "how much risk do you like, 1 to 5?" says little about any of them. Here:

- **Need** comes from the plan: in how many of 100 futures can every payment be made?
- **What they can carry** is shown in their own money: "with bad luck, $60,000 falls to $47,200 at the lowest within 3 years".
- **What they prefer** is learned from choices between two real portfolios, not from a score they give themselves.

The adviser gets a page that can be read in 30 seconds: who this client is, what to ask first, and what would hurt the plan most. Everything can be checked further down.

## Decisions that shaped it

1. **The model decides, the language model explains.** Every number and the portfolio come from the simulation. The language model never chooses a portfolio and never works out a number.
2. **Every sentence of the AI must name its evidence.** For the reports the program first writes a list of clues (the plan, each choice, what was tried, what was asked). The AI writes from that list and names the clues behind each sentence. A sentence with a number that its clues do not hold is written again, and then left out.
3. **No mixing.** If the AI can not be reached or its key sentences do not hold, the whole report changes to a version without AI and says so. A reader always knows which one they have.
4. **Need before taste.** Mixes that do not hold the plan well enough are removed before the client is asked what they like.
5. **Two tastes only.** The comparisons learn how much swings bother the client and how much yield matters. More would need more questions than a person wants to answer.

## What the client sees

Eight pages in three stages, after a start page. Everything is told with one idea: a hundred of you walk through the same plan, and only the luck of the investments differs.

| Stage | Pages |
|---|---|
| **Plan** | 1: which of five situations is most like you, one tap. 2: the plan that comes with it, as a list to tick and a picture; every amount can be changed in place. 3: does the money last? First one of you walks the plan, then one with bad luck, then a hundred. |
| **Taste** | 4: a few comparisons between two portfolios: all the money and the investments alone, at three to five moments of the client's own plan, with a red line for what the plan needs. 5: what the choices say: the two tastes, what the client would give up for a smaller fall, and where that leads among all the mixes that are enough. 6: a map of the portfolios closest to the client's taste, where they pick one. |
| **Portfolio** | 7 and 8: the conclusion, and a report for the client and one for an adviser. |

A chat stands beside the plan, the comparisons, the map and the conclusion. "What if I retire at 60?" or "what can I do about it?" is turned into changes of the plan. The model works them out. On the plan page the change is made at once, with a button to undo it; on every other page the chat only shows what would happen and the plan stays as it is.

How fast prices rise can be set on the plan page. A button beside the language shows every amount in Taiwan, Canadian or US dollars, on every page. It uses one rough, fixed exchange rate of December 2026 and rounds what it converts, so the plan and the results stay the same. The language button changes only the words. Investments are always worked out with data in US dollars, and exchange rate moves are not modelled; the page and the reports say so.

## How it works

1. **Facts.** Money to invest, income, spending, and one-time or monthly plans, by age.
2. **Safety.** Each of 3,003 mixes of six assets (2,211 are allowed) is run through 2,000 possible futures. The page counts in how many of 100 futures every payment can be made.
   - 90 or more: green. Only mixes that reach 90 are left to choose from.
   - 70 to 89: yellow. The client may go on, with the mixes closest to the best chance.
   - under 70: red. The page shows the smallest single changes that would be enough, and does not go on to a portfolio.

   The lines at 90 and 70 are our own choice, not a standard.
3. **Taste.** At least three comparisons, at most eight, teach the program how much swings bother the client (`a`) and how much yield matters (`c`). Beliefs are updated with Bayes' rule, and the next pair is the one with the highest value of information.
4. **Choice.** The mixes that are safe enough are ranked by
   `growth - a * swings + c * yield + 1/3 * result with bad luck`

A what-if in the chat only needs the best count, so it does not run all 3,003 mixes. It runs a coarse grid of about 250, then the neighbours of the best three until nothing gets better. On 150 random plans it gave the same count as the full table every time, in about an eighth of the time. Changing the plan for real shows this quick count first, then runs everything in the background.

The 2,000 futures are built from 12-month blocks of real monthly history. Long-run averages are moved to one international set of assumptions, based on the J.P. Morgan Asset Management 2026 long-term assumptions, before fees: 7.0% for every stock market, 4.3% for bonds and 3.1% for cash. "Bad luck" means that 10 of 100 futures are worse.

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

For the language model, set `GEMINI_API_KEY` in your environment. `IGM_AI=off` turns it off, and everything except the chat still works. The same server also has a link without AI: open the page with `?ai=off` at the end of the address. Then there is no chat, fixed sentences fill the same boxes, and `ai.py` refuses every question from that page. What the language model gets is sent to the company that runs it, so do not type real details.

## Tests

```bash
for t in letter ai yours income web model; do python3 test_$t.py; done
```

After the steps above. `test_model.py` checks the fast engine against sums done by hand, month by month, and takes ten minutes or more. The others take a few seconds to a minute. No test needs a key.

## Files

| File | What it does |
|---|---|
| `web.py`, `gate.py`, `page.html` | local server and the page |
| `engine.py`, `fast.py`, `fast.c`, `years.c` | futures, safety check, score, learning |
| `market.py`, `raw.py` | turns the raw data into six monthly series |
| `session.py`, `learn.py`, `probe.py`, `blocks.py`, `choices.py` | one client's run, from plan to answer |
| `whatif.py` | the compare page with a changed case |
| `say.py`, `words.py`, `cards.py`, `spans.py`, `ending.py`, `record.py`, `carry.py`, `report.py`, `you.py` | words and numbers for each screen and both reports |
| `tell.py` | the fixed sentences of the last page and both reports: for the link without AI, and when the AI can not be reached |
| `ai.py`, `chat.py`, `letter.py`, `yours.py`, `askai.py`, `facts.py` | the language model: the chat, the reports, what it is told, and the check of what it says |
| `lang.py`, `lang.txt` | Chinese to English, one line for each sentence, and the amounts of the Chinese page |
| `test_*.py` | the tests |

## Data

Six assets for the whole world: US stocks, other developed stocks, global bonds, cash, high-dividend stocks and emerging stocks (20% at most). Kenneth R. French Data Library and US Treasury yields from the Federal Reserve, 1990 to 2025. Links, assumptions and our own choices are in [SOURCES.md](SOURCES.md) (Traditional Chinese).

## Limits

- The check of the AI's sentences covers numbers and evidence, not every shade of meaning. The adviser confirms.
- The series are market indexes and factor data, not the history of real funds. US Treasuries stand in for global bonds.
- Everyone sees results in US dollar terms: someone who spends Taiwan or Canadian dollars would also feel the exchange rate.
- Futures only recombine what happened in the past. Tax, account types and debt other than a mortgage are not modelled.
- Added income, such as an inheritance, is counted as certain. The report for the adviser says so.
- Pension income is an assumption unless the client changes it.
- The size of the taste weights and the 1/3 for bad luck were tuned on made-up clients, not on real people.

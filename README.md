# Life Plan Portfolio Matcher

**Try it: https://portfolio-demo-4ixxbimmrq-ue.a.run.app** (demo with invented numbers, English and 繁體中文; the first visit may take a few seconds to wake up)

A small web app for the first meeting between an adviser and a client. The client puts a life together from blocks, sees in a short film whether the money lasts, picks between a few pairs of portfolios, and leaves with one mix and two short reports: one for them, one for the adviser.

**This is a demo, not investment advice.** Use invented numbers only.

<p><img src="docs/plan.png" width="200" alt="The plan on one page"> <img src="docs/lives.png" width="200" alt="A hundred lives and eleven portfolios"> <img src="docs/compare.png" width="200" alt="Two portfolios side by side"> <img src="docs/result.png" width="200" alt="The result"> <img src="docs/report.png" width="200" alt="The report for the adviser"></p>

The pictures show a made-up client.

## The problem it is about

An adviser has to know what a client needs, what they can carry and what they prefer. A questionnaire with "how much risk do you like, 1 to 5?" says little about any of them. Here:

- **Need** comes from the plan: a home or a child may come or not, sooner or later. In how many of 100 such lives does the money last?
- **What they can carry** is shown in their own money: "with bad luck, $60,000 falls to $47,200 at the lowest within 3 years".
- **What they prefer** is learned from choices between two real portfolios, not from a score they give themselves.

The adviser gets a page that can be read in 30 seconds: who this client is, what to ask first, and what would hurt the plan most. Everything can be checked further down.

## Decisions that shaped it

1. **The model decides, the language model explains.** Every number and the portfolio come from the simulation. The language model never chooses a portfolio and never works out a number.
2. **Every sentence of the AI must name its evidence.** For the reports the program first writes a list of clues (the plan, each choice, what was tried, what was asked). The AI writes from that list and names the clues behind each sentence. A sentence with a number that its clues do not hold is written again, and then left out.
3. **No mixing.** If the AI can not be reached or its key sentences do not hold, the whole report changes to a version without AI and says so. A reader always knows which one they have.
4. **Taste is asked across all mixes.** A tight plan does not shorten the list. The film shows first how much the choice of a portfolio can do and how much it can not, and the last page says what matters most in the plan.
5. **Two tastes only.** The comparisons learn how much swings bother the client and how much yield matters. More would need more questions than a person wants to answer.

## What the client sees

Six pages after a home page with a small moving picture. One line of thought: lives differ, markets differ, and the one thing the client can choose is the portfolio.

| Stage | Pages |
|---|---|
| **Plan** | 1: age and money to invest. 2: what will be in your life? Blocks are dragged into a box, "for sure" or "maybe". 3: the plan as bars over the years, filled in already; amounts and ages are changed with sliders, as ranges where they are not certain. 4: a film of about 18 seconds in three parts: other lives, other markets, other portfolios. It ends with eleven bars, one for each portfolio from bonds to stocks: in how many of 100 lives is it enough? |
| **Taste** | 5: five to eight comparisons between two portfolios. Each shows one kind of picture: the first three years, the money at the end, or what is paid out every year. |
| **Portfolio** | 6: the mix, why it fits, what matters most in the plan, how it compares with the other mixes, and the money over the years. From here: a report for the client and one for an adviser, a chat, and the way back to the plan. |

Money is drawn in one way on every page: a band where 80 of 100 cases lie, a line for the typical one, and a black dot for bad luck. Green means there is money, orange means it is short.

The chat is only on the last page. "What if I retire two years later?" is turned into a change of the plan, the model works out all the lives again, and the chat shows before and after. The plan itself stays as it is.

How fast prices rise can be set on the plan page. A button beside the language shows every amount in Taiwan, Canadian or US dollars, on every page. It uses one rough, fixed exchange rate of December 2026 and rounds what it converts, so the plan and the results stay the same. The language button changes only the words. Investments are always worked out with data in US dollars, and exchange rate moves are not modelled; the page and the reports say so.

## How it works

1. **Facts.** Money to invest, income, spending, and one-time or monthly plans, by age.
2. **A hundred lives.** The page draws 100 lives of the client's own plan: what is not certain happens or not, and ages move within the ranges given. Each life is run through 500 possible futures with a portfolio. A life counts as enough when the money lasts to the end in at least 90 of 100 markets. The same count is used in the film, on the last page, in both reports and in the chat (`lives.py`).
   - 80 lives or more: "mostly enough".
   - under 10 with every portfolio: the film says so and offers to change the plan first. Nobody is blocked.

   The lines at 90, 80 and 10 are our own choice, not a standard.
3. **Taste.** Five to eight comparisons teach the program how much swings bother the client (`a`) and how much yield matters (`c`). Beliefs are updated with Bayes' rule, and the next pair is the one with the highest value of information.
4. **Choice.** All 2,211 allowed mixes (of 3,003 mixes of six assets) are run through 2,000 futures of the plan and ranked by
   `growth - a * swings + c * yield + 1/3 * result with bad luck`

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
| `lives.py` | the hundred lives of a plan: how often a portfolio is enough, what matters most, and the what-ifs of the chat |
| `engine.py`, `fast.py`, `fast.c`, `years.c` | futures, score, learning |
| `market.py`, `raw.py` | turns the raw data into six monthly series |
| `session.py`, `learn.py`, `probe.py`, `blocks.py`, `choices.py` | one client's run, from plan to answer |
| `whatif.py` | quick counts for a changed plan |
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
- The ranges of a "maybe" block are drawn evenly: a home that may happen happens in about half of the lives. The real chance is not asked.
- Pension income is an assumption unless the client changes it.
- The size of the taste weights and the 1/3 for bad luck were tuned on made-up clients, not on real people.

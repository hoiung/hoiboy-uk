---
title: "We Built 23 MT5 Trading Bots. Here's Where We're At."
date: 2026-12-16T00:20:00+00:00
draft: false
slug: mt5-trading-bots-catch-up
categories: [trading]
tags: [trading, mt5, mql5, metatrader, expert-advisors, backtesting, forward-testing, claude-code]
description: "A catch-up on building MetaTrader 5 bots with AI: our own simulator, a rough start on real money, and a high win rate that was lying to us."
---

<!-- iamhoi -->

It's been a while since my last blog. Sorry about that! We've been so busy building that the writing kept getting pushed back. So this one is a catch-up.

What's been eating all the time? Automated trading bots in MetaTrader 5.

When I say "we", I mean me and Claude Code, running through my [SST3-AI-Harness](https://github.com/hoiung/sst3-ai-harness). Plus a trader friend, because his rule is where all of this started.

Usual disclaimer: I'm an expert in my own ways, but none of this is trading advice. Backtest results are historical, not predictive of future performance. Right, let's go.

## MT5, MQL5 and EAs in Plain English

MT5 (MetaTrader 5) is a trading platform brokers offer for forex, stock indices and more. MQL5 is the programming language that runs inside it. And an EA (Expert Advisor) is a bot written in MQL5. It sits on a chart inside MetaTrader, watches the price, and places the trades by itself. I didn't realise how powerful a system this is until I started playing around with it (a lot), and now I love it!

## Where It Started

It started with my trader friend's manual trend-plus-trigger rule, built on three EMAs (exponential moving averages, lines that smooth out the price). He traded it by hand. We automated it into an MT5 EA, every setting an input so it can be tuned without touching the code. First market was the S&P 500 on a 15-minute chart, on a spread-bet demo account (spread betting is where you bet an amount per point the price moves, and demo means fake money).

MT5's desktop app is a Windows program. The official Mac and Linux versions run that same program through Wine (a layer that lets Windows programs run there), and the Android and iPhone apps can trade but can't run bots. We run the whole build, compile and backtest loop headless from Linux (WSL, the Linux that runs inside Windows) on the same Windows machine. MetaEditor compiles the EA, the Strategy Tester runs from a config file, and we read its HTML report. A backtest is replaying the bot over old prices to see how it would have done. A Python version of the rule cross-checks the EA's maths.

First gotcha? The deal profits read 0.00 in the tester. The tester's account currency was set to USD. Switched it to GBP, and there were the profits. Lol.

## From 1 Bot to 23

That one bot turned into 23 EAs. Yes, 23. Roughly in order:

- My friend's EMA rule, plus variants: a Stochastic entry gate, a Stochastic cross exit, and an EMA-close exit (Stochastic is another price indicator).
- A key-level breakout we read off a TradingView trader's screenshots. Then an opening-range breakout from that trader's own slide deck, which corrected our first reading. The levels were targets, not entries. Oops.
- Four daily rules that were already published (RSI(2) pullback, internal bar strength, a "noise area" breakout and dual thrust), built as a portfolio.
- Alert bots for trading by hand: arrows on the chart, Telegram alerts, click-to-order buttons, and a confirm box that asks "have you checked the higher timeframe?" before the order goes in.
- Then fully automated strategies on the Nasdaq 100 (NAS100) 30-minute chart. An EMA-slope rule with a liquidity-sweep entry (price pokes past an obvious level to grab everyone's stops, then turns back, which I touched on in [my baby steps post](/blogs/my-baby-steps-to-becoming-a-professional-trader/)) and a coil breakout (price squeezes tight, then breaks out). It has a trailing stop sized from the daily range (a stop that follows the price as it moves your way) and a profit lock (once a trade is well in profit, the stop moves up to lock some of it in). Then a multi-position version, a breakout version with extra legs, and versions that size the trade from the account balance.

And one strategy we explored and binned within a day, because it underperformed.

Somewhere along the way I said "We're going to simplify things". I also said "our S15 or S16 exits are quite solid, but our entries are currently quite poor" (S stands for strategy, so S15 is strategy 15; a version ending in "m" runs multiple positions, and one ending in "lot" sizes the trade from the account balance). Most of the lessons below came out of all that exploring.

The charts came a long way too. Same market, same day. On top, one of our early bots on a demo account. Below, strategy 15, with its trades from a backtest:

{{< zoom-image src="mt5-then-and-now-5nov.webp" alt="Two MT5 charts of the Nasdaq 100 on 5 November 2026. Top: an early bot's plain chart with one short entry and its exit marked. Bottom: strategy 15's chart with coloured EMA lines, arrows and dots, and its short entered well before the drop" title="Then and now, 5 November 2026. Top: one of our early bots (dual thrust) on a demo account. Bottom: strategy 15 in its live chart look, its trades from an MT5 backtest on real ticks. It was in the short about 11 hours earlier." >}}

## Picking the Best Settings Didn't Work

First instinct: run lots of settings, pick the one with the best total profit.

In the window we tuned it on, it had a profit factor of 1.86 (total wins divided by total losses, so anything above 1 makes money). Then we checked it on a window it had never seen... 1.21.

Same bot, same settings, new data. That's overfitting, the same problem I [ran tests for on my stock system](/blogs/overfitting-tests-for-my-trading-system/). In my words to Claude: "careful of... settings that doesn't adapt well to changing conditions".

## So We Built Our Own Simulator

MT5's tester takes about 4 minutes for ONE six-month pass. Thousands of settings like that? You'd be waiting forever.

So we built our own simulator in Python, with numba (a tool that makes Python run much faster), fed with MT5's own 1-minute bars. It ran 24,301 settings in 128 seconds on 16 workers. Versus 4 minutes for one!

A fast simulator is useless if it's wrong though. So it gets validated against MT5 before we trust it (the trade counts have to match MT5's, give or take one), and every winner it finds still has to be confirmed in MT5. The simulator finds the candidates. MT5 has the final word.

I also wanted the exploring kept lean: "I dont want a bunch of tests and mutations done on this" (mutation tests deliberately break code to prove the tests catch it). The first 10 or so strategies had lots of tests and mutation runs, and it really slowed the experimenting down. That was the lesson: I had to tweak my SST3-solo harness and build skills (saved playbooks Claude follows for one kind of job) so it doesn't always run the full workflow.

## Lessons From the Simulator

Pick a plateau, not a peak. A setting gets chosen by how well its neighbouring settings do too. If one setting shines and its neighbours don't, that's a warning sign. The single best row once sat where only 3% of settings passed.

Don't pick a portfolio with hindsight. Choosing a set of bots by optimising on past months did worse on the months after than a fixed, broad set. The deepest fall was 2-3x worse, and the worst month 2-4x worse.

Drawdowns don't add up. A drawdown is the fall from a high point before you recover. Adding up each month's dips overstated the real worst fall about fifteen-fold.

Know how real your data is. The 1-minute bars come from the broker through MT5 itself, 2.8 million of them back to January 2019, not from yfinance (a free Python data library). But real ticks (every actual price change the broker recorded) only cover the latest year on our test copy. For anything older, MT5 makes the ticks up from the 1-minute bars. So a test from mid-2023 to now is only 27% real ticks, and every result gets labelled with its real-tick share.

And one judging rule for everything, in this order:

1. Fewest losing months.
2. Then the worst month.
3. Then the deepest fall.
4. Net profit last.

Yes, profit LAST.

## Building a Portfolio That Covers Itself

No single bot we tested got through without losing months. So the plan became, in my words: "what we need is to balance strategies and have them running as a portfolio. we need to have strategies that wins very well in the losing months of the strategies we have running."

So a bot now has to earn its place. It has to be in profit, and then either earn well or make money in the months the others lose. A weak earner that covers those months stays in.

Cutting one is trickier than it looks. We dropped one that barely made anything, and our losing months went from 16 to 14 (over 69 months). Sounds great. But the losing quarters went from 2 to 5!

Sizing caught me out too. My idea was "if we stick with trading 1 lot on each strategy, it helps manage our risk amongst multiple strategies". We measured it. With 12 bots on 1 lot each, the deepest fall came out bigger than the account we were sizing for, and so did the margin (the deposit the broker holds while trades are open) at the busiest moment. So now each bot's size comes from its own worst fall. The further it falls, the smaller its trade, so each one carries about the same risk.

And bots that share a rule don't spread anything. Strategy 16 took all 440 of strategy 15's trades, because one of its legs is strategy 15's rule. Run both, and those trades are doubled up rather than spread. (That one comes back to bite us below.)

## Displaying the Knobs (Experimental)

One thing with MT5 is that the way it displays the different knobs (the settings you can tune) isn't the greatest, in 2D or 3D... So we tried building our own HTML page for it, but it was slow as hell, so we had to switch to pre-rendered lines, which sped it up. It was useful, as it helped me understand the nuances of how changing certain knob settings greatly impacts performance.

{{< zoom-image src="knob-chart.webp" alt="A chart of thousands of faint lines, one per combination of knob settings, with the shipped defaults drawn as a white dashed line ending below break-even" title="Each faint line is one combination of knob settings from the tester, numbers hidden. The white dashed line is the shipped defaults, ending below break-even." >}}

Do I use them now? No, not really. But they were part of the base that helped me learn, understand and even build our harness, and how we should measure performance to find the best yield of consistent results.

## Where the Profit Actually Comes From

In the simulator, 35 of 671 trades made almost all of the net. Those were the trades that ran 1,000+ points (a point is one unit of the index price). Meanwhile 358 trades, more than half, never even got 200 points our way.

Here's what a runner looks like, two of them from strategy 15's MT5 backtest:

{{< zoom-image src="mt5-s15-5nov.webp" alt="MT5 chart of the Nasdaq 100 with strategy 15's short entry early on 5 November 2026 and its exit after a sharp drop later that day" title="Strategy 15's short on 5 November 2026: in early, out after the drop, about 1,100 points. Trades from an MT5 backtest on real ticks, drawn on MT5's chart." >}}

{{< zoom-image src="mt5-s15-19nov.webp" alt="MT5 chart of the Nasdaq 100 with strategy 15's short entry on 19 November 2026 and its exit on 23 November after a long slide" title="Strategy 15's short from 19 to 23 November 2026, held over the weekend, about 1,230 points. Same backtest." >}}

A handful of big runners pay for everything. Hold that thought.

## Going Live

Next came forward testing (running the bot on live prices as they happen). Several lab mini PCs each run copies of MT5 on demo accounts. Then three small real-money accounts went live, one per strategy variant.

And then my luck. Two things I said at the time:

"how can my luck be that bad that as soon as we run it, we rarely had any decent size wins?"

And: "my cash account is beaten to death in less than 15 days!!!"

In the first fortnight live, every one of the main strategy's 5 signals lost on its trailing stop. It was an unusually wide-range spell: the 14-day range was in the top 5-11% of the last two years, so each stop was about twice its usual size. That run of 5 losses was the strategy's deepest losing streak in its whole backtest, back to March 2020.

So, bug or bad luck? We checked. The simulator reproduced all 5 trades.

Not a bug. A bad spell.

Made worse by one thing though. One account ran two positions on each signal, and all three accounts were taking the same signals. Or as I put it: "you're doubling my risks many times entering twice".

## Everything We Threw at It

Then came the ideas, most of them mine. On giving back profit: "when we gain 1000+ points, I noticed we give back so much gains at times". On hedging: "I thought there would be time it would go the opposite trade when it whip lashes or liquidity sweep, and we would be entering both side of the trades to hedge". And one I asked us to test: "when volatility is wide, it waits longer to observe before entry and waits for fake breakouts / liquidity sweeps before it actually heads the direction of large movements?"

Each one got judged on the same rule:

- Gradual gain protection (locking in more profit as a trade grows): 139 settings, none better.
- Stop-and-reverse, taking the other side near the stop: 60 settings, none better.
- Exiting early when an entry breaks down: 49 settings, none better.
- Skipping the first hour after the US open: mixed.
- Waiting on wide-range days for a fake breakout: 180 settings, none better. Wide days are where the big winners are. 13% of entries made about a third of the points.

Then a few from two online guides. A drawdown circuit breaker (stop trading after a big enough fall): 16 settings, none better. Volume confirmation: 5, none better. Volatility-based sizing: worse. And a mean-reversion strategy (betting the price snaps back to its average): 192 settings, and every one loses once the spread is paid (the gap between the buy and sell price).

## The One That Helped: a Hedge

Only one idea made the cut. A hedge leg: once a trade has gone far enough against us, the bot opens the opposite side, with its own trailing stop. (A hedge is a trade the other way, so a loss on one side is partly covered by the other.)

Here's one from strategy 15's backtest. The short got stopped out, and the hedge long more than made it back:

{{< zoom-image src="mt5-s15-9nov-hedge.webp" alt="MT5 chart of the Nasdaq 100 on 9 November 2026: strategy 15's short stopped out as the price climbed, and a hedge long opened on the way up and closed higher" title="A hedge on 9 November 2026, from the backtest. The short went against us and was stopped out about 630 points down. The hedge long opened on the way up and closed about 690 points up, so the pair ended about 60 points ahead." >}}

It passed a hold-out test in the simulator. Ranked on 2020-2024 only, our setting came 3rd of 127. Then on 2025-2026, data that ranking never saw, it still cut the losing months: 4 of 24, against 6 of 24 without it.

But it's not statistically significant (p = 0.28). In plain English, a result like that could easily turn up by chance. So we treat it as insurance, not an edge. It pays when price keeps running against us, and costs us when price whipsaws back.

It now runs on every one of our live bots, demo and real money.

## The High Win Rate That Was Lying

One strategy had an extra leg we called the channel leg. Win rate about 60%, picked back when we were chasing a win rate above 50%. Sounds great, right?

Then we measured it trade by trade. Of its 331 trades:

- 158 exited at the tiny profit lock, about +11 points each.
- 127 hit the full first stop, about -117 points each.
- 46 big runners carried the whole thing. One trade was half its profit.

That's about 10 of those tiny wins to pay for one full stop. My reaction, word for word:

"wait wait what?!?! so basically I've been risking high amounts... and the potential gain is f*ck all?"

In MT5, without the channel leg, the deepest fall was about 40% smaller (1,996 points against 3,328). My verdict: "it doesn't change my mind, the point is the lock is stupid, basically we risk a ton and gain little".

As I said to Claude: "it's not my reasoning it's what you've shown me".

So we switched it off. A high win rate, built from tiny wins.

## The Review We Skipped

Claude merged a small change without running its review step. That step is [Ralph Review](/blogs/shipping-ralph-review-trio/), part of my [SST3-AI-Harness](https://github.com/hoiung/sst3-ai-harness): a script does the mechanical checks, then two AI reviewers read the change before it goes in. So I asked: "did you run ralph review check on it?"

Once the two reviewers ran, they found eight real gaps. One was a losing-month count puffed up by a part month: December got counted, when the data only ran to the 14th. That matters, because fewest losing months is the first thing we judge on!

Now every change gets the review. However small.

## Where We're At

All the bots, demo and real money, now run the same setup: the hedge on, the channel leg off. They get judged month by month on the same rule, fewest losing months first and net profit last.

Is it working? In my words: "We never know unless we forward test."

Still forward testing, still learning. Watch this space.

<!-- iamhoiend -->

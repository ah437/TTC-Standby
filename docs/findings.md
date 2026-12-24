# Findings

Each result is labelled **measured** (counted from the log), **backtested** (scored on months the plan had not seen) or **assumed** (a what-if).

## 1. People, not equipment, are the largest single group of causes

*Measured, October 2025 to September 2026.* Lines 1, 2 and 4 logged 73,669 delay minutes. Security, medical, passenger alarm and train cleanliness incidents made up 32,082 of them, or 43.5%.

![Causes](images/causes.png)

The network now loses far more time than it did: a 12-month average of 6,139 minutes a month, compared with 3,583 in 2018 and 2019. Most of the rise came in 2022. The source files also changed layout that year, so part of the increase could be a change in recording. The data cannot settle that.

![Trend](images/trend.png)

## 2. Crowds are a poor guide to trouble

*Measured, same period.* Rosedale ranks 68th of 70 stations for ridership but 17th for the number of crew-addressable delays. It ranks even higher, 11th, for delay minutes, but one 180-minute incident explains that, so the count is the fairer measure. Spadina, Kennedy and College also rank higher for delay than for riders.

## 3. History beats crowds when crews are few

*Backtested, January 2023 to September 2026, reach of two stops.* Share of crew-addressable delay minutes that began near a crew:

| Crews per shift | Busiest stations | 24-month history | Gradient boosting | Hindsight |
|---:|---:|---:|---:|---:|
| 1 | 18.0% | 21.2% | 21.7% | 27.1% |
| 2 | 28.0% | 32.1% | 32.0% | 44.0% |
| 3 | 38.7% | 41.2% | 41.4% | 57.1% |
| 4 | 47.0% | 49.8% | 50.5% | 67.5% |
| 5 | 57.6% | 57.7% | 58.3% | 76.0% |
| 6 | 63.4% | 64.3% | 65.0% | 82.7% |

The gain over the busiest stations is clear for one to four crews. At five or six the intervals include zero: with enough crews, almost any sensible plan covers the core.

## 4. The model is not worth running

My first comparison used a 12-month average, and gradient boosting beat it by 1.9 points at four crews. That looked like a win for machine learning.

It was mostly noise reduction. One year of data for one station and shift is thin, and a 24-month average smooths it for free. I added that baseline after seeing the first result, and also tried 36 and 48 months, which score about the same. Against 24 months the model gains 0.7 points at four crews (95% interval 0.0 to 1.4). It has a lower Poisson deviance (0.70 against 0.75) but a higher mean absolute error (0.372 against 0.356).

A spreadsheet average that anyone can check is the better tool here.

## 5. Posts can be fixed for a year

*Backtested, four crews.* Posts set each January reached 50.3% of delay. Posts revised monthly reached 49.8%. Stable posts are easier to staff and cost nothing in coverage.

## 6. Snow is a track problem, not a crew problem

*Measured, 1,369 days from January 2023.* A negative binomial model compared daily delay counts, allowing for weekday, month and year.

| Weather | Days | Crew-addressable delays | All other delays |
|---|---:|---:|---:|
| Snow of 5 cm or more | 18 | ×0.89 (0.75 to 1.06) | ×1.50 (1.14 to 1.98) |
| Low of −15 °C or colder | 25 | ×0.96 (0.86 to 1.07) | ×1.25 (0.96 to 1.63) |
| Rain of 15 mm or more | 50 | ×1.00 (0.91 to 1.09) | ×1.14 (1.00 to 1.30) |

These are associations from few extreme days, and six comparisons were made. Only the snow effect is strong enough to take seriously.

## 7. The 2009 posts against today's delays

*Measured, January 2023 to September 2026.* The morning posts announced in March 2009 (Bloor-Yonge and Spadina) sit within two stops of 32.0% of weekday morning crew-addressable delay. The best pair in hindsight reaches 37.2%. The afternoon posts (Union and Eglinton) reach 18.3%, against 33.9% for the best pair.

This does not grade the 2009 decision. That programme answered medical calls only, and the subway was a different network.

## 8. Early signs can rank delays by risk

*Tested on 2026, which the model had not seen.* A logistic model in R uses the type of problem, hour, line, day and station ridership to flag crew-addressable delays of 15 minutes or more. Its AUC is 0.72 (95% interval 0.70 to 0.75), and the riskiest fifth of delays held 40% of the long ones. Its probabilities run high: it expected 12.3% and 8.0% happened. Details are in [`r/`](../r).

A later version in Python uses only what is known when a delay starts, and adds how often delays ran long recently. Its AUC on 2026 is 0.76, and the riskiest fifth held 46% of the long delays. It expected 11.1% and 9.7% happened. The two sets of numbers are not directly comparable, because the Python version leaves out alarms where no trouble was found. Details are in [the delay model](mlops.md).

## 9. Trouble is steady, not a few terrible days

*Measured, October 2025 to September 2026.* The worst tenth of days carried about 20% of crew-addressable delay minutes. This comes from the SQL in [`snowflake/`](../snowflake).

## Do the conclusions hold under other assumptions?

Gain of 24-month history over the busiest stations, in percentage points:

| Assumption changed | 2 crews | 4 crews |
|---|---:|---:|
| None | +4.0 | +2.8 |
| Reach of 1 stop | +4.7 | +6.3 |
| Reach of 3 stops | +8.1 | +1.7 |
| Count delays, not minutes | +2.9 | +1.9 |
| Cap each delay at 30 minutes | +3.6 | +2.5 |

Every 95% interval in this table is above zero.

## What I would tell the TTC

1. **Run a randomised pilot** with two crews in the weekday afternoon peak, posted at Bloor-Yonge and Eglinton. Plan for six months to a year: a shorter one could miss even a 30% improvement. The [pilot design](pilot-design.md) shows why.
2. **Measure the time from alarm to train moving**, on days with a crew and days without. This is the number the public log cannot give.
3. **Set posts once a year** from a 24-month average.
4. **Keep crews and winter planning separate.** Snow calls for track and equipment staff.

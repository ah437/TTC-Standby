# Pilot design: do crews shorten delays?

The log shows where crews would be near a delay. It cannot show whether being near makes the delay shorter. This is the smallest trial that could answer that.

## The design

- **Where:** Bloor-Yonge and Eglinton, the best two posts for the weekday afternoon peak.
- **How:** each weekday, a coin flip decides whether crews are on post. Random days balance out weather, crowding and long-term trends.
- **Compare:** average length of crew-addressable delays within two stops of the posts, crew days against no-crew days.
- **Unit of analysis:** the day, because delays on one day share the same conditions.
- **Decide in advance:** one main measure, one end date and the smallest improvement worth paying for.

## How long it must run

From October 2024 to September 2026, this area had 1.26 crew-addressable delays per weekday afternoon peak, averaging 6.5 minutes. With so few delays a day, a short trial would mostly measure luck.

I simulated 4,000 pilots of each length by drawing whole days from the real log and shortening delays on crew days. The table shows how often the pilot would detect the change.

| If crews shorten delays by | 13 weeks | 26 weeks | 52 weeks | 104 weeks |
|---|---:|---:|---:|---:|
| 10% | 10% | 13% | 21% | 33% |
| 20% | 23% | 38% | 63% | 87% |
| 30% | 48% | 73% | 95% | over 99% |
| 40% | 76% | 94% | over 99% | over 99% |

The usual target is 80%. When crews have no effect, the test raises a false alarm 5% to 6% of the time, close to the 5% it is designed for.

## What this means

- **A three-month pilot is not worth running** unless crews cut delays by more than 40%.
- **Six months to a year** can detect a cut of about 30%.
- **A 10% effect cannot be proven at two stations**, even in two years. Finding no clear change would not mean crews do nothing.

More posts, or both peaks, would add delays per day and shorten the trial. So would the TTC's own records of when each alarm began and when the train moved, which are more precise than whole minutes.

## Limits

- Every delay is shortened by the same share. Real crews would help some types much more than others.
- Crews might prevent some delays entirely, which this measure would miss.
- Two posts cannot show whether the effect carries over to other stations.

Reproduce it with `python analysis/pilot_design.py`.

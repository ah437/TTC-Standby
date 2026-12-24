# Which delays will drag on?
# When a delay starts, dispatchers know the time, the place and roughly what happened.
# Is that enough to tell a five-minute delay from one that lasts 15 minutes or more?
#
# The model learns from 2022 to 2025 and is tested on 2026, which it never saw.

source("r/setup.R")
suppressPackageStartupMessages(library(mgcv))

delays <- load_incidents() |>
  filter(crew, delayed, station_id > 0, service_date >= as.Date("2022-01-01")) |>
  mutate(
    long = as.integer(delay_minutes >= 15),
    type = factor(category),
    line = factor(primary_line),
    day = factor(ifelse(weekend, "Weekend", "Weekday")),
    riders = log(weekday_usage)
  )
train <- filter(delays, service_date < as.Date("2026-01-01"))
test <- filter(delays, service_date >= as.Date("2026-01-01"))

# A smooth curve lets risk rise and fall through the day without choosing cut-offs.
model <- gam(long ~ type + s(service_hour, k = 8) + line + day + s(riders, k = 5),
             data = train, family = binomial, method = "REML")

auc <- function(actual, score) {
  ranks <- rank(score)
  positives <- sum(actual)
  (sum(ranks[actual == 1]) - positives * (positives + 1) / 2) / (positives * (length(actual) - positives))
}
test$risk <- as.numeric(predict(model, test, type = "response"))
base_rate <- mean(train$long)

set.seed(7)
draws <- replicate(2000, {
  pick <- sample(nrow(test), replace = TRUE)
  auc(test$long[pick], test$risk[pick])
})
metrics <- data.frame(
  train_delays = nrow(train), test_delays = nrow(test),
  long_share_2026 = mean(test$long), predicted_share_2026 = mean(test$risk),
  auc = auc(test$long, test$risk),
  auc_low = unname(quantile(draws, 0.025)), auc_high = unname(quantile(draws, 0.975)),
  brier_skill = 1 - mean((test$long - test$risk)^2) / mean((test$long - base_rate)^2),
  top_fifth_catches = sum(test$long[rank(-test$risk, ties.method = "first") <= nrow(test) / 5]) / sum(test$long)
)
write.csv(metrics, "r/output/long_delay_metrics.csv", row.names = FALSE)
print(t(round(metrics, 3)))

by_type <- test |>
  group_by(type) |>
  summarise(delays = n(), actual = mean(long), predicted = mean(risk))
write.csv(by_type, "r/output/long_delay_by_type.csv", row.names = FALSE)
print(as.data.frame(by_type), digits = 3)
print(summary(model)$s.table, digits = 3)

groups <- test |>
  mutate(group = ntile(risk, 5)) |>
  group_by(group) |>
  summarise(Predicted = mean(risk), Actual = mean(long), delays = n())
write.csv(groups, "r/output/long_delay_calibration.csv", row.names = FALSE)
print(as.data.frame(groups), digits = 3)

save_chart(
  ggplot(groups, aes(group)) +
    geom_col(aes(y = Actual), fill = red, width = 0.65) +
    geom_point(aes(y = Predicted), size = 5, shape = 21, fill = "white", colour = ink, stroke = 1.6) +
    geom_text(aes(y = ifelse(group == 1, Predicted, Actual), label = paste0(round(100 * Actual), "%")),
              vjust = c(-1.2, rep(1.6, 4)), family = chart_font, size = 5.4, colour = c(ink, rep("white", 4))) +
    scale_x_continuous(breaks = 1:5, labels = c("Lowest risk", "Low", "Middle", "High", "Highest risk")) +
    scale_y_continuous(expand = expansion(mult = c(0, 0.18)), labels = NULL) +
    labs(title = "Can you tell early which delays will drag on?",
         subtitle = "Share of 2026 delays that lasted 15 minutes or more, by predicted risk. Dots show the prediction.",
         x = NULL, y = NULL) +
    theme_transit(panel.grid.major = element_blank()),
  "long_delay_risk", height = 5.4
)

# Second opinion on the snow finding.
# analysis/robustness.py fits this model in Python. Fitting it again in R, with a
# different library, checks that the result is not a coding mistake.

source("r/setup.R")
suppressPackageStartupMessages(library(MASS, exclude = "select"))

days <- load_incidents() |>
  filter(!is.na(mean_temperature_c)) |>
  group_by(service_date, year, month, day_of_week, min_temperature_c, precipitation_mm, snowfall_cm) |>
  summarise(crew_delays = sum(crew & delayed), other_delays = sum(!crew & delayed), .groups = "drop") |>
  mutate(
    snow_5cm = as.integer(snowfall_cm >= 5),
    very_cold = as.integer(min_temperature_c <= -15),
    heavy_rain = as.integer(precipitation_mm >= 15 & snowfall_cm < 1)
  )

fit <- function(outcome) {
  model <- glm.nb(
    reformulate(c("snow_5cm", "very_cold", "heavy_rain",
                  "factor(day_of_week)", "factor(month)", "factor(year)"), outcome),
    data = days
  )
  terms <- c("snow_5cm", "very_cold", "heavy_rain")
  data.frame(outcome = outcome, weather = terms, ratio_r = unname(exp(coef(model)[terms])))
}
results <- rbind(fit("crew_delays"), fit("other_delays"))

# Pull the Python estimates out of its JSON without needing another package.
json <- paste(readLines("analysis/robustness.json"), collapse = "")
python_ratio <- function(outcome, weather) {
  block <- sub(paste0('.*"', outcome, '": *\\{'), "", json)
  as.numeric(sub(paste0('.*?"', weather, '": *\\{ *"ratio": *([0-9.]+).*'), "\\1", block, perl = TRUE))
}
results$ratio_python <- mapply(python_ratio, results$outcome, results$weather)
results$difference <- abs(results$ratio_r - results$ratio_python)

print(format(results, digits = 3), row.names = FALSE)
write.csv(results, "r/output/weather_check.csv", row.names = FALSE)
if (max(results$difference) > 0.01) stop("R and Python disagree")
message("R and Python agree to within 0.01 on all ", nrow(results), " estimates")

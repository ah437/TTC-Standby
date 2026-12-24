# Exploratory analysis: when and where do delays a crew could respond to happen?

source("r/setup.R")

incidents <- load_incidents()
latest <- incidents |>
  filter(crew, station_id > 0, service_date >= as.Date("2025-10-01"))

# 1. Station by hour heatmap -------------------------------------------------
top <- latest |>
  group_by(station_name) |>
  summarise(delays = sum(delayed)) |>
  slice_max(delays, n = 15, with_ties = FALSE) |>
  arrange(delays)

heat <- latest |>
  filter(station_name %in% top$station_name, service_hour <= 25) |>
  filter(delayed) |>
  count(station_name, service_hour, name = "delays")

heat <- expand.grid(
  station_name = top$station_name, service_hour = 5:25, stringsAsFactors = FALSE
) |>
  left_join(heat, by = c("station_name", "service_hour")) |>
  mutate(
    delays = ifelse(is.na(delays), 0, delays),
    station_name = factor(station_name, levels = top$station_name)
  )

clock <- function(h) paste0(ifelse(h %% 12 == 0, 12, h %% 12), ifelse(h %% 24 < 12, "am", "pm"))

save_chart(
  ggplot(heat, aes(service_hour, station_name, fill = delays)) +
    geom_tile(colour = "white", linewidth = 1) +
    scale_fill_gradient(low = "#F4F4F4", high = red, name = "Delays") +
    scale_x_continuous(breaks = seq(5, 25, 4), labels = clock, expand = c(0, 0)) +
    labs(
      title = "Bloor-Yonge needs help all day, and most of all around 4 p.m.",
      subtitle = "Number of delays a crew could respond to, October 2025 to September 2026",
      x = NULL, y = NULL
    ) +
    theme_transit(panel.grid.major = element_blank()),
  "station_hours", height = 6.6
)

# 2. How long do delays last? ------------------------------------------------
lengths <- latest |> filter(delayed)
shares <- lengths |>
  mutate(size = cut(delay_minutes, c(0, 4, 9, 14, 29, Inf),
                    labels = c("Under 5", "5 to 9", "10 to 14", "15 to 29", "30 or more"))) |>
  group_by(size) |>
  summarise(Delays = n(), Minutes = sum(delay_minutes)) |>
  mutate(Delays = Delays / sum(Delays), Minutes = Minutes / sum(Minutes))
write.csv(shares, "r/output/delay_length_shares.csv", row.names = FALSE)

long <- rbind(
  data.frame(size = shares$size, share = shares$Delays, what = "Share of delays"),
  data.frame(size = shares$size, share = shares$Minutes, what = "Share of minutes lost")
)
save_chart(
  ggplot(long, aes(size, share, fill = what)) +
    geom_col(width = 0.7) +
    geom_text(aes(label = paste0(round(100 * share), "%")), vjust = -0.5, family = chart_font, size = 4.6) +
    facet_wrap(~what) +
    scale_fill_manual(values = c("Share of delays" = grey, "Share of minutes lost" = red), guide = "none") +
    scale_y_continuous(expand = expansion(mult = c(0, 0.14)), labels = NULL) +
    labs(title = "A few long delays do a lot of the damage",
         subtitle = "Delays a crew could respond to, October 2025 to September 2026",
         x = "Length of delay in minutes", y = NULL) +
    theme_transit(panel.grid.major = element_blank(), strip.text = element_text(face = "bold", size = 14)),
  "delay_lengths", height = 5.4
)
print(shares)

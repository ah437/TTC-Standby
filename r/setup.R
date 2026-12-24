# Shared setup for the R scripts: packages, data and the chart theme.
# Run every script from the project folder, for example: Rscript r/01_explore.R

suppressPackageStartupMessages({
  library(dplyr)
  library(ggplot2)
})

red <- "#DA291C"
ink <- "#1A1A1A"
grey <- "#8C8C8C"
pale <- "#E9E9E9"

read_table <- function(name) {
  zipped <- file.path("powerbi/data", paste0(name, ".csv.gz"))
  plain <- file.path("powerbi/data", paste0(name, ".csv"))
  read.csv(if (file.exists(zipped)) zipped else plain, stringsAsFactors = FALSE)
}

is_true <- function(x) tolower(as.character(x)) %in% c("true", "t")

# One row per incident with station, cause and weather attached.
load_incidents <- function() {
  read_table("fct_incident") |>
    left_join(read_table("dim_delay_code"), by = "delay_code") |>
    left_join(read_table("dim_station"), by = "station_id") |>
    left_join(read_table("dim_date"), by = c("service_date" = "date_day")) |>
    mutate(
      service_date = as.Date(service_date),
      crew = is_true(is_crew_addressable),
      weekend = is_true(is_weekend),
      delayed = delay_minutes > 0
    )
}

# Jost is included in assets/fonts. Charts fall back to the default font without it.
has_jost <- any(grepl("Jost", suppressWarnings(
  tryCatch(system("fc-list", intern = TRUE), error = function(e) "")
)))
chart_font <- if (has_jost) "Jost" else "sans"

theme_transit <- function(...) {
  theme_minimal(base_size = 15, base_family = chart_font) +
    theme(
      plot.title = element_text(face = "bold", size = 21, colour = ink),
      plot.subtitle = element_text(colour = "#555555", margin = margin(t = 2, b = 14)),
      plot.caption = element_text(colour = grey, size = 11, hjust = 0),
      plot.title.position = "plot",
      plot.caption.position = "plot",
      panel.grid.minor = element_blank(),
      panel.grid.major = element_line(colour = pale, linewidth = 0.4),
      axis.title = element_text(colour = "#555555", size = 13),
      axis.text = element_text(colour = ink),
      plot.background = element_rect(fill = "white", colour = NA),
      plot.margin = margin(18, 22, 14, 18)
    ) +
    theme(...)
}

save_chart <- function(plot, name, height = 6) {
  path <- file.path("r/figures", paste0(name, ".png"))
  png(path, width = 10, height = height, units = "in", res = 130, type = "cairo")
  print(plot)
  invisible(dev.off())
  message("wrote ", path)
}

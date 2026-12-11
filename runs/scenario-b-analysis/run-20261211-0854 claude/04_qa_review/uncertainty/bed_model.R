# Joint propagation: the forecast fixed CHR and LOS at point estimates.
# Bed occupancy during growth ~ admissions x LOS, admissions ~ cases x CHR, so
# peak beds scale with (CHR/CHR0) x (LOS/LOS0) given the transmission draw.
CHR0 <- 0.1548; LOS0 <- 8.27; BEDS <- 840
model <- function(p) {
  f_chr <- p$chr / CHR0; f_los <- p$los / LOS0
  beds <- p$peak_beds_tx * f_chr * f_los
  c(peak_beds_4wk = beds, admissions_4wk = p$adm_4wk_tx * f_chr,
    beds_over_capacity_ratio = beds / BEDS, beds_needed_beyond_840 = beds - BEDS)
}

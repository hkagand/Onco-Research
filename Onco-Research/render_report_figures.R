dir.create("report/figures", recursive = TRUE, showWarnings = FALSE)
pred <- read.csv("calibration/results/predictions.csv")
pdf("report/figures/calibration.pdf", width = 9, height = 4.2, family = "Helvetica")
par(mfrow = c(1, 2), mar = c(4.1, 4.1, 2.4, 1), las = 1)
limits <- range(pred[c("observed", "ridge_raw", "ridge_offset")])
for (name in c("ridge_raw", "ridge_offset")) {
  plot(pred[[name]], pred$observed, xlim = limits, ylim = limits, asp = 1,
       pch = 19, cex = .59, col = adjustcolor("#126c70", .44),
       xlab = "Predicted partial AUC", ylab = "Observed CTRPv2 partial AUC",
       main = if (name == "ridge_raw") "Raw ridge" else "Fixed-offset ridge")
  abline(a = 0, b = 1, col = "#714e78", lwd = 2, lty = 2)
}
dev.off()

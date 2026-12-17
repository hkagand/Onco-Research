args <- commandArgs(TRUE)
stopifnot(length(args) == 4L, !file.exists(args[4]))
read_data <- function(path) read.csv(path, check.names = FALSE, stringsAsFactors = FALSE)
labels <- read_data(args[1])
metadata <- read_data(args[2])
prediction <- read_data(args[3])
model <- readRDS("frozen_calibrated_auc.rds")
stopifnot(!anyDuplicated(labels$ModelID),
          !any(labels$ModelID %in% model$excluded_previous_models))
dir.create(args[4])
if (!nrow(labels)) {
  writeLines("No samples met the locked dose, identity, and expression criteria.",
             file.path(args[4], "status.txt"))
  quit(save = "no")
}
data <- merge(labels, prediction, by.x = "ModelID", by.y = "model_id", all.x = TRUE)
donor <- metadata$PatientID[match(data$ModelID, metadata$ModelID)]
prior_donor <- metadata$PatientID[metadata$ModelID %in% model$excluded_previous_models]
stopifnot(!anyNA(donor), all(nzchar(donor)), !any(donor %in% prior_donor),
          all(is.finite(data$partial_auc)), all(is.finite(data$ctrpv2_calibrated)),
          all(data$lower_um == model$window_um[1L]), all(data$upper_um == model$window_um[2L]))
methods <- list(ctrpv2_bridge_median = rep(model$reference_constant, nrow(data)),
                gdsc2_ridge = data$gdsc2_scale, locked_calibrated_ridge = data$ctrpv2_calibrated)
metrics <- do.call(rbind, lapply(names(methods), function(method) {
  predicted <- methods[[method]]
  error <- predicted - data$partial_auc
  rho <- if (length(error) >= 3L && sd(predicted) > 0 && sd(data$partial_auc) > 0)
    cor(predicted, data$partial_auc, method = "spearman") else NA_real_
  data.frame(method, n = nrow(data), donors = length(unique(donor)), mae = mean(abs(error)),
             rmse = sqrt(mean(error^2)), bias = mean(error), spearman = rho)
}))
write.csv(metrics, file.path(args[4], "metrics.csv"), row.names = FALSE)
write.csv(data[c("ModelID", "partial_auc", "gdsc2_scale", "ctrpv2_calibrated")],
          file.path(args[4], "predictions.csv"), row.names = FALSE)
if (length(unique(donor)) >= 10L) {
  groups <- split(seq_len(nrow(data)), donor)
  set.seed(7207)
  comparisons <- do.call(rbind, lapply(names(methods)[1:2], function(reference) {
    delta <- abs(methods$locked_calibrated_ridge - data$partial_auc) -
             abs(methods[[reference]] - data$partial_auc)
    boots <- replicate(2000L, {
      indices <- unlist(groups[sample.int(length(groups), replace = TRUE)], use.names = FALSE)
      mean(delta[indices])
    })
    limits <- quantile(boots, c(.025, .975), names = FALSE)
    data.frame(reference, delta_mae = mean(delta), lower_95 = limits[1], upper_95 = limits[2])
  }))
  write.csv(comparisons, file.path(args[4], "paired_bootstrap.csv"), row.names = FALSE)
}
print(metrics, row.names = FALSE)

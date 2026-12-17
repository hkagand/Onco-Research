script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
source(file.path(dirname(script), "model_functions.R"))
args <- commandArgs(TRUE)
stopifnot(length(args) == 3L, !file.exists(args[3]))
read_data <- function(path) read.csv(path, check.names = FALSE, stringsAsFactors = FALSE)
bridge <- read_data(args[1])
test <- read_data("common_auc_test/predictions.csv")
train <- read_data("common_auc_curves/gdsc_labels.csv")
metadata <- read_data("external_test/ctrp_predictions.csv")
expression <- read_data(args[2])
frozen <- readRDS("frozen_ridge.rds")
meta <- function(data) metadata[match(data$ModelID, metadata$ModelID), ]
is_unique <- function(data) !anyNA(data$ModelID) && !anyDuplicated(data$ModelID)
stopifnot(all(vapply(list(bridge, test, train, metadata, expression), is_unique, logical(1))),
          all(meta(bridge)$test_scope == "training_overlap"),
          all(meta(test)$test_scope == "new_donor_and_line"),
          !any(bridge$ModelID %in% test$ModelID),
          !anyNA(meta(bridge)$PatientID), !anyNA(meta(test)$PatientID),
          !any(meta(bridge)$PatientID %in% meta(test)$PatientID),
          all(train$ModelID %in% frozen$training_models),
          all(frozen$genes %in% names(expression)))
panel <- function(ids) {
  x <- as.matrix(expression[match(ids, expression$ModelID), frozen$genes, drop = FALSE])
  stopifnot(all(is.finite(x)))
  scale(x, frozen$center, frozen$scale)
}
center <- mean(train$partial_auc)
ridge <- fit_ridge(panel(train$ModelID), train$partial_auc - center, frozen$lambda["ridge"])
bridge_raw <- center + ridge(panel(bridge$ModelID))
test_raw <- center + ridge(panel(test$ModelID))
stopifnot(max(abs(test_raw - test$ridge)) < 1e-10)

# Primary calibration adds the mean bridge-set residual. Affine is secondary.
offset <- mean(bridge$partial_auc - bridge_raw)
affine <- lm(bridge$partial_auc ~ bridge_raw)
target_median <- median(bridge$partial_auc)
methods <- list(source_mean = test$training_mean,
                ctrp_bridge_median = rep(target_median, nrow(test)),
                ridge_raw = test_raw, ridge_offset = test_raw + offset,
                ridge_affine = as.numeric(predict(affine, data.frame(bridge_raw = test_raw))))
measured <- test$partial_auc
metrics <- do.call(rbind, lapply(names(methods), function(name) {
  estimate <- methods[[name]]
  error <- estimate - measured
  varies <- sd(estimate) > 0
  slope <- if (varies) unname(coef(lm(measured ~ estimate))[2]) else NA_real_
  data.frame(model = name, bridge_n = nrow(bridge), test_n = nrow(test),
             mae = mean(abs(error)), rmse = sqrt(mean(error^2)), bias = mean(error),
             calibration_slope = slope,
             spearman = if (varies) cor(estimate, measured, method = "spearman") else NA_real_)
}))
donor <- meta(test)$PatientID
groups <- split(seq_len(nrow(test)), donor)
set.seed(2801)
samples <- replicate(2000, unlist(groups[sample.int(length(groups), replace = TRUE)],
                                   use.names = FALSE), simplify = FALSE)
comparisons <- do.call(rbind, lapply(c("ridge_offset", "ridge_affine"), function(name) {
  do.call(rbind, lapply(c("ridge_raw", "ctrp_bridge_median"), function(reference) {
    delta <- abs(methods[[name]] - measured) - abs(methods[[reference]] - measured)
    draws <- vapply(samples, function(i) mean(delta[i]), numeric(1))
    limits <- quantile(draws, c(.025, .975), names = FALSE)
    data.frame(model = name, reference = reference, delta_mae = mean(delta),
               lower_95 = limits[1], upper_95 = limits[2], donors = length(groups))
  }))
}))
dir.create(args[3])
write.csv(metrics, file.path(args[3], "metrics.csv"), row.names = FALSE)
write.csv(comparisons, file.path(args[3], "paired_bootstrap.csv"), row.names = FALSE)
write.csv(data.frame(ModelID = test$ModelID, observed = measured, methods),
          file.path(args[3], "predictions.csv"), row.names = FALSE)
write.csv(data.frame(ModelID = bridge$ModelID, observed = bridge$partial_auc, predicted = bridge_raw),
          file.path(args[3], "bridge_predictions.csv"), row.names = FALSE)
write.csv(data.frame(offset, affine_intercept = unname(coef(affine)[1]),
                     affine_slope = unname(coef(affine)[2]), target_median),
          file.path(args[3], "parameters.csv"), row.names = FALSE)
writeLines(c("design: retrospective bridge calibration; previously reported CTRPv2 evaluation set",
             paste("R:", getRversion()), "bootstrap_seed: 2801",
             capture.output(print(tools::md5sum(c(args[1:2], "common_auc_test/predictions.csv",
                                                  "common_auc_curves/gdsc_labels.csv",
                                                  "external_test/ctrp_predictions.csv", "frozen_ridge.rds"))))),
           file.path(args[3], "run.txt"))
print(metrics, row.names = FALSE)
print(comparisons, row.names = FALSE)

args <- commandArgs(TRUE)
stopifnot(length(args) == 2L, !file.exists(args[2]))
read_data <- function(path) read.csv(path, check.names = FALSE, stringsAsFactors = FALSE)
model <- readRDS("frozen_ridge.rds")
train <- read_data("common_auc_curves/gdsc_labels.csv")
test <- read_data("calibration/results/predictions.csv")
cal <- read_data("calibration/results/parameters.csv")
x <- read_data(args[1])
stopifnot(!anyDuplicated(x$ModelID), all(model$genes %in% names(x)))
design <- function(ids) {
  panel <- as.matrix(x[match(ids, x$ModelID), model$genes, drop = FALSE])
  stopifnot(all(is.finite(panel)))
  cbind(1, scale(panel, model$center, model$scale))
}
train_matrix <- design(train$ModelID)
penalty <- diag(c(0, rep(model$lambda["ridge"], ncol(train_matrix) - 1L)))
center <- mean(train$partial_auc)
weights <- as.vector(solve(crossprod(train_matrix) / nrow(train_matrix) + penalty,
                           crossprod(train_matrix, train$partial_auc - center) / nrow(train_matrix)))
coefficients <- weights
coefficients[1] <- coefficients[1] + center + cal$offset
replicated <- as.vector(design(test$ModelID) %*% coefficients)
stopifnot(max(abs(replicated - test$ridge_offset)) < 1e-10)
saveRDS(list(drug = "Paclitaxel", window_um = c(.002, .01),
             endpoint = "mean relative viability integrated over log concentration",
             genes = model$genes, center = model$center, scale = model$scale,
             coefficients = coefficients, calibration_offset = cal$offset,
             reference_constant = cal$target_median,
             training_models = train$ModelID,
             excluded_previous_models = unique(c(train$ModelID,
               read_data("external_test/ctrp_predictions.csv")$ModelID)),
             method = "GDSC2 ridge + fixed CTRPv2 offset"), args[2])

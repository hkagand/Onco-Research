script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
source(file.path(dirname(script), "model_functions.R"))
args <- commandArgs(TRUE)
stopifnot(length(args) == 6L, !file.exists(args[6]))
read_data <- function(path) read.csv(path, check.names = FALSE, stringsAsFactors = FALSE)
train <- read_data(args[1])
test <- read_data(args[2])
md <- read_data(args[5])
frozen <- readRDS(args[3])
stopifnot(nrow(train) >= 50L, nrow(test) >= 30L,
          all(train$ModelID %in% frozen$training_models),
          !any(test$ModelID %in% frozen$training_models))
test_donors <- md$PatientID[match(test$ModelID, md$ModelID)]
stopifnot(!anyNA(test_donors), all(nzchar(test_donors)),
          !any(test_donors %in% frozen$training_donors))
x <- read_data(args[4])
panel <- function(ids) {
  matrix <- as.matrix(x[match(ids, x$ModelID), frozen$genes, drop = FALSE])
  stopifnot(all(is.finite(matrix)))
  scale(matrix, frozen$center, frozen$scale)
}
training <- panel(train$ModelID)
testing <- panel(test$ModelID)
y <- train$partial_auc
center <- mean(y)
lineage_train <- md$OncotreeLineage[match(train$ModelID, md$ModelID)]
lineage_test <- md$OncotreeLineage[match(test$ModelID, md$ModelID)]
means <- tapply(y, lineage_train, mean)
baseline_train <- as.numeric(means[lineage_train])
baseline_test <- as.numeric(means[lineage_test])
baseline_train[is.na(baseline_train)] <- center
baseline_test[is.na(baseline_test)] <- center
ridge <- fit_ridge(training, y - center, frozen$lambda["ridge"])
adjusted <- fit_ridge(training, y - baseline_train, frozen$lambda["lineage_ridge"])
pred <- list(training_mean = rep(center, nrow(test)), lineage_only = baseline_test,
             ridge = center + ridge(testing), lineage_ridge = baseline_test + adjusted(testing))
metrics <- do.call(rbind, lapply(names(pred), function(name) {
  p <- pred[[name]]
  error <- p - test$partial_auc
  varies <- sd(p) > 0
  lm_fit <- if (varies) coef(lm(test$partial_auc ~ p)) else c(NA_real_, NA_real_)
  data.frame(model = name, training_n = nrow(train), test_n = nrow(test),
             mae = mean(abs(error)), rmse = sqrt(mean(error^2)), bias = mean(error),
             calibration_intercept = unname(lm_fit[1]), calibration_slope = unname(lm_fit[2]),
             spearman = if (varies) cor(p, test$partial_auc, method = "spearman") else NA_real_)
}))
indices <- split(seq_len(nrow(test)), test_donors)
set.seed(921)
comparisons <- do.call(rbind, lapply(c("ridge", "lineage_ridge"), function(name) {
  errors <- abs(pred[[name]] - test$partial_auc) - abs(pred$lineage_only - test$partial_auc)
  draws <- replicate(2000L, mean(errors[unlist(indices[sample.int(length(indices), replace = TRUE)],
                                               use.names = FALSE)]))
  limits <- quantile(draws, c(.025, .975), names = FALSE)
  data.frame(model = name, mae_difference = mean(errors), lower_95 = limits[1], upper_95 = limits[2])
}))
dir.create(args[6])
write.csv(metrics, file.path(args[6], "metrics.csv"), row.names = FALSE)
write.csv(comparisons, file.path(args[6], "paired_bootstrap.csv"), row.names = FALSE)
write.csv(data.frame(test, pred), file.path(args[6], "predictions.csv"), row.names = FALSE)
print(metrics, row.names = FALSE)
print(comparisons, row.names = FALSE)

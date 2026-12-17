args <- commandArgs(TRUE)
if (length(args) != 3L) {
  stop("Usage: Rscript predict_auc.R frozen_calibrated_auc.rds depmap_expression.csv predictions.csv",
       call. = FALSE)
}
model <- readRDS(args[1])
expression <- read.csv(args[2], check.names = FALSE, stringsAsFactors = FALSE)
if (names(expression)[1] == "" && all(grepl("^ACH-[0-9]+$", expression[[1]]))) {
  names(expression)[1] <- "ModelID"
}
stopifnot(!file.exists(args[3]), "ModelID" %in% names(expression),
          nrow(expression) > 0L, !anyDuplicated(names(expression)),
          !anyNA(expression$ModelID), all(grepl("^ACH-[0-9]+$", expression$ModelID)),
          !anyDuplicated(expression$ModelID), all(model$genes %in% names(expression)))
x <- as.matrix(expression[, model$genes, drop = FALSE])
stopifnot(is.numeric(x), all(is.finite(x)), all(x >= 0))
calibrated <- as.vector(cbind(1, scale(x, model$center, model$scale)) %*% model$coefficients)
result <- data.frame(model_id = expression$ModelID, compound = model$drug,
                     lower_um = model$window_um[1], upper_um = model$window_um[2],
                     gdsc2_scale = calibrated - model$calibration_offset,
                     ctrpv2_calibrated = calibrated, scope = "cell_line_research")
write.csv(result, args[3], row.names = FALSE)

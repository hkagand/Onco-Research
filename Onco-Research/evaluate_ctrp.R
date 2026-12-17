args <- commandArgs(TRUE)
stopifnot(length(args) == 4L, !file.exists(args[4]))
read_data <- function(path) read.csv(path, check.names = FALSE, stringsAsFactors = FALSE)
model <- readRDS(args[1])
labels <- read_data(args[2])
expression <- read_data(args[3])
stopifnot(!anyDuplicated(labels$ModelID), !anyDuplicated(expression$ModelID),
          all(model$genes %in% names(expression)))
index <- match(labels$ModelID, expression$ModelID)
x <- matrix(NA_real_, nrow(labels), length(model$genes))
available <- !is.na(index)
x[available, ] <- as.matrix(expression[index[available], model$genes, drop = FALSE])
matched <- available & rowSums(!is.finite(x)) == 0 & is.finite(labels$AUC)
known_donor <- !is.na(labels$PatientID) & nzchar(labels$PatientID)
overlap <- labels$ModelID %in% model$training_models |
    (known_donor & labels$PatientID %in% model$training_donors)
labels$test_scope <- ifelse(overlap, "training_overlap",
                            ifelse(known_donor, "new_donor_and_line", "new_line_donor_unknown"))
labels$expression_ok <- matched
labels$lineage_only <- labels$ridge <- labels$lineage_ridge <- NA_real_
baseline <- as.numeric(model$lineage_means[labels$OncotreeLineage[matched]])
baseline[is.na(baseline)] <- model$mean_auc
panel <- scale(x[matched, , drop = FALSE], model$center, model$scale)
pred <- cbind(1, panel) %*% model$coefficients
labels$lineage_only[matched] <- baseline
labels$ridge[matched] <- model$mean_auc + pred[, "ridge"]
labels$lineage_ridge[matched] <- baseline + pred[, "lineage_ridge"]
group <- ifelse(known_donor, paste0("donor:", labels$PatientID), paste0("line:", labels$ModelID))
rho <- function(a, b) {
  if (length(a) < 3L || sd(a) == 0 || sd(b) == 0) return(NA_real_)
  cor(a, b, method = "spearman")
}
names <- c("lineage_only", "ridge", "lineage_ridge")
scopes <- c("new_donor_and_line", "new_line_donor_unknown", "training_overlap")
metrics <- do.call(rbind, lapply(scopes, function(scope) {
  take <- matched & labels$test_scope == scope
  data.frame(scope, n = sum(take), donors = length(unique(group[take])), model = names,
             spearman = vapply(names, function(name) rho(labels$AUC[take], labels[[name]][take]),
                               numeric(1)))
}))
eligible <- matched & labels$test_scope == "new_donor_and_line"
indices <- split(which(eligible), group[eligible])
set.seed(3991)
delta <- function(rows, name)
  rho(labels$AUC[rows], labels[[name]][rows]) - rho(labels$AUC[rows], labels$lineage_only[rows])
comparison <- do.call(rbind, lapply(names[-1], function(name) {
  draws <- if (length(indices) >= 10L) replicate(2000, {
    rows <- unlist(indices[sample.int(length(indices), replace = TRUE)], use.names = FALSE)
    delta(rows, name)
  }) else NA_real_
  limits <- if (any(is.finite(draws))) quantile(draws, c(.025, .975), na.rm = TRUE, names = FALSE)
            else c(NA_real_, NA_real_)
  data.frame(model = name, n = sum(eligible), donors = length(indices),
             delta_spearman = delta(which(eligible), name), lower_95 = limits[1],
             upper_95 = limits[2], bootstrap_valid = sum(is.finite(draws)))
}))
dir.create(args[4])
write.csv(labels, file.path(args[4], "ctrp_predictions.csv"), row.names = FALSE)
write.csv(metrics, file.path(args[4], "ctrp_metrics.csv"), row.names = FALSE)
write.csv(comparison, file.path(args[4], "ctrp_paired_bootstrap.csv"), row.names = FALSE)
writeLines(c(paste("R:", getRversion()), "bootstrap_seed: 3991",
             capture.output(print(tools::md5sum(args[1:3])))),
           file.path(args[4], "run.txt"))
print(metrics, row.names = FALSE)
print(comparison, row.names = FALSE)

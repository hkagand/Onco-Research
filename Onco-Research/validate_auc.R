script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
source(file.path(dirname(script), "model_functions.R"))
args <- commandArgs(TRUE)
stopifnot(length(args) == 4L, !file.exists(args[4]))
read_data <- function(path) read.csv(path, check.names = FALSE, stringsAsFactors = FALSE)
response <- read_data(args[1])
expression <- read_data(args[2])
metadata <- read_data(args[3])
stopifnot(all(response$DRUG_ID == 1080), all(response$MIN_CONC == .00001),
          all(response$MAX_CONC == .01), !anyDuplicated(response$SANGER_MODEL_ID),
          !anyDuplicated(expression$ModelID), !anyDuplicated(metadata$SangerModelID))
mapped <- merge(response, metadata, by.x = "SANGER_MODEL_ID", by.y = "SangerModelID", all.x = TRUE)
index <- match(mapped$ModelID, expression$ModelID)
mapped$status <- ifelse(is.na(mapped$ModelID), "mapping_missing_or_ambiguous",
                        ifelse(is.na(index), "expression_missing", "matched"))
counts <- table(mapped$CANCER_TYPE,
                factor(mapped$status, levels = c("matched", "expression_missing",
                                                "mapping_missing_or_ambiguous")))
coverage <- data.frame(cancer_type = rownames(counts), unclass(counts), row.names = NULL)
coverage$total <- rowSums(counts)
coverage$match_fraction <- coverage$matched / coverage$total
coverage <- coverage[order(-coverage$total), ]
keep <- mapped$status == "matched"
data <- mapped[keep, ]
y <- data$AUC
x <- as.matrix(expression[index[keep], setdiff(names(expression), "ModelID"), drop = FALSE])
group <- ifelse(!is.na(data$PatientID) & nzchar(data$PatientID),
                paste0("donor:", data$PatientID), paste0("model:", data$ModelID))
lineage <- data$OncotreeLineage
lineage[is.na(lineage) | !nzchar(lineage)] <- "Unknown"
stopifnot(all(is.finite(x)), all(is.finite(y)), all(y >= 0 & y <= 1))
groups <- unique(group)
make_folds <- function(ids, k) setNames(sample(rep_len(seq_len(k), length(ids))), ids)
prepare_panel <- function(train) {
  v <- apply(x[train, , drop = FALSE], 2, var)
  genes <- head(order(v, decreasing = TRUE), 256L)
  genes <- genes[v[genes] > 0]
  stopifnot(length(genes) >= 2L)
  values <- x[, genes, drop = FALSE]
  scale(values, colMeans(values[train, , drop = FALSE]), sqrt(v[genes]))
}
baseline <- function(train, test) {
  averages <- tapply(y[train], lineage[train], mean)
  predicted <- as.numeric(averages[lineage[test]])
  predicted[is.na(predicted)] <- mean(y[train])
  predicted
}
# Residual fits measure additional expression signal after the tissue baseline.
predict_expression <- function(train, test, panel, fit, penalty, adjust) {
  center_train <- if (adjust) baseline(train, train) else mean(y[train])
  center_test <- if (adjust) baseline(train, test) else mean(y[train])
  target <- y[train] - center_train
  deviation <- sd(target)
  stopifnot(deviation > 0)
  model <- fit(panel[train, , drop = FALSE], target / deviation, penalty)
  center_test + deviation * model(panel[test, , drop = FALSE])
}
definitions <- list(ridge = list(fit_ridge, c(.01,.1,1,10), FALSE),
                    mlp = list(fit_mlp, c(.001,.01,.1), FALSE),
                    lineage_ridge = list(fit_ridge, c(.01,.1,1,10), TRUE),
                    lineage_mlp = list(fit_mlp, c(.001,.01,.1), TRUE))
all_predictions <- list()
tuning <- list()
seeds <- c(1729L, 2819L, 4133L)
for (repeat_id in seq_along(seeds)) {
  set.seed(seeds[repeat_id])
  fold_by_group <- make_folds(groups, 5L)
  fold <- unname(fold_by_group[group])
  for (k in seq_len(5L)) {
    test <- fold == k
    outer_train <- !test
    inner_assignment <- make_folds(unique(group[outer_train]), 5L)
    inner <- unname(inner_assignment[group])
    valid <- outer_train & inner == 1L
    train <- outer_train & !valid
    stopifnot(!any(group[train] %in% group[valid]), !any(group[outer_train] %in% group[test]))
    panel_inner <- prepare_panel(train)
    panel_outer <- prepare_panel(outer_train)
    predictions <- data.frame(repeat_id = repeat_id, fold = k, model_id = data$ModelID[test],
                              group_id = group[test], lineage = lineage[test], auc = y[test],
                              mean = mean(y[outer_train]), lineage_only = baseline(outer_train, test))
    for (name in names(definitions)) {
      spec <- definitions[[name]]
      loss <- vapply(spec[[2]], function(penalty) {
        pred <- predict_expression(train, valid, panel_inner, spec[[1]], penalty, spec[[3]])
        mean(abs(y[valid] - pred))
      }, numeric(1))
      best <- spec[[2]][which.min(loss)]
      predictions[[name]] <- predict_expression(outer_train, test, panel_outer,
                                                 spec[[1]], best, spec[[3]])
      tuning[[length(tuning) + 1L]] <- data.frame(repeat_id, fold = k, model = name,
                                                  penalty = best, validation_mae = min(loss))
    }
    all_predictions[[length(all_predictions) + 1L]] <- predictions
    message("Repeat ", repeat_id, " / ", length(seeds), ", fold ", k, " / 5")
  }
}
pred <- do.call(rbind, all_predictions)
stopifnot(nrow(pred) == length(seeds) * nrow(data),
          !anyDuplicated(pred[c("repeat_id", "model_id")]),
          all(lengths(lapply(split(pred$fold, list(pred$repeat_id, pred$group_id), drop = TRUE),
                             unique)) == 1L))
model_names <- c("mean", "lineage_only", names(definitions))
metric_rows <- function(part) {
  do.call(rbind, lapply(model_names, function(name) {
    error <- part[[name]] - part$auc
    rho <- if (sd(part[[name]]) > 0 && sd(part$auc) > 0)
      cor(part[[name]], part$auc, method = "spearman") else NA_real_
    data.frame(model = name, n = nrow(part), mae = mean(abs(error)),
               rmse = sqrt(mean(error^2)), spearman = rho)
  }))
}
metrics <- do.call(rbind, lapply(split(pred, pred$repeat_id), function(part)
  cbind(repeat_id = part$repeat_id[1], metric_rows(part))))
lineage_n <- table(lineage)
eligible <- names(lineage_n)[lineage_n >= 15L & names(lineage_n) != "Unknown"]
subgroups <- do.call(rbind, lapply(split(pred[pred$lineage %in% eligible, ],
                                         list(pred$repeat_id[pred$lineage %in% eligible],
                                              pred$lineage[pred$lineage %in% eligible]), drop = TRUE),
                                  function(part) cbind(repeat_id = part$repeat_id[1],
                                                       lineage = part$lineage[1], metric_rows(part))))
dir.create(args[4])
outputs <- list(coverage_by_cancer = coverage, match_audit = mapped[c("SANGER_MODEL_ID",
                  "CANCER_TYPE", "ModelID", "status")], repeated_metrics = metrics,
                lineage_metrics = subgroups, predictions = pred, tuning = do.call(rbind, tuning))
for (name in names(outputs)) write.csv(outputs[[name]], file.path(args[4], paste0(name, ".csv")),
                                     row.names = FALSE)
writeLines(c(paste("R:", getRversion()), paste("seeds:", toString(seeds)),
             capture.output(print(tools::md5sum(args[1:3])))), file.path(args[4], "run.txt"))
print(aggregate(metrics[c("mae", "rmse", "spearman")], metrics["model"], mean))

script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
source(file.path(dirname(script), "model_functions.R"))
args <- commandArgs(TRUE)
stopifnot(length(args) == 5L, !file.exists(args[5]))
read_data <- function(path) read.csv(path, check.names = FALSE, stringsAsFactors = FALSE)
response <- read_data(args[1])
expr <- read_data(args[2])
metadata <- read_data(args[3])
tuning <- read_data(args[4])
stopifnot(all(response$DRUG_ID == 1080), all(response$MIN_CONC == .00001),
          all(response$MAX_CONC == .01), !anyDuplicated(response$SANGER_MODEL_ID),
          !anyDuplicated(expr$ModelID), !anyDuplicated(metadata$SangerModelID),
          !anyDuplicated(names(expr)))
rows <- merge(response, metadata, by.x = "SANGER_MODEL_ID", by.y = "SangerModelID")
index <- match(rows$ModelID, expr$ModelID)
take <- !is.na(index)
rows <- rows[take, ]
x <- as.matrix(expr[index[take], setdiff(names(expr), "ModelID"), drop = FALSE])
y <- rows$AUC
stopifnot(all(is.finite(x)), all(is.finite(y)))
variance <- apply(x, 2, var)
genes <- head(order(variance, decreasing = TRUE), 256L)
genes <- genes[variance[genes] > 0]
panel <- scale(x[, genes, drop = FALSE])
lineage <- rows$OncotreeLineage
lineage[is.na(lineage) | !nzchar(lineage)] <- "Unknown"
baseline <- tapply(y, lineage, mean)
penalty <- vapply(c("ridge", "lineage_ridge"), function(model) {
  values <- sort(as.numeric(tuning$penalty[tuning$model == model]), decreasing = TRUE)
  stopifnot(length(values) == 15L, all(is.finite(values)))
  options <- unique(values)
  options[which.max(tabulate(match(values, options)))]
}, numeric(1))
mean_auc <- mean(y)
residual <- y - as.numeric(baseline[lineage])
fit <- function(target, lambda) {
  # Explicit coefficients keep the saved object independent of training rows.
  design <- cbind(1, panel)
  regularizer <- diag(c(0, rep(lambda, ncol(panel))))
  as.vector(solve(crossprod(design) / nrow(design) + regularizer,
                  crossprod(design, target) / nrow(design)))
}
frozen <- list(genes = colnames(panel), center = attr(panel, "scaled:center"),
               scale = attr(panel, "scaled:scale"), lineage_means = baseline,
               mean_auc = mean_auc, lambda = penalty,
               coefficients = cbind(ridge = fit(y - mean_auc, penalty["ridge"]),
                                    lineage_ridge = fit(residual, penalty["lineage_ridge"])),
               training_models = rows$ModelID,
               training_donors = unique(na.omit(rows$PatientID[nzchar(rows$PatientID)])),
               input_md5 = tools::md5sum(args[1:4]))
saveRDS(frozen, args[5])
cat("Frozen:", nrow(rows), "training lines,", length(frozen$genes), "genes\n")
print(penalty)

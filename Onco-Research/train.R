script <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
source(file.path(dirname(script), "model_functions.R"))
fail <- function(message) stop(message, call. = FALSE)
read_csv <- function(path) read.csv(path, check.names = FALSE, stringsAsFactors = FALSE)
need <- function(table, columns) {
  if (!all(columns %in% names(table))) fail(paste("Gerekli sütunlar:", paste(columns, collapse = ", ")))
}
check_id <- function(x) {
  if (anyNA(x) || any(!nzchar(trimws(x))) || anyDuplicated(x)) fail("Kimlik sütunu boş veya tekrarlı.")
}
args <- commandArgs(TRUE)
endpoint <- Sys.getenv("ONCO_RESPONSE", "LN_IC50")
if (!endpoint %in% c("LN_IC50", "AUC")) fail("Desteklenen hedefler: LN_IC50, AUC.")
set.seed(42)
if (length(args) == 2L && args[1] == "--demo") {
  endpoint <- "synthetic"
  scope <- "synthetic"
  drug <- "demo"
  destination <- args[2]
  x <- matrix(rnorm(240 * 30), 240, 30)
  colnames(x) <- paste0("DEMO_", seq_len(ncol(x)))
  y <- x[, 1] - x[, 2] + x[, 3] * x[, 4] + rnorm(nrow(x), sd = .4)
  ids <- groups <- paste0("synthetic_", seq_len(nrow(x)))
  lineage <- rep(c("A", "B", "C"), length.out = nrow(x))
} else if (length(args) == 5L) {
  scope <- "cell_line"
  drug <- args[4]
  destination <- args[5]
  response <- read_csv(args[1])
  expression <- read_csv(args[2])
  models <- read_csv(args[3])
  need(response, c("SANGER_MODEL_ID", "DRUG_ID", endpoint))
  if (names(expression)[1] == "" && all(grepl("^ACH-[0-9]+$", expression[[1]]))) {
    names(expression)[1] <- "ModelID"
  }
  need(expression, "ModelID")
  need(models, c("ModelID", "SangerModelID", "OncotreeLineage", "PatientID"))
  check_id(expression$ModelID)
  check_id(models$ModelID)
  mapping <- models[!is.na(models$SangerModelID) & nzchar(models$SangerModelID), ]
  check_id(mapping$SangerModelID)
  response <- response[which(response$DRUG_ID == drug), ]
  if (!nrow(response)) fail("Seçilen GDSC2 DRUG_ID bulunamadı.")
  check_id(response$SANGER_MODEL_ID)
  if (!is.numeric(response[[endpoint]])) fail(paste(endpoint, "sayısal olmalı."))
  matched <- merge(response, mapping, by.x = "SANGER_MODEL_ID", by.y = "SangerModelID")
  index <- match(matched$ModelID, expression$ModelID)
  keep <- !is.na(index) & is.finite(matched[[endpoint]])
  matched <- matched[keep, ]
  expr <- expression[index[keep], setdiff(names(expression), "ModelID"), drop = FALSE]
  if (anyDuplicated(names(expression)) || !all(vapply(expr, is.numeric, logical(1))))
    fail("Ekspresyon dosyasında ModelID dışında benzersiz, sayısal gen sütunları olmalı.")
  x <- as.matrix(expr)
  y <- matched[[endpoint]]
  ids <- matched$ModelID
  groups <- ifelse(is.na(matched$PatientID) | !nzchar(matched$PatientID),
                   paste0("model:", ids), paste0("donor:", matched$PatientID))
  lineage <- matched$OncotreeLineage
  lineage[is.na(lineage) | !nzchar(lineage)] <- "Unknown"
  message("İlaç kayıtları: ", nrow(response), " | Eğitime uygun eşleşmeler: ", nrow(x))
} else {
  fail("Rscript train.R --demo OUT veya Rscript train.R GDSC2.csv EXPRESSION.csv Model.csv DRUG_ID OUT")
}
if (length(unique(groups)) < 50L || ncol(x) < 2L || any(!is.finite(x)))
  fail("En az 50 bağımsız grup, iki gen ve sonlu ekspresyon değerleri gerekli.")
shuffled <- sample(unique(groups))
n <- length(shuffled)
test <- groups %in% shuffled[seq_len(floor(.2 * n))]
validation <- groups %in% shuffled[seq.int(floor(.2 * n) + 1L, floor(.4 * n))]
train <- !(test | validation)

# Learn the feature panel and scaling from training groups only.
variance <- apply(x[train, , drop = FALSE], 2, var)
ranked <- order(variance, decreasing = TRUE)
panel <- head(ranked[variance[ranked] > 0], 256L)
if (length(panel) < 2L || sd(y[train]) <= 0) fail("Eğitim verisindeki varyans yetersiz.")
features <- x[, panel, drop = FALSE]
scaled <- scale(features, center = colMeans(features[train, , drop = FALSE]),
                scale = sqrt(variance[panel]))
mu <- mean(y[train])
sigma <- sd(y[train])
target <- (y - mu) / sigma

tune_model <- function(fit, penalties) {
  fits <- lapply(penalties, function(p) fit(scaled[train, , drop = FALSE], target[train], p))
  loss <- vapply(fits, function(predict) {
    mean(abs(target[validation] - predict(scaled[validation, , drop = FALSE])))
  }, numeric(1))
  best <- which.min(loss)
  list(predict = fits[[best]], penalty = penalties[best], validation_mae = sigma * loss[best])
}
ridge <- tune_model(fit_ridge, c(.01, .1, 1, 10))
mlp <- tune_model(fit_mlp, c(.001, .01, .1))
lineage_means <- tapply(y[train], lineage[train], mean)
lineage_predictions <- unname(lineage_means[lineage[test]])
lineage_predictions[is.na(lineage_predictions)] <- mu
predictions <- list(mean = rep(mu, sum(test)), lineage = lineage_predictions,
                    ridge = mu + sigma * ridge$predict(scaled[test, , drop = FALSE]),
                    mlp = mu + sigma * mlp$predict(scaled[test, , drop = FALSE]))
metrics <- do.call(rbind, lapply(names(predictions), function(name) {
  pred <- predictions[[name]]
  error <- y[test] - pred
  rho <- if (sd(pred) > 0 && sd(y[test]) > 0) cor(pred, y[test], method = "spearman") else NA_real_
  data.frame(scope = scope, drug_id = drug, model = name, test_n = sum(test),
             mae = mean(abs(error)), rmse = sqrt(mean(error^2)), spearman = rho, endpoint = endpoint)
}))
if (file.exists(destination)) fail("Çıktı için yeni bir klasör seçin.")
dir.create(destination, recursive = TRUE, showWarnings = FALSE)
write.csv(metrics, file.path(destination, "metrics.csv"), row.names = FALSE, quote = FALSE)
write.csv(data.frame(model_id = ids, group_id = groups, lineage = lineage,
                     split = ifelse(test, "test", ifelse(validation, "validation", "training"))),
          file.path(destination, "split.csv"), row.names = FALSE)
write.csv(data.frame(model_id = ids[test], endpoint = endpoint, observed = y[test], predictions),
          file.path(destination, "test_predictions.csv"), row.names = FALSE)
writeLines(c(paste("scope:", scope), paste("endpoint:", endpoint), paste("R:", getRversion()),
             "seed: 42", paste("selected_genes:", ncol(scaled)),
             paste("ridge_penalty:", ridge$penalty), paste("mlp_penalty:", mlp$penalty),
             paste("ridge_validation_mae:", ridge$validation_mae),
             paste("mlp_validation_mae:", mlp$validation_mae),
             if (scope == "cell_line") capture.output(print(tools::md5sum(args[1:3])))),
           file.path(destination, "run.txt"))
saveRDS(list(endpoint = endpoint, drug_id = drug, genes = colnames(scaled),
             center = attr(scaled, "scaled:center"), scale = attr(scaled, "scaled:scale"),
             target_center = mu, target_scale = sigma, ridge = ridge$predict, mlp = mlp$predict),
        file.path(destination, "models.rds"))
print(metrics, row.names = FALSE)

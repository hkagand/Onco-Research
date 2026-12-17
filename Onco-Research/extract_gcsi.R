args <- commandArgs(TRUE)
if (length(args) != 2L || file.exists(args[2])) {
  stop("Usage: Rscript extract_gcsi.R gCSI2.rds fresh_gcsi_paclitaxel.csv", call. = FALSE)
}
pset <- readRDS(args[1])
slots <- attributes(pset)
response <- slots$sensitivity
if (is.null(response)) response <- slots$treatmentResponse
if (!is.list(response)) stop("Unsupported PharmacoSet sensitivity representation.")
info <- as.data.frame(response$info)
raw <- response$raw
stopifnot(length(dim(raw)) == 3L, nrow(info) == dim(raw)[1L],
          !is.null(rownames(info)), !is.null(dimnames(raw)[[1L]]))
order_info <- match(dimnames(raw)[[1L]], rownames(info))
stopifnot(!anyNA(order_info), !anyDuplicated(order_info))
info <- info[order_info, , drop = FALSE]
key <- function(x) gsub("[^A-Z0-9]", "", toupper(x))
drug_column <- intersect(c("drugid", "treatmentid", "drug", "compound"), names(info))[1]
sample_column <- intersect(c("cellid", "sampleid", "cell_line", "cell"), names(info))[1]
stopifnot(!is.na(drug_column), !is.na(sample_column))
labels <- unique(as.character(info[[drug_column]]))
hits <- which(key(info[[drug_column]]) == "PACLITAXEL")
if (!length(hits)) {
  message("Available compound labels: ", paste(sort(labels), collapse = ", "))
  stop("Paclitaxel label unavailable; inspect curation before selecting a substitute.")
}
measures <- key(dimnames(raw)[[3L]])
dose_col <- which(measures == "DOSE")
viability_col <- which(measures == "VIABILITY")
stopifnot(length(dose_col) == 1L, length(viability_col) == 1L)
curves <- lapply(hits, function(i) {
  dose <- raw[i, , dose_col]
  viability <- raw[i, , viability_col]
  valid <- is.finite(dose) & dose > 0 & is.finite(viability)
  data.frame(experiment_id = rownames(info)[i], sample_label = as.character(info[[sample_column]][i]),
             dose_native = dose[valid], viability_native = viability[valid])
})
curves <- do.call(rbind, curves)
stopifnot(nrow(curves) > 0L, all(nzchar(curves$sample_label)))
write.csv(curves, args[2], row.names = FALSE)
cat(length(hits), "paclitaxel records;", length(unique(curves$sample_label)), "sample labels\n")
print(summary(curves$dose_native))
print(summary(curves$viability_native))

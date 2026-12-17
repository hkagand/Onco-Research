args <- commandArgs(TRUE)
stopifnot(length(args) == 2L)
pset <- readRDS(args[1])
slots <- attributes(pset)
response <- slots$sensitivity
if (is.null(response)) response <- slots$treatmentResponse
info <- as.data.frame(response$info)
drug <- intersect(c("drugid", "treatmentid", "drug", "compound"), names(info))[1L]
stopifnot(!is.na(drug), nrow(info) == dim(response$raw)[1L])
counts <- as.data.frame(table(as.character(info[[drug]])), stringsAsFactors = FALSE)
names(counts) <- c("compound", "experiments")
write.csv(counts, args[2], row.names = FALSE)
